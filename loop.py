#!/usr/bin/env python3
"""Distill - the loop (planner -> builder -> verifier, one fix retry), shared by server.py and hub.py.

Every model call is `claude -p` with the prompt read from a file, a 5 minute timeout, limited tools,
no MCP servers, no saved session, and no API-key variables in its environment.

Iteration 3 additions (steps 2 and 3 of file-talker-design.md):
- protect=True: after every model step, every file in input/ is re-checked against work/manifest.json.
  A change fails the run and the file is restored from work/originals/.
- Staging: the builder writes into output/.staging/run-1/ (run-2 for the fix retry). Files reach output/
  only after a PASS, and an existing file is moved to output/history/ first, never overwritten.

Iteration 3, step 5 (big CSV): when input/ holds a CSV, the hub profiles it (connectors/csv_connector.py) before
planning. The planner sees only the profile and asks for numbers as recipes in a fixed vocabulary. The hub runs
the recipes in plain Python and writes the results to work/results/. The builder and verifier work from work/
only: every model call gets a deny rule for reading each CSV in input/. Anything outside the vocabulary is
reported as "cannot compute X with the recipe list" instead of being improvised. Every tool call each model
makes is written to work/loop-log.md (claude -p runs with stream-json output for this).

Iteration 4, step 1b: a run executes every step of the plan (at most 3), not only step 1. The planner writes the
plan and the step 1 prompt; after each step passes and is promoted, it writes the next step's prompt (and, for a
CSV, its recipes, which may use earlier results). One fix retry per step. The run stops at the first step that
fails after its retry or refuses, and keeps what earlier steps promoted. Output pages are static HTML (no
<script>), and at the last step the verifier fails any part of the vision that was not delivered, unless the hub
recorded it as not computable.

Iteration 4, step 1c: an optional models.md at the top of a project names the model for each role (planner,
builder, verifier; all claude when it is missing). The hub resolves it at the start of a run into work/models.md
(role, model named, model actually used). Only CLIs installed on this Mac get a runner, and today that is claude
only: a named model with no runner falls back to claude with a plain note in work/status.md, never silently. The
hub also appends work/conversation.md, one entry per handoff between roles (and to and from the hub), so the
folder records who talked to who. Models never write that log.

Iteration 4, step 1d (the demo flow): the hub scaffolds work/conversation.md, work/models.md and work/usage.md
before the planner starts (scaffold()), the planner expands the short ask into a detailed plan (what each step
reads, computes, writes, and how it is checked), work/usage.md gets one line per model call with sizes, approximate
tokens (characters / 4) and the files the call read, plus a run total, and report.md is written at the project top
when the run ends, PASS or FAIL, with numbers copied by the hub from the result files. Token use is measured, not
rationed. The only stop for user input is a planner question, written to work/questions.md.

Iteration 5, step 2 (Excel): an .xlsx in input/ is profiled by connectors/excel_connector.py, one profile per
sheet, and its sheets become data sources next to any CSV. Every recipe names its source
(`name [input/shop.xlsx#Sales]: step | step`), so one run can read several sheets and files. The vocabulary does
not change. An old binary .xls is refused before planning with a plain note. Step 3 (questions in files): the
planner's numbered questions go to work/questions.md and the run waits (WAITING FOR ANSWERS); the person answers
under "## Answers" in ask.md, and the next run resumes: the answers are added to work/questions.md, the planner
amends work/plan.md, and the run goes on. At most two rounds of follow-up questions.

Iteration 6 (messy data, file-talker-design.md section 4 "Messy data"): the Excel connector cleans each sheet in
plain Python before any recipe runs (exact duplicates removed and counted, text dates parsed or listed as
unreadable, weekday and day_type added, distinct values and one-sheet-only names in the profile). The planner may
merge name variants in a === SAME PRODUCT === section, one line per merge with a reason (a merge without a reason
stops the run), and may ask the hub for the change between two results in a === CHANGES === section. The hub
writes what it cleaned to work/results/data_cleaning.json. The vocabulary does not change. When the ask wants a
decision, the builder also writes output/recommendation.md, the verifier checks it, and report.md carries it.
"""
import datetime
import hashlib
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

from connectors import csv_connector, excel_connector
import number_trace

HERE = Path(__file__).resolve().parent
PROJECTS = HERE / "projects"
TIMEOUT = 300                      # seconds per model call
PREVIEW_CHARS = 2000
SMALL_FILE = 200 * 1024            # only files this size or smaller get a text preview
CLAUDE = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TOOLS = {"planner": "Read,Glob", "builder": "Read,Write,Edit,Glob,Grep", "verifier": "Read,Glob,Grep"}
# Second line of defence only. The fingerprint check is the enforcement. One Edit rule covers all file-editing tools.
DENY_INPUT = ["Edit(./input/**)"]

STATUS = {}                        # slug -> {"step": ..., "message": ...}
RUNNING = set()
LOCK = threading.Lock()


# ---------------------------------------------------------------- helpers
def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")


def inside(base, target):
    base, target = os.path.realpath(base), os.path.realpath(target)
    return os.path.commonpath([base, target]) == base


def project_dir(slug):
    if not SLUG_RE.match(slug or ""):
        return None
    p = PROJECTS / slug
    return p if p.is_dir() and inside(PROJECTS, p) else None


def safe_write(path, text):
    path = Path(path)
    if not inside(PROJECTS, path.parent):
        raise RuntimeError("refused to write outside projects/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def safe_move(src, dst):
    if not (inside(PROJECTS, src) and inside(PROJECTS, Path(dst).parent)):
        raise RuntimeError("refused to move outside projects/")
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))


def log(project, line):
    (project / "work").mkdir(parents=True, exist_ok=True)
    with open(project / "work" / "loop-log.md", "a", encoding="utf-8") as f:
        f.write(f"- {now()}  {line}\n")


STEP_WORD = {"planning": "Planning", "building": "Building", "verifying": "Verifying", "done": "Done", "failed": "Failed",
             "waiting": "WAITING FOR ANSWERS"}


def write_status_md(project, step, message=None):
    """work/status.md: line 1 is the current step and the time. Any note lines below it are kept."""
    path = project / "work" / "status.md"
    notes = []
    if path.exists():
        notes = [l for l in path.read_text(encoding="utf-8").splitlines()[1:] if l.startswith("Note:")]
    one_line = " ".join((message or "").split())
    line = f"{STEP_WORD.get(step, step)}. {now()}" + (f". {one_line}" if one_line and step in ("done", "failed", "waiting") else "")
    safe_write(path, "\n".join([line] + notes) + "\n")


def add_status_note(project, note):
    path = project / "work" / "status.md"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else [f"Waiting. {now()}"]
    safe_write(path, "\n".join(lines + [f"Note: {note}"]) + "\n")


def clear_status_notes(project):
    path = project / "work" / "status.md"
    if path.exists():
        first = path.read_text(encoding="utf-8").splitlines()[:1]
        safe_write(path, "\n".join(first) + "\n")


def set_status(slug, step, message):
    with LOCK:
        STATUS[slug] = {"step": step, "message": message}
    p = project_dir(slug)
    if p:
        log(p, f"status: {step} - {message}")
        write_status_md(p, step, message)


def list_files(project, sub=None):
    root = project / sub if sub else project
    out = []
    if not root.is_dir():
        return out
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if not d.startswith("."))
        for f in sorted(fn):
            if f.startswith("."):
                continue
            out.append(os.path.relpath(os.path.join(dp, f), project).replace(os.sep, "/"))
    return out


def input_listing(project):
    lines = []
    csvs, books, old = set(csv_inputs(project)), set(xlsx_inputs(project)), set(old_xls_inputs(project))
    for rel in list_files(project, "input"):
        f = project / rel
        size = f.stat().st_size
        lines.append(f"- {rel} ({size:,} bytes)")
        name = rel[len("input/"):]
        if name in csvs:
            lines.append(f"  CSV: you cannot read this file. Its profile is work/profile-{f.stem}.json.")
        elif name in books:
            lines.append(f"  Excel workbook: you cannot read this file. Its profile, one per sheet, is "
                         f"work/profile-{f.stem}.json.")
        elif name in old:
            lines.append("  Old Excel .xls file: not read. Distill reads only .xlsx.")
        elif size <= SMALL_FILE:
            try:
                text = f.read_text(encoding="utf-8")
                lines.append("  Preview (first 2,000 characters at most):\n  ```\n" +
                             text[:PREVIEW_CHARS].rstrip() + "\n  ```")
            except UnicodeDecodeError:
                lines.append("  (binary file, no preview)")
    return "\n".join(lines) if lines else "- (no files attached)"


def clean_env():
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("CLAUDE") or k.startswith("ANTHROPIC_") or k.endswith("_API_KEY"))}
    env["PATH"] = os.pathsep.join([os.path.dirname(CLAUDE), env.get("PATH", "/usr/bin:/bin")])
    return env


class LoopError(Exception):
    pass


def section(text, name, next_names):
    # The heading eats only its own line, and the next heading is found at the start of a line, so an empty
    # section ends at the next heading instead of swallowing it (Iteration 9, fix 6).
    m = re.search(r"===[ \t]*" + re.escape(name) + r"[ \t]*===[ \t]*\n?(.*?)(?=^===[ \t]*(?:" +
                  "|".join(re.escape(n) for n in next_names) + r")[ \t]*===|\Z)", text, re.S | re.I | re.M)
    return m.group(1).strip() if m else ""


# ---------------------------------------------------------------- protect the original (step 2)
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_manifest(project):
    path = project / "work" / "manifest.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"files": {}, "last_run": None}


def write_manifest(project, manifest):
    safe_write(project / "work" / "manifest.json", json.dumps(manifest, indent=2) + "\n")


def make_read_only(path):
    os.chmod(path, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)       # 444


def check_inputs(project, step_tag):
    """Re-check every input file against work/manifest.json. Restore and fail on any change."""
    files = read_manifest(project).get("files", {})
    for name, rec in files.items():
        f = project / "input" / name
        if f.is_file() and sha256(f) == rec["sha256"]:
            continue
        what = "was deleted" if not f.exists() else "changed"
        backup = project / "work" / "originals" / name
        kept = ""
        if f.exists():
            changed_copy = project / "work" / "changed" / f"{stamp()}-{name}"
            safe_move(f, changed_copy)                    # keep the changed version, never lose anything
            kept = f" The changed version was kept as {changed_copy.relative_to(project)}."
        if backup.is_file() and inside(project / "input", f):
            shutil.copy2(backup, f)
            make_read_only(f)
            restored = " It was restored from " + str(backup.relative_to(project)) + "."
        else:
            restored = " No backup was found, so it could not be restored."
        msg = f"The run failed because input/{name} {what} during the {step_tag} step.{restored}{kept}"
        safe_write(project / "work" / f"error-{step_tag}.md",
                   f"# {step_tag} failed: an input file changed\n\n- File: input/{name}\n- Step: {step_tag}\n"
                   f"- Expected SHA-256: {rec['sha256']}\n\n{msg}\n")
        log(project, f"INPUT CHANGED: input/{name} {what} during {step_tag}; restored")
        raise LoopError(msg)


# ---------------------------------------------------------------- model calls
def csv_inputs(project):
    """Input files the CSV connector recognizes (relative names inside input/)."""
    return [rel[len("input/"):] for rel in list_files(project, "input")
            if csv_connector.recognize(project / rel)]


def xlsx_inputs(project):
    """Input files the Excel connector recognizes (.xlsx workbooks)."""
    return [rel[len("input/"):] for rel in list_files(project, "input")
            if excel_connector.recognize(project / rel)]


def old_xls_inputs(project):
    """Old binary .xls files: refused, never parsed."""
    return [rel[len("input/"):] for rel in list_files(project, "input") if excel_connector.is_old_xls(project / rel)]


def deny_rules(project):
    """Never edit input/. Never read a data file (CSV, .xlsx, .xls): models see the profiles and results only."""
    names = csv_inputs(project) + xlsx_inputs(project) + old_xls_inputs(project)
    return DENY_INPUT + [f"Read(./input/{name})" for name in names] + [f"Read(/{HERE / 'tests'}/**)"]


TOOL_ARG = {"Read": "file_path", "Write": "file_path", "Edit": "file_path", "Glob": "pattern", "Grep": "pattern"}


def log_tool_calls(project, tag, stdout):
    """Parse stream-json output: log every tool call (and whether it was refused).

    Returns (final text, files and patterns the call read, claude's own token count or None)."""
    final, pending, reads, usage = "", {}, [], None
    for line in stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        t = d.get("type")
        content = (d.get("message") or {}).get("content") or []
        if t == "assistant":
            for c in content:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    inp = c.get("input") or {}
                    what = inp.get(TOOL_ARG.get(c.get("name"), ""), "")
                    if c.get("name") in ("Glob", "Grep") and inp.get("path"):
                        what = f"{what} in {inp['path']}"
                    if isinstance(what, str) and what.startswith(str(project)):
                        what = os.path.relpath(what, project)
                    pending[c.get("id")] = f"{c.get('name')} {what}".strip()
        elif t == "user":
            for c in content:
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    call = pending.pop(c.get("tool_use_id"), "unknown tool call")
                    outcome = "REFUSED" if c.get("is_error") else "ok"
                    if not call.startswith(("Write ", "Edit ")):
                        reads.append(call if outcome == "ok" else call + " (refused)")
                    log(project, f"{tag}: tool {call} -> {outcome}")
        elif t == "result":
            final = d.get("result") or ""
            u = d.get("usage") or {}
            if u:
                usage = (sum(int(u.get(x) or 0) for x in ("input_tokens", "cache_creation_input_tokens",
                                                          "cache_read_input_tokens")), int(u.get("output_tokens") or 0))
            if d.get("is_error"):
                raise LoopError(f"{tag} ended with an error: {final[:300]}")
    for call in pending.values():
        log(project, f"{tag}: tool {call} -> no result recorded")
    return final, reads, usage


# ---------------------------------------------------------------- models per role and the conversation (step 1c)
ROLES = ("planner", "builder", "verifier")
MODEL_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,40}$")
MODELS = {}                        # project path -> {role: {"named": ..., "used": ..., "note": ...}}


def read_models_file(project):
    """Parse models.md at the project top: one 'role: model' line per role. Returns ({role: named}, problems)."""
    named, problems = {}, []
    f = project / "models.md"
    if not f.is_file():
        return named, problems
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip().lstrip("-* ").strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        role, model = (x.strip().strip("`*").lower() for x in line.split(":", 1))
        if role not in ROLES:
            problems.append(f"models.md names an unknown role '{role}'; the roles are planner, builder and verifier.")
            continue
        model = model.split()[0] if model else ""
        if not MODEL_NAME.match(model):
            problems.append(f"models.md gives no readable model name for the {role}, so it ran on claude.")
            continue
        named[role] = model
    return named, problems


def resolve_models(project):
    """Decide the model for each role and write work/models.md. Only CLIs with a runner here are used."""
    named, notes = read_models_file(project)
    resolved = {}
    for role in ROLES:
        want = named.get(role, "claude")
        if want in RUNNERS:
            resolved[role] = {"named": want, "used": want, "note": ""}
            continue
        if shutil.which(want):
            why = (f"The {role} is set to {want} in models.md. The `{want}` command is installed, but Distill has "
                   f"no runner for it yet, so the {role} ran on claude instead.")
        else:
            why = (f"The {role} is set to {want} in models.md, but {want} is not installed on this Mac (no `{want}` "
                   f"command found), so the {role} ran on claude instead.")
        resolved[role] = {"named": want, "used": "claude", "note": why}
        notes.append(why)
    MODELS[str(project)] = resolved
    source = "models.md" if (project / "models.md").is_file() else "no models.md, so every role is claude"
    lines = ["# Models for this run", "", f"Resolved {now()} from {source}.", "",
             "| Role | Model named | Model used |", "|---|---|---|"]
    lines += [f"| {r} | {resolved[r]['named']} | {resolved[r]['used']} |" for r in ROLES]
    lines += [""] + ([f"- {n}" for n in notes] if notes else ["Every role ran on the model it was given."])
    safe_write(project / "work" / "models.md", "\n".join(lines) + "\n")
    for n in notes:
        add_status_note(project, n)
        log(project, f"hub: {n}")
    return resolved, notes


def model_of(project, role):
    return (MODELS.get(str(project)) or {}).get(role, {}).get("used", "claude")


def who(project, role):
    if role == "hub":
        return "hub (Python, no model)"
    if role == "person":
        return "you"
    return f"{role} ({model_of(project, role)})"


def converse(project, frm, to, files, what, call=None):
    """Append one handoff to work/conversation.md. Only the hub writes this file; it is never rewritten."""
    files = [files] if isinstance(files, str) else list(files)
    one = " ".join(what.split())
    line = (f"- {now()} | {who(project, frm)} to {who(project, to)} | " + ", ".join(files) + f" | {one}" +
            (f" (call: {call})" if call else ""))
    (project / "work").mkdir(parents=True, exist_ok=True)
    with open(project / "work" / "conversation.md", "a", encoding="utf-8") as f:
        f.write(line + "\n")


USAGE = {}                         # project path -> [per-call records] for the current run


def approx_tokens(text):
    return (len(text) + 3) // 4


def record_usage(project, tag, role, prompt_text, response, reads, usage, problem=""):
    """Append one model call to work/usage.md. Measurement only: nothing is cut short to save tokens."""
    pb, rb = len(prompt_text.encode("utf-8")), len(response.encode("utf-8"))
    pt, rt = approx_tokens(prompt_text), approx_tokens(response)
    USAGE.setdefault(str(project), []).append({"pt": pt, "rt": rt, "usage": usage})
    own = f"{usage[0]:,} / {usage[1]:,}" if usage else "not reported"
    files = "; ".join(dict.fromkeys(reads)) or "(none)"
    line = (f"| {tag} | {role} | {model_of(project, role)} | {pb:,} | ~{pt:,} | {rb:,} | ~{rt:,} | {own} | {files} |" +
            (f" {problem} |" if problem else ""))
    with open(project / "work" / "usage.md", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def usage_total(project):
    recs = USAGE.pop(str(project), [])
    pt, rt = sum(r["pt"] for r in recs), sum(r["rt"] for r in recs)
    own = [r["usage"] for r in recs if r["usage"]]
    line = (f"\nTotal for this run: {len(recs)} model call{'s' if len(recs) != 1 else ''}, about {pt + rt:,} tokens "
            f"(approximate, characters / 4: prompts ~{pt:,} + responses ~{rt:,}).")
    if own:
        line += (f" Claude's own count for the same calls: {sum(u[0] for u in own):,} tokens in (with its system "
                 f"prompt, tool results and cache), {sum(u[1] for u in own):,} out.")
    with open(project / "work" / "usage.md", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def scaffold(project, vision):
    """Before the planner starts: resolve the models (work/models.md), open this run's part of
    work/conversation.md and work/usage.md (both append-only across runs), and mark report.md as in progress."""
    resolved, _ = resolve_models(project)
    USAGE[str(project)] = []
    conv = project / "work" / "conversation.md"
    head = [] if conv.exists() else ["# Conversation", "",
                                     "Every handoff between the models of this project, written by the hub as it "
                                     "happens. Each line: time | from | to | file handed over | what it is.", ""]
    roles = ", ".join(f"{r} {resolved[r]['used']}" for r in ROLES)
    head += [f"## Run started {now()}", "",
             f"Project {project.name}. Ask: {' '.join(vision.split())} Models: {roles} (see work/models.md).", ""]
    with open(conv, "a", encoding="utf-8") as f:
        f.write(("\n" if conv.exists() and conv.stat().st_size else "") + "\n".join(head) + "\n")
    use = project / "work" / "usage.md"
    uhead = [] if use.exists() else ["# Token use", "",
                                     "One line per model call, written by the hub. Token counts marked ~ are "
                                     "approximate: characters divided by 4. Token spend is measured here, not "
                                     "limited.", ""]
    uhead += [f"## Run started {now()}", "",
              "| Call | Role | Model | Prompt bytes | Prompt tokens | Response bytes | Response tokens | "
              "Claude's own count, in / out | Files read |", "|---|---|---|---|---|---|---|---|---|"]
    with open(use, "a", encoding="utf-8") as f:
        f.write(("\n" if use.exists() and use.stat().st_size else "") + "\n".join(uhead) + "\n")
    safe_write(project / "report.md", f"# Report\n\nA run started {now()} for this ask:\n\n> {' '.join(vision.split())}\n\n"
                                      "This page is replaced by the report when the run finishes.\n")
    return resolved


def run_claude(project, role, prompt_text, tag):
    """Run `claude -p` once. The prompt goes in through a file. Returns the model's final text."""
    prompt_file = project / "work" / f"_prompt-{tag}.txt"
    safe_write(prompt_file, prompt_text)
    deny = deny_rules(project)
    cmd = [CLAUDE, "-p", "--output-format", "stream-json", "--verbose", "--strict-mcp-config",
           "--no-session-persistence", "--disallowedTools", *deny, "--tools", TOOLS[role]]
    if role == "builder":
        cmd += ["--permission-mode", "acceptEdits"]
    start = time.time()
    log(project, f"{tag}: claude -p started ({role} on {model_of(project, role)}, tools {TOOLS[role]}, "
                 f"denied {', '.join(deny)})")
    try:
        with open(prompt_file, encoding="utf-8") as stdin:
            r = subprocess.run(cmd, stdin=stdin, cwd=project, env=clean_env(), capture_output=True,
                               text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        msg = f"{role} timed out after {TIMEOUT // 60} minutes ({tag})."
        safe_write(project / "work" / f"error-{tag}.md", f"# {tag} failed\n\n{msg}\n")
        record_usage(project, tag, role, prompt_text, "", [], None, "timed out")
        raise LoopError(msg)
    secs = time.time() - start
    safe_write(project / "work" / f"_transcript-{tag}.jsonl", r.stdout)
    if r.returncode != 0:
        detail = (r.stderr or r.stdout or "").strip()[-1500:]
        safe_write(project / "work" / f"error-{tag}.md",
                   f"# {tag} failed\n\nExit code {r.returncode} after {secs:.0f} s.\n\n```\n{detail}\n```\n")
        record_usage(project, tag, role, prompt_text, "", [], None, f"failed, exit code {r.returncode}")
        raise LoopError(f"{role} failed (exit code {r.returncode}). See work/error-{tag}.md.")
    try:
        out, reads, usage = log_tool_calls(project, tag, r.stdout)
    except LoopError:
        record_usage(project, tag, role, prompt_text, "", [], None, "ended with an error")
        raise
    out = out.strip()
    record_usage(project, tag, role, prompt_text, out, reads, usage)
    log(project, f"{tag}: finished in {secs:.0f} s")
    if not out:
        raise LoopError(f"{role} returned nothing ({tag}).")
    return out


# Runners for installed model CLIs only. On this Mac that is claude; a named model without a runner falls back.
RUNNERS = {"claude": run_claude}


# ---------------------------------------------------------------- prompts
MAX_STEPS = 3

PLAN_RULES = """1. Break the vision into at most 3 steps, and use only as many as the vision needs. Every step runs, in
   order, and each one builds on what the steps before it wrote: a later step can read the earlier steps' files in
   output/ and change or extend them. Step 1 does not have to deliver everything on its own, but together the
   steps must deliver every part of the vision.
2. You write the prompt for step 1 now. You will be asked for each later step's prompt after the step before it
   has been built and verified, so you can use what it produced.

The plan is the handoff. The user's ask is short; your plan expands it into a long, detailed plan that travels
from you to the builder and the verifier, and a person reads it in work/plan.md to see what happened. Spell out
every step so the next model can follow it without asking the user anything. Under each numbered step write four
indented lines:
   - Reads: the exact files the step reads, by path.
   - Computes: which numbers the step needs and where they come from, by name.
   - Writes: the exact output file path, and what goes on it (sections, tables, columns, order, formats).
   - Checked by: how the verifier checks it (which numbers it compares with which file, and what must be there).
If a step is too vague for the next model to follow without asking the user, it is not detailed enough."""

PAGE_RULES = """- Output pages are static: no <script> tags at all. Every number a reader sees must be written literally in
  the HTML markup, so it can be checked by reading the file without running anything. Inline CSS is fine; bar
  widths and other styling may use CSS values.
- Money and revenue are shown with 2 decimals. Never show raw float noise such as 648659.9299999999."""

READ_RULES = """- You may read files in work/ (the plan, prompts, summaries, results, profiles, transcripts and logs): they
  hold no raw rows. You may read output/. You may not read the raw files in input/: that is denied for every
  role, including the verifier."""


QUESTION_RULE = """Questions: ask only if you genuinely cannot plan without the user's answer: for example the ask names
a column that matches two columns, or none, or a column name that is on two sheets or in two files with different
meanings, and the ask does not say which one it means. Also ask when the answer depends on a judgment about the
data that only the person can make: for example whether two different names are the same product, or whether to keep or drop something the profile shows
(duplicates, rows with a missing value, names on one sheet only) when that changes the answer. Do not ask about
anything you can decide sensibly yourself.
When you ask, number each question (1., 2., ...) and in each one say what is unclear, the options you can see (for
example the two columns that could match, by sheet and column name), and exactly what answer you need. Then write
no recipes and write NONE as the step 1 prompt: the run waits for the user's answers in ask.md. In every other case
write None under QUESTIONS."""


def step_heading(k):
    return f"PROMPT FOR STEP {k}"


def planner_prompt(vision, project):
    return f"""You are the planner in Distill. You do not build anything yourself. You plan, and you write the prompts
that a separate builder model will run.

The user's vision, verbatim:
<vision>
{vision}
</vision>

Files the user attached. They are in input/ inside the current folder. Read them by path if you need more than
the preview:
{input_listing(project)}

Your job:
{PLAN_RULES}
3. The step 1 prompt: the builder can read files in this folder and can write files into output/ only. The prompt
   must name the input files by path (for example input/<name>), name the exact file or files to write in
   output/, and say that every number must be computed from the input files, never invented or estimated. Output
   pages must be static HTML with no <script> tags and every number written into the markup.

{QUESTION_RULE}

Reply in exactly this format and nothing else:
=== PLAN ===
(numbered steps, at most 3; each number at the start of a line, then the four indented lines Reads, Computes,
Writes and Checked by)
=== QUESTIONS ===
(None, or one plain-language question per line)
=== PROMPT FOR STEP 1 ===
(the complete prompt for the builder, or NONE when you asked a question)
"""


SOURCE_RULES = """How a recipe names its data: every recipe reads exactly one source, named in square brackets
before the colon: `name [source]: step | step | ...`. A CSV's source is its path (input/sales.csv). An Excel
sheet's source is the workbook path, #, and the sheet name exactly as the profile gives it
(input/shop.xlsx#Sales). One recipe cannot read two sources; use one recipe per source. A workbook's profile has
one entry per sheet: pick the sheet or sheets the vision needs, and never use a sheet marked "usable": false. In
the plan, each step's Reads line names the result files and the source (file and sheet) behind each one."""


MESSY_RULES = """Messy data (the hub has already cleaned each Excel sheet, in plain Python, before you see it):
- Each sheet's profile has "cleaning": exact duplicate rows removed (row_count is after that), text dates read as
  YYYY-MM-DD, and how many dates could not be read. A date sheet also has two added columns, weekday (Monday to
  Sunday) and day_type (weekday or weekend), which recipes can use like any column, for example
  filter(day_type, =, weekend).
- "distinct_values" lists every value of a short text column with its row count (counts, not rows), so you can see
  every spelling of a name. "only_on_one_sheet" (at the top of the workbook profile) lists values of a column that
  appear on one sheet only, for example a product on Sales that the Costs sheet spells differently or lacks.
- Merge on your own only spellings that differ in capital letters, spacing or an obvious one-letter typo
  ("latte" and "Latte", "Capuccino" and "Cappuccino"). Two names that use different words ("Caffe Latte" and
  "Latte") may or may not be the same product, and only the owner knows: ask about them under QUESTIONS (one
  numbered question listing every such pair, with the row counts from distinct_values) and do not merge them
  until the answer says so.
- To merge spellings of the same thing, write one line per merge under SAME PRODUCT, as
  `<spelling> = <name to use> because <reason>`, for example `Caffe Latte = Latte because ...`. Use the exact
  spellings from distinct_values. The hub applies every merge on every sheet before your recipes run, and lists
  each merge and its reason in the report. A merge without a reason is refused and the run stops. Merge only what
  you can justify; if you are not sure two names are the same thing, ask (see Questions). Names that stay on one
  sheet only are named in the report, never dropped or matched by guessing.
- Dates written with slashes (04/03/2026) are listed under "slash_dates" in a sheet's cleaning and were NOT read:
  only the owner knows whether they are day first or month first, even when some can be read only one way
  (13/03/2026 can only be day first). Unless the ask or the answers already say which, ask under QUESTIONS (quote
  the count and two examples) and write None under DATE ORDER. Once it is settled, write exactly `day first` or
  `month first` under DATE ORDER; the hub then reads them that way on every sheet before any recipe runs. Never
  guess the order. With no slash dates, write None.
- The hub also, before you see anything: trims leading and trailing spaces from text cells; reads money written as
  text ("$12.50", "1,234.00") as numbers in a column that is otherwise numeric; and leaves out a total row at the
  bottom of a sheet whose numbers equal the totals of the rows above it. The cleaning facts say how many of each.
  If a sheet still has a row that is a total or subtotal (a name like TOTAL in distinct_values) that the rule did not
  catch, name it under TOTAL ROWS as `<column> = <value> because <reason>`, for example `Item = TOTAL because it
  is the till's total row`, and the hub leaves those rows out everywhere. Do not filter it out in recipes instead.
- Rows with a missing value drop out of a sum of that value (units times a missing price gives no revenue) and
  the result's notes count them; the report says so.
- The recipe list cannot subtract. For a change between two results (for example December minus November), write
  one line per change under CHANGES, as `<new_name>: <later_result> - <earlier_result>`, naming two recipes of this
  run that give either one number each or tables with the same key column. The hub writes
  work/results/<new_name>.json with both numbers and the change (later minus earlier) for every key.
- The hub writes work/results/data_cleaning.json with what it cleaned: duplicates removed, merges applied (with
  your reasons), rows with missing values, text dates read or unreadable, and names on one sheet only. The page
  must say these plainly in a short "About your data" section, copied from that file.
- When the ask wants a decision ("what should I do"), the last step also writes output/recommendation.md with
  exactly these four headings: ## Recommendation, ## Why, ## What would change this, ## What the data cannot
  answer, and the page shows the same. The builder writes it from the result files: every number copied from a
  result file, no cause stated as fact that the numbers cannot show, and plain about what the data cannot answer
  (for example why customers did something). Plan the recipes and changes it needs."""


def sources_listing(sources):
    lines = []
    for src in sources:
        if src["usable"]:
            lines.append(f"- {src['id']}: {src['prof']['row_count']:,} rows; profile {src['profile']}" +
                         (f" (sheet {src['sheet']})" if src["sheet"] else ""))
        else:
            lines.append(f"- {src['id']}: not usable. {src['reason']}")
    return "\n".join(lines) or "- (none)"


def csv_planner_prompt(vision, project, sources):
    profs = "\n".join(f"- {p}" for p in dict.fromkeys(s["profile"] for s in sources))
    return f"""You are the planner in Distill. You do not build anything yourself. You plan, you decide which numbers
are needed, and you write the prompts that a separate builder model will run.

The user's vision, verbatim:
<vision>
{vision}
</vision>

Files the user attached, in input/:
{input_listing(project)}

The data files (CSV and Excel) may be very large. Neither you nor the builder may read them (reading them is
blocked). The only thing you can see about each one is its profile, written by the Distill hub in plain Python.
Read it by path:
{profs}

The data sources a recipe can read:
{sources_listing(sources)}

How numbers are made: the Distill hub computes, you decide what to compute. You ask for every number as a recipe
in this fixed vocabulary (it comes from the CSV connector, and Excel sheets use the same one), and nothing outside
it:
{csv_connector.VOCABULARY}

{SOURCE_RULES}

{MESSY_RULES}

How to write recipes:
- One recipe per line, as `name [source]: step | step | ...`. The name uses lowercase letters, numbers and
  underscores, and is unique across the whole run.
- Column names and values must match the profile exactly. Text values are compared exactly; dates are text in
  YYYY-MM-DD form (Excel dates too), so date filters work with >= and <=.
- If the vision needs a number the vocabulary above cannot compute, do not approximate it with something else:
  list it under CANNOT COMPUTE.
- The hub writes each result to work/results/<name>.json as {{"result": {{"value": ...}}}} or
  {{"result": {{"columns": [...], "rows": [...]}}}}, with "notes" when values were missing and "source" naming
  the file and sheet it read.

Your job:
{PLAN_RULES}
3. Write the recipes step 1 needs. Later steps get their own recipes, and their planner can read step 1's
   results first (for example to see which products are the top products before asking for their monthly
   figures).
4. List every number anywhere in the vision (all steps, not only step 1) that the recipe list cannot compute,
   one per line, as `cannot compute <what> with the recipe list`. If there is none, write None.
5. Write the prompt for step 1. The builder can read files in work/ and write files into output/ only. The prompt
   must name the result files it uses (work/results/<name>.json), name the exact file or files to write in
   output/, and say that every number shown must be copied from those result files, never computed, derived,
   invented or estimated. Output pages must be static HTML with no <script> tags and every number written into
   the markup. It must not mention reading input/. If the main thing the vision asks for cannot be computed at
   all, write NONE as the prompt instead.

{QUESTION_RULE}
In this plan, Computes names the recipes (by name) whose results the step uses, and says the hub computes them;
Reads names the result files work/results/<name>.json. The builder computes nothing itself.

Reply in exactly this format and nothing else:
=== PLAN ===
(numbered steps, at most 3; each number at the start of a line, then the four indented lines Reads, Computes,
Writes and Checked by)
=== SAME PRODUCT ===
(one merge per line, as <spelling> = <name to use> because <reason>, or None)
=== DATE ORDER ===
(day first, month first, or None)
=== TOTAL ROWS ===
(one per line, as <column> = <value> because <reason>, or None)
=== RECIPES ===
(one recipe per line, as name [source]: step | step)
=== CHANGES ===
(one change per line, as new_name: later_result - earlier_result, or None)
=== CANNOT COMPUTE ===
(one line each, or None)
=== QUESTIONS ===
(None, or one plain-language question per line)
=== PROMPT FOR STEP 1 ===
(the complete prompt for the builder, or NONE)
"""


def _earlier(project, k):
    prompts = "\n".join(f"- work/prompt-step-{i}.md" for i in range(1, k)) or "- (none)"
    outs = "\n".join(f"- {f}" for f in list_files(project, "output") if not f.startswith("output/history/"))
    return prompts, outs or "- (none)"


def next_step_prompt(vision, plan, k, n, project):
    prompts, outs = _earlier(project, k)
    return f"""You are the planner in Distill. You wrote the plan below. Steps 1 to {k - 1} have been built, verified
and promoted into output/. Now write the prompt for step {k} of {n}.

The user's vision, verbatim:
<vision>
{vision}
</vision>

The plan:
<plan>
{plan}
</plan>

The prompts the earlier steps ran (read them by path):
{prompts}

Files now in output/ (read them by path):
{outs}

Write the step {k} prompt so that, together with the earlier steps, it delivers its part of the plan. The builder
can read files in this folder and can write files into output/ only. To change or extend a file an earlier step
wrote, the builder writes the complete new version under the same name (the hub keeps the old one in
output/history/). Every number must be computed from the input files, never invented or estimated. Output pages
must be static HTML with no <script> tags and every number written into the markup.

Reply in exactly this format and nothing else:
=== {step_heading(k)} ===
(the complete prompt for the builder)
"""


def csv_next_step_prompt(vision, plan, k, n, project, cannot, used_names, sources):
    prompts, outs = _earlier(project, k)
    results = "\n".join(f"- {f}" for f in list_files(project, "work/results")) or "- (none)"
    profs = "\n".join(f"- {f}" for f in list_files(project, "work") if re.match(r"work/profile-.*\.json$", f))
    notcomp = "\n".join(f"- {c}" for c in cannot) or "- None"
    return f"""You are the planner in Distill. You wrote the plan below. Steps 1 to {k - 1} have been built, verified
and promoted into output/. Now write the recipes and the prompt for step {k} of {n}.

The user's vision, verbatim:
<vision>
{vision}
</vision>

The plan:
<plan>
{plan}
</plan>

The data files in input/ cannot be read (reading them is blocked). Profiles:
{profs}

The data sources a recipe can read:
{sources_listing(sources)}

Results the hub has already computed (read them by path; you may use what they show, for example which products
are the top products, to write this step's recipes):
{results}

The prompts the earlier steps ran:
{prompts}

Files now in output/ (read them by path):
{outs}

Already listed as not computable:
{notcomp}

The recipe vocabulary, and nothing outside it:
{csv_connector.VOCABULARY}

{SOURCE_RULES}

{MESSY_RULES}
(The SAME PRODUCT merges were fixed in step 1 and still apply; they cannot change now.)

Rules:
- One recipe per line, as `name [source]: step | step | ...`. Do not reuse these names, already taken: {', '.join(sorted(used_names)) or '(none)'}.
  Write None if this step needs no new numbers.
- If this step needs a number the vocabulary cannot compute, list it under CANNOT COMPUTE as
  `cannot compute <what> with the recipe list`. Otherwise write None.
- The step {k} prompt: the builder can read files in work/ and output/ and write files into output/ only. It must
  name the result files it uses, name the exact files to write in output/, and say that every number shown must be
  copied from the result files, never computed, derived, invented or estimated. To change or extend a file an
  earlier step wrote, the builder writes the complete new version under the same name (the hub keeps the old one
  in output/history/) and keeps everything the earlier steps delivered. Output pages must be static HTML with no
  <script> tags and every number written into the markup. If this step cannot be built at all, write NONE.

Reply in exactly this format and nothing else:
=== RECIPES ===
(one recipe per line, or None)
=== CHANGES ===
(one change per line, as new_name: later_result - earlier_result, or None)
=== CANNOT COMPUTE ===
(one line each, or None)
=== {step_heading(k)} ===
(the complete prompt for the builder, or NONE)
"""


def csv_builder_rules(project, run_dir):
    results = "\n".join(f"- {f}" for f in list_files(project, "work/results")) or "- (none)"
    return f"""

---
Rules for this run (from Distill):
- Your working directory is the project folder. The data files in input/ (CSV and Excel) may be big and you
  must not read them: reading them is blocked. Work from work/ and output/ only.
- Every number on the page must come from these result files, computed by the Distill hub in plain Python:
{results}
  The profile files work/profile-*.json describe the columns and may be used for labels, the row count and the
  column min and max.
- Copy numbers from the result files. Rounding for display is fine, and a `share` value (0 to 1) may be shown
  as a percentage (0.0907 as 9.07% or 9.1%). Do not compute, derive, estimate or invent any number (no sums,
  shares, percentages, ratios, ranks or differences of your own). Bar lengths may be scaled from the copied
  numbers.
{PAGE_RULES}
- Files earlier steps wrote are in output/. To change or extend one, read it, then write its complete new
  version into your staging folder under the same name, keeping everything it already delivered.
- If you need a number that is not in the result files, do not make it. Leave it out, and add one line to your
  summary: `NEED RECIPE: <what number> - <recipe in the Distill vocabulary that would compute it>`.
- A change between two numbers (for example December minus November) comes only from a hub result that has a
  "change" field or column. Never subtract, divide or work out a percentage change yourself.
{CLEANING_RULE if (project / "work" / "results" / "data_cleaning.json").exists() else ""}{DECISION_RULE.format(run_dir=run_dir)}
- Never write to, edit, or delete anything in input/.
- Write your result into the staging folder {run_dir}/ only, not straight into output/. Wherever the prompt above
  says output/<name>, write {run_dir}/<name> instead. Distill moves the files into output/ after verification.
- Do not create, change, or delete files anywhere else.
- When you are done, print a short summary (at most 10 lines) of each file you wrote and what it contains.
"""


CLEANING_RULE = """- work/results/data_cleaning.json says what the hub cleaned in the data. The page has a short "About your
  data" section that states, copied from that file: how many duplicate rows were removed; every name merge and
  its reason; how many rows had a missing value and what that means (for example a missing price: left out of
  revenue, units still counted); how many text dates were read and any that could not be read; and every name
  that is on one sheet only (named, never dropped silently). A kind with nothing to report may be one short line
  saying so.
"""

DECISION_RULE = """- If the vision asks what to do (a decision), also write {run_dir}/recommendation.md with exactly these four
  headings: ## Recommendation, ## Why, ## What would change this, ## What the data cannot answer. Show the same
  recommendation on the page. Every number in it is copied from a result file. Say what the numbers show, and do
  not state a cause the numbers cannot show as a fact: the data shows what changed, not why. Be plain about what
  the data cannot answer.
"""


def builder_rules(run_dir):
    return f"""

---
Rules for this run (from Distill):
- Your working directory is the project folder. Read source files from input/ by path.
- Never write to, edit, or delete anything in input/. Read input files only.
{PAGE_RULES}
- Files earlier steps wrote are in output/. To change or extend one, read it, then write its complete new
  version into your staging folder under the same name, keeping everything it already delivered.
- Write your result into the staging folder {run_dir}/ only, not straight into output/. Wherever the prompt above
  says output/<name>, write {run_dir}/<name> instead. Distill moves the files into output/ after verification.
- Do not create, change, or delete files anywhere else.
- Compute every number from the input files. Never invent or estimate data.
- When you are done, print a short summary (at most 10 lines) of each file you wrote and what it contains.
"""


BUILDER_RULES = builder_rules("output/.staging/step-1/run-1")   # kept for reference; the loop calls builder_rules()


def _scope(ctx, project):
    """The part of the checklist that depends on which step this is."""
    k, n = ctx["k"], ctx["n"]
    earlier = "\n".join(f"- {f}" for f in list_files(project, "output") if not f.startswith("output/history/"))
    head = (f"This is step {k} of {n} in the plan below. Files earlier steps promoted are in output/:\n"
            f"{earlier or '- (none)'}\n\n<plan>\n{ctx['plan']}\n</plan>\n")
    if k < n:
        rule = (f"Check that this step delivers everything its prompt asks for; anything the prompt asks for that is "
                f"missing is a FAIL. Parts of the vision that the plan gives to steps {k + 1} to {n} are not checked "
                "yet, but this step must not remove anything earlier steps delivered.")
    else:
        notcomp = "\n".join(f"- {c}" for c in ctx.get("cannot", [])) or "- None"
        rule = ("This is the last step. Check that every part of the vision is delivered by the files in output/ "
                "together with this step's staging files. A part of the vision with nothing delivered for it is a "
                "FAIL. \"It comes in a later step\" is never a reason to pass: there is no later step. The only "
                "exception is a part the hub's Not computed list below names, because the recipe list cannot compute "
                "it: mark that check [NOT COMPUTED] instead of PASS or FAIL.\nNot computed (from the hub):\n" + notcomp)
    return head, rule


VERDICT_FORMAT = """Reply in exactly this format and nothing else:
=== CHECKLIST ===
- [PASS] check - one line of evidence
- [FAIL] check - one line of evidence
- [NOT COMPUTED] check - one line of evidence (only for parts the hub's Not computed list names)
=== VERDICT ===
PASS or FAIL (FAIL if any check is FAIL)
=== FAILED ITEMS ===
(one line per failed check, or None)
"""


def verifier_prompt(vision, step_prompt, project, run_dir, ctx):
    outs = "\n".join(f"- {f}" for f in list_files(project, run_dir)) or f"- ({run_dir}/ is empty)"
    ins = "\n".join(f"- {f}" for f in list_files(project, "input")) or "- (no input files)"
    head, rule = _scope(ctx, project)
    return f"""You are the verifier in Distill. A builder model just ran the step {ctx['k']} prompt below. Check its work.
Do not fix anything. Do not write any files. Never write to, edit, or delete anything in input/. Read input files only.

The user's vision, verbatim:
<vision>
{vision}
</vision>

{head}
The step {ctx['k']} prompt the builder ran:
<step_prompt>
{step_prompt}
</step_prompt>

Source files (read them by path):
{ins}

Files the builder wrote into the staging folder {run_dir}/ (read them by path). Distill moves them into output/
only if you give a PASS, so judge them as the final output files:
{outs}

Check the result using an explicit checklist. Include at least: the required output files exist in {run_dir}/;
{rule}
Also check: every number shown is recomputed by you from the source files and matches; nothing is invented; the
pages have no <script> tag and every number a reader sees is written in the markup; money is shown with 2
decimals and no float noise; nothing was written outside {run_dir}/.

{VERDICT_FORMAT}"""


def csv_verifier_prompt(vision, step_prompt, project, run_dir, ctx):
    outs = "\n".join(f"- {f}" for f in list_files(project, run_dir)) or f"- ({run_dir}/ is empty)"
    results = "\n".join(f"- {f}" for f in list_files(project, "work/results")) or "- (none)"
    profs = "\n".join(f"- {f}" for f in list_files(project, "work") if re.match(r"work/profile-.*\.json$", f))
    head, rule = _scope(ctx, project)
    return f"""You are the verifier in Distill. A builder model just ran the step {ctx['k']} prompt below. Check its work.
Do not fix anything. Do not write any files. The Distill hub computed every allowed number in plain Python and
wrote them to work/results/. Those files are the source of truth.
{READ_RULES}

The user's vision, verbatim:
<vision>
{vision}
</vision>

{head}
The step {ctx['k']} prompt the builder ran:
<step_prompt>
{step_prompt}
</step_prompt>

Hub-computed results (read them by path):
{results}

Profiles of the data files (CSV and Excel):
{profs}

Files the builder wrote into the staging folder {run_dir}/ (read them by path). Distill moves them into output/
only if you give a PASS, so judge them as the final output files:
{outs}

Check the result using an explicit checklist. Include at least: the required output files exist in {run_dir}/;
{rule}
Also check: every part that is delivered traces to a result or profile file; every number shown on the page
appears in a result or profile file (allowing display rounding, and a `share` from 0 to 1 shown as a percentage),
and you name any number that does not; no number was computed, derived or invented by the builder; the pages have
no <script> tag and every number a reader sees is written in the markup; money is shown with 2 decimals and no
float noise; nothing was written outside {run_dir}/.
{messy_checks(project, run_dir, ctx)}
{VERDICT_FORMAT}"""


def messy_checks(project, run_dir, ctx):
    """Iteration 6: the checklist items for messy data and for a recommendation, named so they can be found."""
    out = []
    if (project / "work" / "results" / "data_cleaning.json").exists():
        out.append("""Messy data: work/results/data_cleaning.json says what the hub cleaned. Add these five checklist items,
named exactly like this, each PASS or FAIL with evidence: "Messy data: duplicates", "Messy data: name variants",
"Messy data: missing values", "Messy data: text dates", "Messy data: unmatched products". Each passes only when
the page states it correctly with the numbers and names in data_cleaning.json (or when that file shows nothing of
that kind). Every merge must be listed with its reason; every name on one sheet only must be named, not dropped.""")
    if ctx["k"] == ctx["n"]:
        out.append(f"""Recommendation: if the vision asks what to do, or {run_dir}/recommendation.md exists, add these five items,
named exactly: "Recommendation: present" ({run_dir}/recommendation.md has the four headings Recommendation, Why,
What would change this, What the data cannot answer, and the page shows the recommendation), "Recommendation:
every number traces to a result file", "Recommendation: claims no more than the numbers support" (FAIL if it
states a cause the numbers cannot show as a fact, or uses a difference, ratio or percentage that is not in a
result file), "Recommendation: what would change it", "Recommendation: what the data cannot answer". If the vision
asks for no decision and there is no recommendation.md, leave these out.""")
    return ("\n".join(out) + "\n") if out else ""


def fix_prompt(vision, step_prompt, report, k):
    return f"""You are the planner in Distill. The builder ran the step {k} prompt below and the verifier failed some checks.
Write a fix prompt for the builder that fixes only the failed items and keeps everything that passed. The builder
can read files in this folder and can write files into output/ only. Every number must be computed from input/.
Output pages must be static HTML with no <script> tags and every number written into the markup.

The user's vision, verbatim:
<vision>
{vision}
</vision>

The step {k} prompt:
<step_prompt>
{step_prompt}
</step_prompt>

The verification report:
<verification>
{report}
</verification>

Reply with the fix prompt only, nothing else.
"""


def csv_fix_prompt(vision, step_prompt, report, project, k):
    results = "\n".join(f"- {f}" for f in list_files(project, "work/results")) or "- (none)"
    return f"""You are the planner in Distill. The builder ran the step {k} prompt below and the verifier failed some checks.
Write a fix prompt for the builder that fixes only the failed items and keeps everything that passed. The builder
can read files in work/ and output/ and write files into output/ only. It cannot read input/. Every number must be
copied from these hub-computed result files, never computed, derived or invented. Output pages must be static HTML
with no <script> tags and every number written into the markup. No new recipes can run in this retry: if a failed
item needs a number that is not in these files, tell the builder to remove it instead.
{results}

The user's vision, verbatim:
<vision>
{vision}
</vision>

The step {k} prompt:
<step_prompt>
{step_prompt}
</step_prompt>

The verification report:
<verification>
{report}
</verification>

Reply with the fix prompt only, nothing else.
"""


# ---------------------------------------------------------------- the loop
def snapshot(project):
    """Everything outside work/ and output/.staging/ (input/, output/, anything else)."""
    snap = {}
    for rel in list_files(project):
        if rel.startswith("work/"):
            continue
        st = (project / rel).stat()
        snap[rel] = (st.st_size, st.st_mtime)
    return snap


def step(project, protect, role, prompt_text, tag):
    out = RUNNERS[model_of(project, role)](project, role, prompt_text, tag)
    if protect:
        check_inputs(project, tag)
    return out


def prepare_data(project):
    """Profile every CSV and .xlsx in input/ before planning. Returns the data sources, one per CSV and one per
    sheet: {id, file, sheet, profile (rel path), prof (that source's profile), rows (path or function), usable,
    reason}."""
    out = []
    for name in csv_inputs(project):
        prof, path = csv_connector.profile(project / "input" / name, project / "work")
        rel = path.relative_to(project).as_posix()
        log(project, f"hub: profiled input/{name} ({prof['row_count']:,} rows, {len(prof['columns'])} columns) "
                     f"-> {rel}")
        out.append({"id": f"input/{name}", "file": name, "sheet": None, "profile": rel, "prof": prof,
                    "rows": project / "input" / name, "usable": True, "reason": ""})
    for name in xlsx_inputs(project):
        try:
            book, path = excel_connector.profile(project / "input" / name, project / "work")
        except excel_connector.WorkbookError as e:
            out.append({"id": f"input/{name}", "file": name, "sheet": None, "profile": "(none)", "prof": None,
                        "rows": None, "usable": False, "reason": f"The workbook could not be opened: {e}."})
            log(project, f"hub: input/{name} could not be opened as .xlsx: {e}")
            continue
        rel = path.relative_to(project).as_posix()
        for sh in book["sheets"]:
            sid = f"input/{name}#{sh['sheet']}"
            if sh["usable"]:
                bad = sh["unreadable_cell_count"]
                log(project, f"hub: profiled {sid} ({sh['row_count']:,} rows, {len(sh['columns'])} columns" +
                             (f", {bad} unreadable cells" if bad else "") + f") -> {rel}")
            else:
                log(project, f"hub: {sid} is not usable: {sh['reason']}")
            out.append({"id": sid, "file": name, "sheet": sh["sheet"], "profile": rel, "prof": sh,
                        "rows": excel_connector.sheet_rows(project / "input" / name, sh["sheet"]),
                        "usable": sh["usable"], "reason": sh.get("reason", "")})
    return out


def find_source(text, sources):
    """The source a recipe names: 'input/shop.xlsx#Sales', 'shop.xlsx#Sales', 'input/sales.csv' or 'sales.csv'."""
    want = (text or "").strip().strip("`").strip()
    want = want if want.startswith("input/") else "input/" + want
    return next((s for s in sources if s["id"] == want), None)


RECIPE_LINE = re.compile(r"^\s*[-*]?\s*`?([a-z0-9_]+)\s*(?:\[([^\]]+)\])?\s*:\s*(.+?)`?\s*$")


def is_none(text):
    return text.strip().strip(".").strip().lower() in ("", "none", "(none)", "n/a")


def run_recipes(project, reply, sources, k, fresh, used_names):
    """Validate and run one step's recipes in plain Python. Returns (ran, cannot, refused).

    ran: [(name, recipe text, result rel path)]; cannot: plain lines for status.md and summary.md;
    refused: recipes the planner wrote that are outside the vocabulary or do not fit the file.
    Results accumulate across the steps of one run (fresh=True only for step 1), and a name already used in this
    run is refused, so a number an earlier step put on a page never changes underneath it."""
    results_dir = project / "work" / "results"
    if fresh and results_dir.is_dir() and inside(project / "work", results_dir):
        shutil.rmtree(results_dir)                       # results from an earlier run must not be reused
    names = ["PLAN", "SAME PRODUCT", "DATE ORDER", "TOTAL ROWS", "RECIPES", "CHANGES", "CANNOT COMPUTE", "QUESTIONS", step_heading(k)]
    cannot = []
    for line in section(reply, "CANNOT COMPUTE", [x for x in names if x != "CANNOT COMPUTE"]).splitlines():
        line = line.strip().lstrip("-* ").strip()
        if not is_none(line):
            cannot.append(line[0].upper() + line[1:])
    usable = [s for s in sources if s["usable"]]
    ran, refused = [], []
    raw = section(reply, "RECIPES", [x for x in names if x != "RECIPES"])
    for line in raw.splitlines():
        if is_none(line) or line.strip().startswith("```"):
            continue
        m = RECIPE_LINE.match(line)
        if not m:
            cannot.append(f"Cannot compute '{line.strip()}' with the recipe list: it is not written as "
                          "name: step | step.")
            refused.append(line.strip())
            continue
        rname, named, text = m.group(1), m.group(2), m.group(3).strip()
        try:
            if rname in used_names:
                raise csv_connector.RecipeError(f"the name {rname} is already used in this run")
            if named:
                src = find_source(named, sources)
                if src is None:
                    raise csv_connector.RecipeError(f"there is no data source '{named.strip()}' (sources: "
                                                    f"{', '.join(s['id'] for s in sources)})")
                if not src["usable"]:
                    raise csv_connector.RecipeError(f"{src['id']} is not usable: {src['reason']}")
            elif len(usable) == 1:
                src = usable[0]
            else:
                raise csv_connector.RecipeError("it does not name its source, and there is more than one "
                                                f"({', '.join(s['id'] for s in usable)})")
            recipe = csv_connector.parse_recipe(text, src["prof"])
            result = csv_connector.run_recipe(src["rows"], recipe, src["prof"])
            result = {"source": src["id"], **result}
        except csv_connector.RecipeError as e:
            cannot.append(f"Cannot compute {rname} with the recipe list ({e}): {text}")
            log(project, f"hub: step {k} recipe {rname} refused: {e}")
            refused.append(rname)
            continue
        path = csv_connector.write_result(rname, result, project / "work")
        res_rel = path.relative_to(project).as_posix()
        log(project, f"hub: step {k} ran recipe {rname} on {src['id']} ({result['rows_scanned']:,} rows scanned, "
                     f"{result['rows_matched']:,} matched) -> {res_rel}")
        ran.append((rname, f"[{src['id']}] {text}", res_rel))
        used_names.add(rname)
    for line in own_lines(section(reply, "CHANGES", [x for x in names if x != "CHANGES"])):
        m = CHANGE_LINE.match(line)
        try:
            if not m:
                raise csv_connector.RecipeError("it is not written as new_name: later_result - earlier_result")
            cname, later, earlier = m.group(1), m.group(2), m.group(3)
            if cname in used_names:
                raise csv_connector.RecipeError(f"the name {cname} is already used in this run")
            result = compute_change(project, later, earlier, used_names)
        except csv_connector.RecipeError as e:
            cannot.append(f"Cannot compute the change '{line}' ({e})")
            log(project, f"hub: step {k} change refused: {line}: {e}")
            refused.append(line)
            continue
        path = csv_connector.write_result(cname, result, project / "work")
        res_rel = path.relative_to(project).as_posix()
        log(project, f"hub: step {k} computed change {cname} = {later} - {earlier} -> {res_rel}")
        ran.append((cname, f"change: {later} - {earlier}", res_rel))
        used_names.add(cname)
    return ran, cannot, refused


CHANGE_LINE = re.compile(r"^`?([a-z0-9_]+)\s*:\s*([a-z0-9_]+)\s*(?:-|minus)\s*([a-z0-9_]+)`?\.?$", re.I)
MERGE_LINE = re.compile(r"""^["'`]?(.+?)["'`]?\s*=\s*["'`]?(.+?)["'`]?(?:\s+because\b\s*(.*))?$""", re.I | re.S)


def own_lines(text):
    """The lines of a plan section, stopping at the next === heading (an empty section must not swallow the next
    one), without bullets, blanks or None."""
    out = []
    for line in text.splitlines():
        if line.strip().startswith("==="):
            break
        line = line.strip().lstrip("-*").strip()
        if line and not is_none(line) and not line.startswith("```"):
            out.append(line)
    return out


def compute_change(project, later, earlier, used_names):
    """Later minus earlier, for two results of this run: one number each, or tables with the same key column."""
    res = {}
    for nm in (later, earlier):
        f = project / "work" / "results" / f"{nm}.json"
        if nm not in used_names or not f.is_file():
            raise csv_connector.RecipeError(f"there is no result named {nm} in this run")
        res[nm] = json.loads(f.read_text(encoding="utf-8"))["result"]
    a, b = res[later], res[earlier]

    def diff(x, y):
        return round(x - y, 6) if isinstance(x, (int, float)) and isinstance(y, (int, float)) else None

    if "value" in a and "value" in b:
        return {"source": f"hub: {later} minus {earlier}", "recipe": f"change: {later} - {earlier}",
                "from": [f"work/results/{later}.json", f"work/results/{earlier}.json"],
                "result": {"earlier": b["value"], "later": a["value"], "change": diff(a["value"], b["value"]),
                           "measure": measure_of(project, earlier)}}
    if not ("columns" in a and "columns" in b):
        raise csv_connector.RecipeError("one result is a single number and the other is a table")
    ka, kb = a["columns"][0], b["columns"][0]
    if ka != kb:
        raise csv_connector.RecipeError(f"the tables have different key columns ({ka} and {kb})")
    va = next(c for c in a["columns"][1:] if c != "share")
    vb = next(c for c in b["columns"][1:] if c != "share")
    la = {r[ka]: r.get(va) for r in a["rows"]}
    lb = {r[kb]: r.get(vb) for r in b["rows"]}
    rows, notes = [], []
    for key in sorted(set(la) | set(lb), key=str):
        rows.append({ka: key, earlier: lb.get(key), later: la.get(key), "change": diff(la.get(key), lb.get(key))})
    one = sorted(str(k) for k in set(la) ^ set(lb))
    if one:
        notes.append(f"{len(one)} {ka} value{'s are' if len(one) != 1 else ' is'} in only one of the two results, so "
                     f"there is no change for {'them' if len(one) != 1 else 'it'}: {', '.join(one)}.")
    rows.sort(key=lambda r: (r["change"] is None, r["change"] if r["change"] is not None else 0, str(r[ka])))
    out = {"source": f"hub: {later} minus {earlier}", "recipe": f"change: {later} - {earlier}",
           "from": [f"work/results/{later}.json", f"work/results/{earlier}.json"],
           "result": {"columns": [ka, earlier, later, "change"], "rows": rows, "measure": va}}
    if notes:
        out["notes"] = notes
    return out


def measure_of(project, name):
    """The column a single-number result adds up, from its recipe (sum(revenue) -> revenue), for labels."""
    try:
        rec = json.loads((project / "work" / "results" / f"{name}.json").read_text(encoding="utf-8")).get("recipe", "")
    except (OSError, ValueError):
        return ""
    m = re.search(r"\b(?:sum|average|median|min|max)\(\s*([^),]+)\)\s*$", rec)
    return m.group(1).strip() if m else ("count" if rec.strip().endswith("count()") else "")


def parse_merges(reply):
    """The SAME PRODUCT section: ({spelling: name}, [{"from", "to", "because"}], [problems])."""
    names = ["PLAN", "DATE ORDER", "TOTAL ROWS", "RECIPES", "CHANGES", "CANNOT COMPUTE", "QUESTIONS", step_heading(1)]
    merges, records, problems = {}, [], []
    for line in own_lines(section(reply, "SAME PRODUCT", names)):
        m = MERGE_LINE.match(line)
        if not m:
            problems.append(f"'{line}' is not written as <spelling> = <name to use> because <reason>")
            continue
        frm, to, why = m.group(1).strip(), m.group(2).strip(), (m.group(3) or "").strip()
        if not why:
            problems.append(f"the merge '{frm} = {to}' gives no reason")
            continue
        if frm != to:
            merges[frm] = to
            records.append({"from": frm, "to": to, "because": why})
    for _ in range(10):                                   # a = b and b = c: a goes to c
        merges = {k: merges.get(v, v) for k, v in merges.items()}
    return merges, records, problems


def parse_date_order(reply):
    """The DATE ORDER section: ("day first" | "month first" | None, [problems])."""
    names = ["PLAN", "SAME PRODUCT", "TOTAL ROWS", "RECIPES", "CHANGES", "CANNOT COMPUTE", "QUESTIONS", step_heading(1)]
    lines = [l.strip().strip("`\"'.").lower() for l in own_lines(section(reply, "DATE ORDER", names))]
    lines = [l for l in lines if l and not is_none(l)]
    if not lines:
        return None, []
    if len(lines) == 1 and lines[0] in excel_connector.DATE_ORDERS:
        return lines[0], []
    return None, [f"the DATE ORDER line '{'; '.join(lines)}' is not 'day first', 'month first' or None"]


def parse_total_rows(reply):
    """The TOTAL ROWS section: ([(column, value, reason)], [problems])."""
    names = ["PLAN", "SAME PRODUCT", "DATE ORDER", "RECIPES", "CHANGES", "CANNOT COMPUTE", "QUESTIONS", step_heading(1)]
    out, problems = [], []
    for line in own_lines(section(reply, "TOTAL ROWS", names)):
        m = re.match(r"""^["'`]?(.+?)["'`]?\s*=\s*["'`]?(.+?)["'`]?(?:\s+because\b\s*(.*))?$""", line, re.I)
        if not m or not (m.group(3) or "").strip():
            problems.append(f"the TOTAL ROWS line '{line}' is not written as <column> = <value> because <reason>")
            continue
        out.append((m.group(1).strip(), m.group(2).strip(), m.group(3).strip()))
    return out, problems


def write_cleaning(project, sources, merges, records, date_order=None, totals=None):
    """work/results/data_cleaning.json: what the hub cleaned in each workbook, with the planner's merges."""
    out = {"source": "hub: the Excel connector's cleaning, in plain Python, before any recipe ran",
           "recipe": "cleaning (not a recipe)", "result": {"workbooks": [], "merges": []}, "notes": []}
    found = set()
    for name in dict.fromkeys(s["file"] for s in sources if s["sheet"]):
        rep_ = excel_connector.cleaning_report(project / "input" / name, merges, date_order, totals)
        for sh in rep_["sheets"]:
            found |= set(sh.get("merged_rows", {}))
        out["result"]["workbooks"].append({"file": f"input/{name}", **rep_})
    for r in records:
        rows = sum(sh.get("merged_rows", {}).get(r["from"], 0) for wb in out["result"]["workbooks"]
                   for sh in wb["sheets"])
        out["result"]["merges"].append({**r, "rows_renamed": rows})
        if r["from"] not in found:
            out["notes"].append(f"The merge '{r['from']} = {r['to']}' changed no row: no sheet has the spelling "
                                f"'{r['from']}'.")
    if any(sh.get("slash_dates") for wb in out["result"]["workbooks"] for sh in wb["sheets"]):
        out["result"]["date_order"] = date_order or "not settled"
    if any(not s["sheet"] for s in sources) and records:
        out["notes"].append("Merges apply to Excel sheets only; CSV files are used as they are.")
    if not out["notes"]:
        del out["notes"]
    path = csv_connector.write_result("data_cleaning", out, project / "work")
    return path.relative_to(project).as_posix(), out


def verify(slug, project, vision, step_prompt, tag, out_name, protect, run_dir, csv_mode, ctx):
    set_status(slug, "verifying", f"Step {ctx['k']} of {ctx['n']}: the verifier is checking the result against the "
                                  "vision and " + ("the hub-computed results." if csv_mode else "input/."))
    prompt = (csv_verifier_prompt if csv_mode else verifier_prompt)(vision, step_prompt, project, run_dir, ctx)
    report = step(project, protect, "verifier", prompt, tag)
    safe_write(project / "work" / out_name, report + "\n")
    verdict = section(report, "VERDICT", ["FAILED ITEMS", "CHECKLIST"]).upper()
    checklist = section(report, "CHECKLIST", ["VERDICT", "FAILED ITEMS"])
    has_fail = bool(re.search(r"^\s*-\s*\[FAIL\]", checklist, re.M | re.I))
    passed = verdict.startswith("PASS") and not has_fail
    failed = section(report, "FAILED ITEMS", ["CHECKLIST", "VERDICT"])
    if is_none(failed or ""):
        failed = ""
    if not verdict.startswith(("PASS", "FAIL")):
        failed = failed or "Verdict not readable."
    elif verdict.startswith("PASS") and has_fail:
        failed = failed or "The verdict said PASS but a checklist item is FAIL."
        log(project, f"hub: {tag} said PASS with a FAIL item in its checklist; counted as FAIL")
    notcomp = [re.sub(r"^\s*-\s*\[NOT COMPUTED\]\s*", "", l).strip()
               for l in checklist.splitlines() if re.match(r"^\s*-\s*\[NOT COMPUTED\]", l, re.I)]
    if csv_mode:
        gate_ok, gate_msg = hub_gate(project, run_dir, f"step {ctx['k']}, {tag}")
        if not gate_ok:
            if passed:
                log(project, f"hub: {tag} said PASS but the hub's own gate failed; counted as FAIL")
            passed = False
            failed = (failed + " " if failed else "") + gate_msg
            report += "\n\n=== HUB GATE (plain Python, overrides the verdict above) ===\n" + gate_msg + "\n"
            safe_write(project / "work" / out_name, report + "\n")
    return passed, failed, report, notcomp


GATE_FILE = "work/hub-gate.md"


def gate_report(project):
    """Trace every number in report.md (written by the hub) to a result file. When one does not trace, the report is
    held back: moved to work/report-held-back.md, and report.md says so. Returns True when every number traces."""
    f = project / "work" / "independent-check.md"
    m = re.search(r"Numbers compared: (\d+)\. Mismatches: (\d+)\.", f.read_text(encoding="utf-8") if f.is_file() else "")
    ok, _ = hub_gate(project, None, "report.md", pages=[project / "report.md"],
                     extra=[int(m.group(1)), int(m.group(2))] if m else [])
    if not ok:
        safe_move(project / "report.md", project / "work" / "report-held-back.md")
        safe_write(project / "report.md", "# Report\n\nHeld back. Every step passed its checks, but some numbers in "
                   "the report trace to no result file, so the hub did not release it. The list is in "
                   "work/hub-gate.md; the held-back report is work/report-held-back.md.\n")
    return ok


def independent_check(project):
    """tests/independent_recompute.py: a second implementation that shares no code with connectors/ and reads the raw
    input itself. Run as its own process. Returns (ok, one line)."""
    try:
        r = subprocess.run([sys.executable, "-B", str(HERE / "tests" / "independent_recompute.py"), str(project)],
                           capture_output=True, text=True, timeout=600, cwd=str(HERE))
        line = (r.stdout.strip().splitlines() or [r.stderr.strip()[-300:] or "no output"])[-1]
        return r.returncode == 0, line
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"the independent check could not run ({type(e).__name__}: {e})"


def hub_gate(project, run_dir, label, pages=None, extra=()):
    """Iteration 8: the hub's own gate, in plain Python, whatever any model said. (1) The independent recompute must
    match every number in every result file. (2) Every number on the staged pages must trace to a result file.
    Writes both to work/hub-gate.md. Returns (ok, plain message)."""
    ok1, line1 = independent_check(project)
    if pages is None:
        root = project / run_dir
        pages = sorted(f for f in root.rglob("*") if f.is_file() and f.suffix.lower() in (".html", ".htm", ".md"))
    ok2, lines = number_trace.trace(project, pages, label, extra)
    with open(project / GATE_FILE, "a", encoding="utf-8") as f:
        f.write("\n".join([f"\n# Hub gate {now()}: {label}", "",
                           f"## Independent recompute: {'PASS' if ok1 else 'FAIL'}", "", line1 +
                           ". Detail: work/independent-check.md.", ""] + lines) + "\n")
    log(project, f"hub: gate ({label}): independent recompute {'PASS' if ok1 else 'FAIL'}, number trace "
                 f"{'PASS' if ok2 else 'FAIL'}")
    msg = []
    if not ok1:
        msg.append(f"Hub gate: the independent recompute did not match ({line1}); see work/independent-check.md.")
    if not ok2:
        bad = [l for l in lines if l.startswith("| ") and not l.startswith("| Page")]
        msg.append("Hub gate: these numbers on the page trace to no result file, so remove them or show only "
                   "numbers from the result files: " + "; ".join(
                       f"{c[2].strip()} (in: {c[3].strip()[:90]})" for c in (l.split("|") for l in bad[:12])) + ".")
    return ok1 and ok2, " ".join(msg)


def build(slug, project, step_prompt, tag, out_name, protect, run_dir, csv_mode, ctx):
    set_status(slug, "building", f"Step {ctx['k']} of {ctx['n']}: the builder is working. It writes into its "
                                 "staging folder only.")
    (project / run_dir).mkdir(parents=True, exist_ok=True)
    before = snapshot(project)
    rules = csv_builder_rules(project, run_dir) if csv_mode else builder_rules(run_dir)
    summary = step(project, protect, "builder", step_prompt + rules, tag)
    safe_write(project / "work" / out_name, summary + "\n")
    after = snapshot(project)
    strays = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if strays:
        log(project, "WARNING builder changed files outside its staging folder: " + ", ".join(strays))
    return strays


def clear_old_staging(project):
    """Move leftovers from an earlier run out of the way so every step's staging starts empty."""
    staging = project / "output" / ".staging"
    if not staging.is_dir():
        return
    for d in sorted(staging.iterdir()):
        if not d.is_dir() or d.name.startswith(("set-aside-", "failed-")):
            continue
        if any(p.is_file() for p in d.rglob("*")):
            dest = staging / f"set-aside-{stamp()}" / d.name
            safe_move(d, dest)
            log(project, f"moved leftover staging {d.name} to output/.staging/{dest.parent.name}/{d.name}")
        else:
            shutil.rmtree(d, ignore_errors=True)


def promote(project, run_dir):
    """Move every file from the staging run into output/. Never overwrite: old files go to output/history/."""
    src_root = project / run_dir
    promoted = []
    for f in sorted(p for p in src_root.rglob("*") if p.is_file()):
        rel = f.relative_to(src_root)
        dest = project / "output" / rel
        if dest.exists():
            hist = project / "output" / "history" / rel.parent / f"{dest.stem}-{stamp()}{dest.suffix}"
            n = 2
            while hist.exists():
                hist = hist.with_name(f"{dest.stem}-{stamp()}-{n}{dest.suffix}")
                n += 1
            safe_move(dest, hist)
            log(project, f"moved old output/{rel.as_posix()} to {hist.relative_to(project).as_posix()}")
        safe_move(f, dest)
        promoted.append(f"output/{rel.as_posix()}")
        log(project, f"promoted output/{rel.as_posix()} from staging {Path(run_dir).relative_to('output/.staging')}")
    shutil.rmtree(src_root, ignore_errors=True)
    return promoted


def set_aside(project, run_dirs):
    dest_root = project / "output" / ".staging" / f"failed-{stamp()}"
    for rd in run_dirs:
        d = project / rd
        if d.is_dir():
            name = Path(rd).relative_to("output/.staging").as_posix().replace("/", "-")
            safe_move(d, dest_root / name)
            log(project, f"set aside staging {name} in output/.staging/{dest_root.name}/ (not promoted)")
    return dest_root


def computed_lines(computed):
    """Summary lines for CSV mode: profiles, recipes the hub ran, and what could not be computed."""
    if not computed:
        return []
    lines = ["## Computed by the hub", "",
             "No data file was read by a model. The hub profiled them and ran these recipes in plain Python:", ""]
    lines += [f"- profile: {p}" for p in computed.get("profiles", [])]
    if computed.get("cleaning"):
        lines.append(f"- what the hub cleaned (duplicates, merges, missing values, text dates, names on one sheet "
                     f"only): {computed['cleaning']}")
    lines += [f"- step {k}, {n}: `{t}` -> {r}" for k, n, t, r in computed.get("ran", [])] or ["- (no recipes ran)"]
    lines.append("")
    if computed.get("unusable"):
        lines += ["## Not usable", ""] + [f"- {u}" for u in computed["unusable"]] + [""]
    if computed.get("cannot"):
        lines += ["## Not computed", ""] + [f"- {c}" for c in computed["cannot"]] + [""]
    if computed.get("needs"):
        lines += ["## Builder asked for numbers it did not have (not computed)", ""]
        lines += [f"- {n}" for n in computed["needs"]] + [""]
    return lines


def step_line(s):
    k = s["k"]
    if s["status"] == "refused":
        return f"- Step {k}: stopped before building. {s['why']} Nothing was built for this step."
    if s["status"] == "question":
        return f"- Step {k}: not started. {s['why']}"
    if s["status"] == "error":
        return f"- Step {k}: did not finish. {s['why']}"
    files = f"work/verification-step-{k}.md" + (f" and work/verification-step-{k}-fix.md" if s["retried"] else "")
    if s["status"] == "pass":
        text = f"- Step {k}: PASS" + (" after one fix retry" if s["retried"] else "") + \
               f". Promoted {', '.join(s['promoted']) or '(no files)'}. See {files}."
        if s.get("notcomp"):
            text += " Not delivered because the recipe list cannot compute them: " + "; ".join(s["notcomp"]) + "."
        return text
    return (f"- Step {k}: FAIL after one fix retry. Not promoted; the builder's files were set aside in "
            f"{s['aside']}/. Missing or wrong: {' '.join((s['failed'] or 'see ' + files).split())}")


def write_summary(project, vision, plan, n, steps, computed=None, strays=()):
    outs = [f for f in list_files(project, "output") if not f.startswith("output/history/")]
    done = [s for s in steps if s["status"] == "pass"]
    lines = ["# Summary", "", "## Vision", "", vision, "", "## Plan", "", plan or "(plan not available)", "",
             "## Steps", "", f"The plan has {n} step{'s' if n != 1 else ''}. {len(done)} of {n} passed and "
             f"{'was' if len(done) == 1 else 'were'} promoted.", ""]
    lines += [step_line(s) for s in steps]
    for k in range(len(steps) + 1, n + 1):
        lines.append(f"- Step {k}: not run, because step {len(steps)} did not pass.")
    lines.append("")
    if steps and steps[-1]["status"] != "pass":
        last = steps[-1]["k"]
        lines += [f"The run stopped at step {last}. " + (("Step 1 passed and its output was kept. " if last == 2 else
                   f"Steps 1 to {last - 1} passed and their output was kept. ") if last > 1 else "Nothing was promoted. ") +
                  ("What is missing: the parts of the vision the plan gives to " +
                   (f"steps {last} to {n}." if last < n else f"step {last}.")), ""]
    if not steps or (steps[0]["status"] in ("refused", "question")):
        lines += ["Nothing was built, so there was nothing to verify.", ""]
    else:
        used = {r: model_of(project, r) for r in ROLES}
        lines += ["## Models", "", "Planner " + used["planner"] + ", builder " + used["builder"] + ", verifier " +
                  used["verifier"] + " (see work/models.md). Who handed what to whom is in work/conversation.md.",
                  ("All three roles ran on Claude Code, as separate `claude -p` calls with different prompts. No other "
                   "model checked this work." if set(used.values()) == {"claude"} else
                   "The roles ran on different models."), ""]
    lines += computed_lines(computed)
    lines += ["## Output files", ""] + ([f"- {f}" for f in outs] or ["- (none)"])
    if strays:
        lines += ["", "## Warning", "", "The builder changed files outside its staging folder: " + ", ".join(strays)]
    safe_write(project / "work" / "summary.md", "\n".join(lines) + "\n")


# ---------------------------------------------------------------- report.md (step 1d)
MONEY_WORDS = ("revenue", "price", "amount", "sales", "cost", "total")


def fmt_number(v, column, agg=None):
    """A result value in plain words, with its unit. Values come from the result files, never from a model."""
    col = (column or "").lower()
    if isinstance(v, bool) or v is None or not isinstance(v, (int, float)):
        return str(v)
    if col == "share":
        return f"{v * 100:.1f}%"
    if agg == "count" or col == "count":
        return f"{int(v):,} rows"
    if agg == "distinct":
        return f"{int(v):,} different {col + 's' if col else 'values'}"
    if any(w in col for w in MONEY_WORDS):
        return f"-${-v:,.2f}" if v < 0 else f"${v:,.2f}"
    unit = f" {col}" if col else ""
    if float(v).is_integer():
        return f"{int(v):,}{unit}"
    return f"{v:,.2f}{unit}"


def headline_lines(project, computed, passed_steps, limit=5):
    lines = []
    for k, name, text, rel in (computed or {}).get("ran", []):
        if k not in passed_steps:
            continue
        try:
            data = json.loads((project / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        res = data.get("result") or {}
        title = name.replace("_", " ").capitalize()
        m = re.search(r"\b(sum|average|median|min|max|count|distinct)\(\s*([^),]*)", text)
        agg, col = (m.group(1), m.group(2).strip()) if m else (None, "")
        if "value" in res:
            lines.append(f"- {title}: {fmt_number(res['value'], col, agg)}")
            continue
        cols, rows = res.get("columns") or [], res.get("rows") or []
        if not cols or not rows:
            lines.append(f"- {title}: no rows")
            continue
        key, vals = cols[0], cols[1:]
        gm = re.search(r"group_by\(\s*[^,]+,\s*(\w+)\s*,\s*([^)]*)\)", text)
        gagg = gm.group(1) if gm else None
        parts = []
        for r in rows[:limit]:
            shown = []
            for c in vals:
                shown.append(fmt_number(r.get(c), c, gagg if c not in ("share",) else None))
            parts.append(f"{r.get(key)}: " + (f"{shown[0]} ({', '.join(shown[1:])})" if len(shown) > 1 else shown[0]))
        more = f"; and {len(rows) - limit} more in {rel}" if len(rows) > limit else ""
        lines.append(f"- {title}: " + "; ".join(parts) + more)
    return lines


def write_report(project, vision, steps, computed, n, questions=(), unanswered=()):
    """report.md at the project top: one page, plain words. Replaces any earlier report. Returns its path."""
    passed = {s["k"] for s in steps if s["status"] == "pass"}
    outs = list(dict.fromkeys(f for s in steps for f in s.get("promoted", [])))      # this run's pages only
    all_passed = len(passed) == n and steps and steps[-1]["status"] == "pass"
    lines = ["# Report", "", f"Written by the Distill hub {now()}.", "",
             "**What you asked:** " + " ".join(vision.split()), ""]
    if questions:
        lines += ["**What was built:** nothing yet. The run is paused, waiting for your answers.", "",
                  "**The question" + ("s" if len(questions) != 1 else "") + ":**", ""] + [f"- {q}" for q in questions] + [
                  "", "**What to do next:** at the end of ask.md, add a heading \"## Answers\" and one line per question "
                      "number, for example \"1. Use the units column on the Sales sheet.\" Save ask.md. The hub picks "
                      "the run back up where it stopped, and this report is replaced.", ""]
        safe_write(project / "report.md", "\n".join(lines) + "\n")
        return str(project / "report.md")
    if unanswered:
        lines += ["**What was built:** nothing. The run stopped because the questions are still not answered after "
                  "two rounds of follow-up questions.", "",
                  "**What is still missing:**", ""] + [f"- {q}" for q in unanswered] + [
                  "", "**What you need to do for the run to finish:** answer each question above under \"## Answers\" at "
                      "the end of ask.md (one line per question number), using names that are in your file. Or "
                      "rewrite the request itself so it says exactly which column or sheet it means; a changed request "
                      "starts a fresh run.", ""]
        safe_write(project / "report.md", "\n".join(lines) + "\n")
        return str(project / "report.md")
    if all_passed and outs:
        return write_owner_report(project, vision, steps, computed, outs,
                                  ["# Report", "", f"Written {now()}.", "", "**What you asked:** " + " ".join(vision.split()), ""])
    built = ", ".join(outs) if outs and passed else ""
    lines += ["**What was built:** " + (f"{built}, a static page you can open in a browser." if built else
                                         "nothing. No page passed its check, so nothing was put in output/."), ""]
    heads = headline_lines(project, computed, passed)
    if heads:
        lines += ["**Headline numbers** (copied by the hub from the checked result files in work/results/):", ""]
        lines += heads + [""]
    cannot = list((computed or {}).get("cannot", [])) + [f"Asked for by the builder: {x}" for x in
                                                         (computed or {}).get("needs", [])]
    cannot += [f"Not delivered: {x}" for s in steps for x in s.get("notcomp", [])]
    lines += ["**What it could not do:**" + (" nothing. Everything asked for was delivered." if not cannot and
                                             all_passed else ""), ""]
    if cannot:
        lines += [f"- {c}" for c in cannot] + [""]
    elif not all_passed:
        lines += ["- See the verification below.", ""]
    if all_passed:
        ver = f"Passed. A separate model checked every number on the page against the result files ({n} step" + \
              ("s" if n != 1 else "") + ")."
    else:
        last = steps[-1] if steps else {"k": 1, "status": "error", "why": "The run did not start."}
        if last["status"] == "refused":
            ver = "Not run, because nothing was built. " + last["why"]
        elif last["status"] == "fail":
            ver = (f"Failed at step {last['k']} of {n}, after one retry. " +
                   short(last.get("failed") or "See work/summary.md.", 300))
        else:
            ver = f"Not finished. {short(last.get('why') or '', 300)}"
        if passed:
            ver += f" Steps that passed before it: {', '.join(str(k) for k in sorted(passed))}; their page was kept."
    lines += ["**Verification:** " + ver, ""]
    nxt = (f"open {outs[0]}." if outs and passed else "read work/summary.md to see where the run stopped.")
    lines += ["**What to look at next:** " + nxt[0].upper() + nxt[1:] + " The plan the models followed is in "
              "work/plan.md, and who handed what to whom is in work/conversation.md. To ask something else, edit "
              "ask.md and save it: the hub runs again and replaces this report.", ""]
    safe_write(project / "report.md", "\n".join(lines) + "\n")
    return str(project / "report.md")


OP_WORDS = {"=": "is", "!=": "is not", ">": "is more than", "<": "is less than", ">=": "is on or after",
            "<=": "is on or before"}
AGG_WORDS = {"sum": "added up", "average": "the average of", "median": "the middle value of", "min": "the smallest",
             "max": "the largest", "count": "counted the rows", "distinct": "counted the different values of"}


def how_computed(data):
    """How a result was worked out, in plain words, from its result file: the rows used, the steps, the row counts.
    Hub text from the recipe; never from a model."""
    recipe = data.get("recipe", "")
    if recipe.startswith("change:"):
        later, earlier = [x.strip().replace("_", " ") for x in recipe.split(":", 1)[1].split(" - ")]
        return f"{later} minus {earlier}"
    src = data.get("source", "")
    where = src.split("#", 1)[1] + " sheet" if "#" in src else src.split("/")[-1]
    conds, made, what = [], [], ""
    for st in [x.strip() for x in recipe.split("|") if x.strip()]:
        m = re.match(r"^([a-z_]+)\((.*)\)$", st)
        if not m:
            continue
        op, args = m.group(1), [a.strip() for a in m.group(2).split(",")]
        if op == "filter" and len(args) == 3:
            word = OP_WORDS.get(args[1], args[1])
            if not re.match(r"\d{4}-\d\d", args[2]):
                word = word.replace("on or after", "at least").replace("on or before", "at most")
            conds.append(f"{args[0]} {word} {args[2]}")
        elif op == "compute" and len(args) == 4:
            made.append(f"{args[0]} = {args[1]} {args[2].replace('*', 'times').replace('/', 'divided by')} {args[3]}")
        elif op == "group_by" and len(args) == 3:
            key = args[0].replace("month(", "month of ").rstrip(")")
            what = (f"counted the rows for each {key}" if args[1] == "count" else
                    f"{AGG_WORDS.get(args[1], args[1])} {args[2]} for each {key}")
        elif op in AGG_WORDS:
            what = AGG_WORDS[op] if op == "count" else f"{AGG_WORDS[op]} {args[0]}"
        elif op == "share":
            what += ", then each one's share of the total"
        elif op in ("top", "limit"):
            made.append(f"kept the top {args[0]}")
    rows = (f"the {data['rows_matched']:,} of {data['rows_scanned']:,} rows on the {where}"
            if "rows_matched" in data else f"the rows on the {where}")
    out = f"{what or 'worked out'} over {rows}" + (" where " + " and ".join(conds) if conds else "")
    if made:
        out += "; " + "; ".join(made)
    missing = [n for n in data.get("notes", []) if re.match(r"^[\d,]+ matched rows had no", n)]
    if missing:
        out += "; " + missing[0].rstrip(".").replace("matched rows", "of those rows")
    return out


def owner_lines(project, computed, passed_steps, limit=12):
    """The checked results in plain words, for report.md: one block per result, every number copied from the
    result files (never from a model). Returns (lines, leaders), leaders = {result title: (key column, top row key)}."""
    lines, leaders = [], {}
    for k, name, text, rel in (computed or {}).get("ran", []):
        if k not in passed_steps:
            continue
        try:
            data = json.loads((project / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        res = data.get("result") or {}
        title = name.replace("_", " ").capitalize()
        how = f"  - How: {how_computed(data)}."
        if "change" in res and "earlier" in res:           # a change between two single numbers (Iteration 6)
            parts = text.replace("change:", "").split(" - ")
            la_, ea = (parts[0].strip(), parts[1].strip()) if len(parts) == 2 else ("later", "earlier")
            ms = res.get("measure") or ""
            lines.append(f"- {title}: {ea.replace('_', ' ')} {fmt_number(res['earlier'], ms)}, "
                         f"{la_.replace('_', ' ')} {fmt_number(res['later'], ms)}, change "
                         f"{fmt_number(res['change'], ms)}")
            lines.append(how)
            continue
        m = re.search(r"\b(sum|average|median|min|max|count|distinct)\(\s*([^),]*)", text)
        agg, col = (m.group(1), m.group(2).strip()) if m else (None, "")
        if "value" in res:
            lines.append(f"- {title}: {fmt_number(res['value'], col, agg)}")
            lines.append(how)
            continue
        cols, rows = res.get("columns") or [], res.get("rows") or []
        if not cols or not rows:
            lines.append(f"- {title}: nothing to show")
            lines.append(how)
            continue
        key, vals = cols[0], [c for c in cols[1:] if c != "share"]
        gm = re.search(r"group_by\(\s*[^,]+,\s*(\w+)\s*,\s*([^)]*)\)", text)
        gagg = gm.group(1) if gm else None
        lines.append(f"- {title}:")
        lines.append(how)
        for r in rows[:limit]:
            if res.get("measure") and vals and vals[-1] == "change":      # a change table (Iteration 6)
                shown = ", ".join(f"{c.replace('_', ' ')} {fmt_number(r.get(c), res['measure'])}" for c in vals)
                lines.append(f"  - {r.get(key)}: {shown}")
                continue
            shown = ", ".join(fmt_number(r.get(c), c, gagg) for c in vals)
            share = f" ({r['share'] * 100:.1f}% of the total)" if isinstance(r.get("share"), (int, float)) else ""
            lines.append(f"  - {r.get(key)}: {shown}{share}")
        if len(rows) > limit:
            lines.append(f"  - and {len(rows) - limit} more on the page")
        if re.search(r"sort\([^,]+,\s*desc\)", text) and key != "month":
            leaders[title] = (key, rows[0].get(key), vals[0] if vals else "")
    return lines, leaders


def plain_cannot(c):
    """A 'cannot compute' line in plain words: no recipe-list jargon, no file paths."""
    c = re.sub(r"\s*with the recipe list\b.*$", "", c.strip(), flags=re.I)
    c = re.sub(r"^\s*Cannot compute\s+", "", c, flags=re.I)
    c = re.sub(r"\s*\(?input/[^\s)]*\)?", "", c)
    return c[:1].upper() + c[1:] if c else c


DASHES = {chr(0x2014): "-", chr(0x2013): "-", chr(0x2012): "-", chr(0x2212): "-"}


def no_dashes(text):
    for a, b in DASHES.items():
        text = text.replace(a, b)
    return text


def recommendation_lines(project, outs):
    """The builder's verified output/recommendation.md, its headings as bold lines, for report.md."""
    f = project / "output" / "recommendation.md"
    if "output/recommendation.md" not in outs or not f.is_file():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").strip().splitlines():
        m = re.match(r"^#{1,6}\s*(.+?)\s*#*$", line)
        if m and m.group(1).lower().rstrip(":") in ("recommendation", "why", "what would change this",
                                                     "what the data cannot answer"):
            out += ["", f"**{m.group(1).rstrip(':')}:**", ""]
        elif m:
            out.append(f"**{no_dashes(m.group(1))}**")
        else:
            out.append(no_dashes(line))
    while out and not out[0].strip():
        out.pop(0)
    tidy = []
    for line in out:
        if line.strip() or (tidy and tidy[-1].strip()):
            tidy.append(line)
    return tidy + ([""] if tidy and tidy[-1].strip() else [])


def recommendation_parts(project, outs):
    """output/recommendation.md split by its four headings: {heading: [lines]}, plus "title" for any other heading."""
    f = project / "output" / "recommendation.md"
    if "output/recommendation.md" not in outs or not f.is_file():
        return {}
    parts, cur = {"title": []}, "title"
    for line in f.read_text(encoding="utf-8").strip().splitlines():
        m = re.match(r"^#{1,6}\s*(.+?)\s*#*$", line)
        h = m.group(1).lower().rstrip(":") if m else ""
        if h in ("recommendation", "why", "what would change this", "what the data cannot answer"):
            cur = h
            parts[cur] = []
        elif m:
            parts["title"].append(f"**{no_dashes(m.group(1))}**")
        elif line.strip() or (parts[cur] and parts[cur][-1].strip()):
            parts[cur].append(no_dashes(line))
    return {k: [x for x in v] for k, v in parts.items()}


def bullets(lines):
    """Lines as a bullet list: lines already bulleted stay, plain paragraphs become one bullet each."""
    return [l if re.match(r"^\s*([-*] |\|)", l) or not l.strip() else f"- {l.strip()}" for l in lines]


def checked_line(project):
    """'Checked', from what the hub's gate actually wrote (work/independent-check.md), never assumed."""
    f = project / "work" / "independent-check.md"
    txt = f.read_text(encoding="utf-8") if f.is_file() else ""
    m = re.search(r"Numbers compared: (\d+)\. Mismatches: (\d+)\.", txt)
    if not m:
        return ["**Checked:** the independent check did not run, so these numbers were not checked a second time.", ""]
    return [f"**Checked:** a second program, separate from the one that did the work, read your file again, cleaned it "
            f"by the same written rules and worked every number out again on its own: {int(m.group(1)):,} numbers "
            f"compared, {int(m.group(2)):,} different. Every number on the page was also traced back to those results "
            "before the page was released.", ""]


def cleaning_lines(project, computed):
    """'How your data was cleaned', in plain words, from work/results/data_cleaning.json (hub numbers only)."""
    rel = (computed or {}).get("cleaning")
    if not rel or not (project / rel).is_file():
        return []
    res = json.loads((project / rel).read_text(encoding="utf-8"))["result"]
    lines = ["**How your data was cleaned:** Distill cleaned the file the same way every time, before working "
             "anything out.", ""]
    for wb in res["workbooks"]:
        fname = wb["file"].split("/", 1)[-1]
        for sh in wb["sheets"]:
            d = sh["duplicate_rows_removed"]
            lines.append(f"- {fname}, sheet {sh['sheet']}: {sh['rows_in_file']:,} rows in the file. " +
                         (f"{d:,} were exact copies of another row and were counted once, leaving "
                          f"{sh['rows_after_cleaning']:,}." if d else "No duplicate rows."))
            if sh["text_dates_parsed"] or sh["text_dates_unreadable"]:
                lines.append(f"  - {sh['text_dates_parsed']:,} dates were typed as text and were read as dates" +
                             (f"; {sh['text_dates_unreadable']:,} could not be read and are left out of anything by "
                              "date: " + ", ".join(u["cell"] for u in sh["unreadable_dates"][:10])
                              if sh["text_dates_unreadable"] else "") + ".")
            for tr in sh.get("total_rows_removed", []):
                lines.append(f"  - Row {tr['row']} was left out as a total row: {no_dashes(tr['why']).rstrip('.')}.")
            if sh.get("text_cells_trimmed"):
                n = sh["text_cells_trimmed"]
                lines.append(f"  - {n:,} text cell{'s' if n != 1 else ''} had spaces at the start or end, which were "
                             "removed before anything was matched.")
            for col, n in sh.get("money_text_read", {}).items():
                lines.append(f"  - {n:,} {col} cell{'s were' if n != 1 else ' was'} money written as text (with a "
                             "currency sign or commas) and read as numbers.")
            for sd in sh.get("slash_dates", []):
                ex = " and ".join(f'"{x}"' for x in sd["examples"][:2])
                lines.append(f"  - {sd['count']:,} dates in {sd['column']} were written with slashes, like {ex}. " +
                             (f"They were read {res.get('date_order')}, as you said." if res.get("date_order") in
                              excel_connector.DATE_ORDERS else "The order (day first or month first) was not settled, "
                              "so they were not read and those rows are left out of anything by date."))
            for col, n in sh.get("missing_values", {}).items():
                extra = (" They are left out of revenue; their units still count." if col == "price" else
                         f" They are left out of anything that adds up {col}.")
                lines.append(f"  - {n:,} row{'s have' if n != 1 else ' has'} no {col}.{extra}")
    for m in res.get("merges", []):
        lines.append(f"- \"{m['from']}\" was counted as \"{m['to']}\" ({m['rows_renamed']:,} row"
                     f"{'s' if m['rows_renamed'] != 1 else ''}), because {no_dashes(m['because']).rstrip('.')}.")
    for wb in res["workbooks"]:
        for u in wb.get("only_on_one_sheet", []):
            for sh, vals in u["only_on"].items():
                others = [x for x in u["sheets"] if x != sh]
                lines.append(f"- On the {sh} sheet only, not on {' or '.join(others)}: {', '.join(vals)}. "
                             "Not matched to anything and not dropped.")
    return lines + [""]


def write_owner_report(project, vision, steps, computed, outs, head):
    """report.md for a finished run, for the owner: what was asked, what was found, the numbers in plain words,
    what could not be done, and what to do next. No jargon, no model names, no file paths. The technical record
    stays in work/summary.md."""
    passed = {s["k"] for s in steps if s["status"] == "pass"}
    found, leaders = owner_lines(project, computed, passed)
    cannot = [plain_cannot(c) for c in (computed or {}).get("cannot", [])]
    cannot += [plain_cannot(x.split(":", 1)[-1]) for x in (computed or {}).get("needs", [])]
    lines = list(head)
    lines += ["**What we found:** every number, with how it was worked out.", ""]
    lines += found or ["- The page has the answer; there were no numbers to list here."]
    lines += [""]
    lines += cleaning_lines(project, computed)
    lines += checked_line(project)
    nxt = ["- Open the page in this project's output folder to see the full tables."]
    tops = list(leaders.items())
    for (t1, (k1, v1, c1)), (t2, (k2, v2, c2)) in itertools.combinations(tops, 2):
        if k1 == k2 and v1 != v2 and c1 != c2:
            nxt.append(f"- {v1} leads on {c1.replace('_', ' ')}, but {v2} leads on {c2.replace('_', ' ')}. That gap may be "
                       "worth a look, for example at prices or what each one costs you.")
            break
    if cannot:
        nxt.append("- For anything under \"What the numbers cannot settle\" that Distill could not work out, add it to your file as its own column (for "
                   "example in Excel) and ask again.")
    nxt.append("- To ask something else, change your request and save it. The page and this report are replaced.")
    rec = recommendation_parts(project, outs)
    lines += ["## Decision", ""] + rec.get("title", [])
    lines += ["", "**What to do:**", ""]
    if rec.get("recommendation"):
        lines += [l for l in rec["recommendation"]] + [""]
        if rec.get("why"):
            lines += ["Why:", ""] + bullets(rec["why"]) + [""]
    else:
        lines += ["You asked for numbers, not a decision, so Distill does not recommend an action. The numbers are "
                  "above.", ""]
    settle = bullets(rec.get("what the data cannot answer", []))
    settle += [f"- {c}. Distill cannot work this out from your file yet." for c in cannot]
    lines += ["**What the numbers cannot settle:**", ""] + (settle or ["- Nothing was flagged as beyond the numbers."]) + [""]
    lines += ["**What to check next:**", ""] + [l for l in bullets(rec.get("what would change this", [])) if l.strip()]
    lines += nxt + [""]
    lines = [l for i, l in enumerate(lines) if l.strip() or (i and lines[i - 1].strip())]
    safe_write(project / "report.md", "\n".join(lines) + "\n")
    return str(project / "report.md")


def plan_step_count(plan):
    # An amended plan starts with a "Questions and answers:" block (Iteration 5, step 3); its lines are not steps.
    plan = re.sub(r"^\s*Questions and answers:.*?(?:\n\s*\n|\Z)", "", plan or "", flags=re.S | re.I)
    nums = [int(x) for x in re.findall(r"^(\d+)[.)]", plan or "", re.M)]      # step numbers start a line
    return max([x for x in nums if 1 <= x <= MAX_STEPS], default=1)


def short(text, limit=220):
    one = " ".join((text or "").split())
    return one if len(one) <= limit else one[:limit].rsplit(" ", 1)[0] + "..."


# ---------------------------------------------------------------- questions in files (Iteration 5, step 3)
MAX_QUESTION_ROUNDS = 3            # the first round of questions plus at most two rounds of follow-ups
ANSWERS_HEAD = re.compile(r"^#{1,6}[ \t]*answers[ \t]*:?[ \t]*$", re.I | re.M)
QUESTION_LINE = re.compile(r"^\s*(?:[-*]\s*)?(\d+)[.)]\s+(.*)$")


def split_ask(text):
    """ask.md as (the ask, {question number: answer}). Answers are the numbered lines under a "## Answers" heading
    at the end; the ask is everything above it."""
    m = ANSWERS_HEAD.search(text or "")
    if not m:
        return (text or "").strip(), {}
    answers, cur = {}, None
    for line in text[m.end():].splitlines():
        if line.lstrip().startswith("#"):
            break
        mm = QUESTION_LINE.match(line)
        if mm:
            cur = int(mm.group(1))
            answers[cur] = mm.group(2).strip()
        elif cur is not None and line.strip():
            answers[cur] = (answers[cur] + " " + line.strip()).strip()
    return text[:m.start()].strip(), answers


def norm_ask(text):
    return " ".join((text or "").split())


def input_digests(project):
    return {n: r.get("sha256") for n, r in read_manifest(project).get("files", {}).items()}


def output_files(project):
    return sorted(f for f in list_files(project, "output") if not f.startswith("output/history/"))


def load_qstate(project):
    try:
        return json.loads((project / "work" / "questions.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_qstate(project, state):
    safe_write(project / "work" / "questions.json", json.dumps(state, indent=2) + "\n")


def archive_questions(project, why):
    """Set earlier questions aside (never deleted) when a new run does not continue them."""
    st = stamp()
    for name in ("questions.md", "questions.json"):
        f = project / "work" / name
        if f.exists():
            safe_move(f, project / "work" / "questions-archive" / f"{st}-{name}")
    log(project, f"hub: earlier questions moved to work/questions-archive/ ({why})")


def parse_questions(text):
    """The planner's QUESTIONS section as a list of questions (numbered items, continuation lines joined)."""
    out = []
    for line in (text or "").splitlines():
        if is_none(line) or line.strip().startswith("==="):
            continue
        m = QUESTION_LINE.match(line)
        if m:
            out.append(m.group(2).strip())
        elif out and line.startswith((" ", "\t")):
            out[-1] = (out[-1] + " " + line.strip()).strip()
        elif line.strip():
            out.append(line.strip().lstrip("-* ").strip())
    return [q for q in out if q]


def open_questions(state):
    return [f"{q['n']}. {q['text']}" for q in state["questions"] if q.get("answer") is None]


def ask_questions(project, state, qlines, rnd, vision, reply):
    """Write the new round of questions to work/questions.md (append) and work/questions.json. Numbers continue
    across rounds, so every answer line in ask.md names one question."""
    if state is None:
        state = {"questions": []}
        head = ("# Questions\n\nThe planner stopped because it needs your answers before it can plan this. Nothing "
                "was built. To answer, add a section at the end of ask.md headed \"## Answers\" with one line per "
                "question number, for example \"1. Use the units column on the Sales sheet.\", and save ask.md. The "
                "hub then picks the run back up where it stopped.\n")
        safe_write(project / "work" / "questions.md", head)
    first = max([q["n"] for q in state["questions"]], default=0) + 1
    new = [{"n": first + i, "round": rnd, "text": t, "asked": now(), "answer": None, "answered": None}
           for i, t in enumerate(qlines)]
    state.update({"status": "open", "round": rnd, "ask": norm_ask(vision), "inputs": input_digests(project),
                  "last_reply": reply})
    state["questions"] = state["questions"] + new
    save_qstate(project, state)
    title = "Round 1" if rnd == 1 else f"Round {rnd}: follow-up question{'s' if len(new) != 1 else ''}"
    with open(project / "work" / "questions.md", "a", encoding="utf-8") as f:
        f.write(f"\n## {title}, asked {now()}\n\nStatus: WAITING FOR ANSWERS.\n\n" +
                "\n".join(f"{q['n']}. {q['text']}" for q in new) + "\n")
    log(project, f"hub: round {rnd}: {len(new)} question(s) written to work/questions.md; waiting for answers")
    return new


def apply_answers(project, state, answers):
    """Copy the answers from ask.md into work/questions.md (marked answered, with the date). Returns (numbers
    answered, answer numbers that match no open question)."""
    open_ns = {q["n"] for q in state["questions"] if q.get("answer") is None}
    got, stray = [], sorted(n for n in answers if n not in open_ns)
    for q in state["questions"]:
        if q["n"] in open_ns and q["n"] in answers and answers[q["n"]]:
            q["answer"], q["answered"] = answers[q["n"]], now()
            got.append(q["n"])
    state["stray"] = {str(n): answers[n] for n in stray}
    save_qstate(project, state)
    lines = [f"\n## Answers read from ask.md, {now()}\n"]
    for q in state["questions"]:
        if q["n"] in open_ns:
            lines.append(f"{q['n']}. " + (f"Answered {q['answered'][:10]}: {q['answer']}" if q["n"] in got else
                                          "Not answered in ask.md."))
    lines += [f"- An answer numbered {n} matches no open question: {answers[n]}" for n in stray]
    with open(project / "work" / "questions.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    log(project, f"hub: answers read from ask.md for question(s) {got or 'none'}" +
                 (f"; numbered {stray} match no open question" if stray else ""))
    return got, stray


def qa_lines(state):
    out = []
    for q in state["questions"]:
        a = q.get("answer")
        out.append(f"{q['n']}. {q['text']} Answer: " + (a if a else "(no answer given)"))
    for n, a in (state.get("stray") or {}).items():
        out.append(f"(An answer numbered {n} was given, but there is no open question {n}: {a})")
    return out


def resume_prompt(base, state):
    """The planner prompt again, with the planner's earlier reply and the answers: it amends, it does not restart."""
    block = ("You have planned this before. You stopped and asked the user questions, and the user has now "
             "answered in ask.md. Continue from where you stopped: amend your plan, do not start over.\n\n"
             "Your earlier reply (the plan you wrote, with the questions), from work/plan.md:\n<earlier>\n" +
             state.get("last_reply", "") + "\n</earlier>\n\nThe questions and the user's answers:\n" +
             "\n".join(qa_lines(state)) + "\n\n"
             "Rules for continuing:\n"
             "- Keep what still holds in your plan and change only what the answers change.\n"
             "- Begin the PLAN with a line \"Questions and answers:\" and then each question and its answer on one "
             "line written as \"- Q1: <question> A: <answer>\", then one blank line before step 1, so a person "
             "reading the plan sees why the run went the way it did.\n"
             "- If an answer does not resolve its question (it is missing, it answers something else, or it names a "
             "column, sheet or value that is not in the profiles), do not guess and do not plan around it. Write a "
             "follow-up question under QUESTIONS, numbered and saying what is still unclear, the options, and the "
             "answer you need; then write no recipes and NONE as the step 1 prompt.\n\n")
    return base.replace("Your job:", block + "Your job:", 1)


def append_plan(project, state, reply):
    """Amend work/plan.md: the earlier plan stays, the answers and the amended plan are added under it."""
    with open(project / "work" / "plan.md", "a", encoding="utf-8") as f:
        f.write(f"\n\n## Amended {now()}, after your answers (round {state['round']})\n\nQuestions and answers:\n" +
                "\n".join(qa_lines(state)) + "\n\nThe planner's amended reply:\n\n" + reply + "\n")
    state["last_reply"] = reply
    save_qstate(project, state)


def check_run(project, kind, out_before):
    """The hub's own check of a run that stopped for questions, resumed after answers, or stopped after two
    unanswered rounds, in plain Python. A run waiting for answers is a correct outcome, not a failure.
    Writes work/run-check.md (appended per run) and returns True when every check holds."""
    conv = (project / "work" / "conversation.md").read_text(encoding="utf-8") if (project / "work" / "conversation.md").exists() else ""
    this_run = conv.rsplit("## Run started", 1)[-1]
    qmd = (project / "work" / "questions.md").read_text(encoding="utf-8") if (project / "work" / "questions.md").exists() else ""
    status_md = (project / "work" / "status.md").read_text(encoding="utf-8") if (project / "work" / "status.md").exists() else ""
    status_js = {}
    try:
        status_js = json.loads((project / "work" / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    plan_md = (project / "work" / "plan.md").read_text(encoding="utf-8") if (project / "work" / "plan.md").exists() else ""
    report = (project / "report.md").read_text(encoding="utf-8") if (project / "report.md").exists() else ""
    new_out = sorted(set(output_files(project)) - set(out_before))
    changed_out = output_files(project) != out_before
    checks = []
    if kind == "waiting":
        checks = [
            ("work/questions.md exists with a numbered question", bool(re.search(r"^\d+\. ", qmd, re.M))),
            ("status.md says WAITING FOR ANSWERS", status_md.startswith("WAITING FOR ANSWERS")),
            ("status.json says WAITING FOR ANSWERS", status_js.get("state") == "WAITING FOR ANSWERS"),
            ("nothing was written to output/ by this run", not changed_out),
            ("conversation.md logs the pause, planner to you", bool(re.search(r"\| planner \([^)]*\) to you \| "
                                                                                r"work/questions\.md \|", this_run))),
        ]
    elif kind == "resumed":
        checks = [
            ("work/questions.md has the answers, marked answered with the date",
             bool(re.search(r"^\d+\. Answered \d{4}-\d{2}-\d{2}:", qmd, re.M))),
            ("conversation.md logs the resume, you to planner", bool(re.search(r"\| you to planner \([^)]*\) \| ask\.md, "
                                                                             r"work/questions\.md \|", this_run))),
            ("work/plan.md was amended, not rewritten (earlier plan kept, amendment added)",
             plan_md.count("=== PLAN ===") >= 2 and "## Amended " in plan_md),
            ("this run promoted output files", bool(new_out) or (changed_out and bool(output_files(project)))),
        ]
    elif kind == "stopped":
        checks = [("report.md names what is still missing", "still missing" in report.lower() and
                   bool(re.search(r"^- \d+\. ", report, re.M))),
                  ("nothing was written to output/ by this run", not changed_out)]
    ok = all(c for _, c in checks)
    lines = [f"\n## Run check {now()}: {kind}\n"] + [f"- [{'PASS' if c else 'FAIL'}] {t}" for t, c in checks]
    lines.append(f"\nResult: {'PASS' if ok else 'FAIL'}" + (". Waiting for answers is a correct outcome, not a failure."
                                                            if kind == "waiting" and ok else "."))
    with open(project / "work" / "run-check.md", "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    log(project, f"hub: run check ({kind}): {'PASS' if ok else 'FAIL'}")
    if not ok:
        add_status_note(project, f"The hub's run check ({kind}) failed: see work/run-check.md.")
    return ok


def run_step(slug, project, vision, k, prompt, protect, csv_mode, ctx, computed):
    """Build, verify (one fix retry) and promote one plan step. Returns a step record for the summary."""
    run_dir = f"output/.staging/step-{k}/run-1"
    strays = build(slug, project, prompt, f"builder-step-{k}", f"builder-summary-step-{k}.md", protect, run_dir,
                   csv_mode, ctx)
    converse(project, "builder", "verifier", f"work/builder-summary-step-{k}.md",
             f"Step {k}: the builder's page, staged in {run_dir}/, and its note on what it built.",
             f"verifier-step-{k}")
    passed, failed, report, notcomp = verify(slug, project, vision, prompt, f"verifier-step-{k}",
                                             f"verification-step-{k}.md", protect, run_dir, csv_mode, ctx)
    retried = False
    if not passed:
        retried = True
        set_status(slug, "building", f"Step {k} of {ctx['n']}: verification failed. The planner is writing a fix "
                                     "prompt.")
        fprompt = csv_fix_prompt(vision, prompt, report, project, k) if csv_mode else fix_prompt(vision, prompt,
                                                                                                 report, k)
        converse(project, "verifier", "planner", f"work/verification-step-{k}.md",
                 f"Step {k}: FAIL. {short(failed)} The planner writes a fix prompt.", f"planner-fix-step-{k}")
        fix = step(project, protect, "planner", fprompt, f"planner-fix-step-{k}")
        safe_write(project / "work" / f"prompt-step-{k}-fix.md", fix + "\n")
        run_dir = f"output/.staging/step-{k}/run-2"
        converse(project, "planner", "builder", f"work/prompt-step-{k}-fix.md",
                 f"Step {k}: the fix prompt, for the one retry.", f"builder-fix-step-{k}")
        strays += build(slug, project, fix, f"builder-fix-step-{k}", f"builder-summary-step-{k}-fix.md", protect,
                        run_dir, csv_mode, ctx)
        converse(project, "builder", "verifier", f"work/builder-summary-step-{k}-fix.md",
                 f"Step {k}, fix retry: the builder's page, staged in {run_dir}/, and its note.",
                 f"verifier-fix-step-{k}")
        passed, failed, report, notcomp = verify(slug, project, vision, fix, f"verifier-fix-step-{k}",
                                                 f"verification-step-{k}-fix.md", protect, run_dir, csv_mode, ctx)
    if csv_mode:
        for name in (f"builder-summary-step-{k}.md", f"builder-summary-step-{k}-fix.md"):
            f = project / "work" / name
            if f.exists():
                for line in f.read_text(encoding="utf-8").splitlines():
                    if "NEED RECIPE:" in line:
                        need = line.split("NEED RECIPE:", 1)[1].strip()
                        computed["needs"].append(f"step {k}: {need}")
                        converse(project, "builder", "planner", f"work/{name}",
                                 f"Step {k}: NEED RECIPE: {need}. No recipe covers it, so the hub recorded it as not "
                                 "computed and the number was left out.")
                        add_status_note(project, f"Step {k}: the builder asked for a number with no recipe, so it "
                                                 f"was left out: {need}")
                        log(project, f"hub: step {k} builder asked for a number with no recipe: {need}")
    rec = {"k": k, "retried": retried, "failed": failed, "strays": strays, "notcomp": notcomp, "promoted": [],
           "aside": None}
    rec["report"] = f"work/verification-step-{k}{'-fix' if retried else ''}.md"
    if passed:
        rec["status"] = "pass"
        rec["promoted"] = promote(project, run_dir)
        if retried:
            set_aside(project, [f"output/.staging/step-{k}/run-1"])   # the failed first attempt: kept, not promoted
        for nc in notcomp:
            add_status_note(project, f"Step {k} verifier: not delivered because the recipe list cannot compute it: {nc}")
    else:
        rec["status"] = "fail"
        aside = set_aside(project, [f"output/.staging/step-{k}/run-1", f"output/.staging/step-{k}/run-2"])
        rec["aside"] = aside.relative_to(project).as_posix()
        converse(project, "verifier", "hub", rec["report"],
                 f"Step {k}: FAIL after one fix retry. {short(failed)} Nothing from step {k} was promoted; the run "
                 "stops here.")
    shutil.rmtree(project / "output" / ".staging" / f"step-{k}", ignore_errors=True)
    return rec


def run_loop(slug, vision, protect=False, scaffolded=False):
    project = project_dir(slug)
    steps, plan, n, computed, strays, csv_mode = [], "", 1, None, [], False
    try:
        safe_write(project / "work" / "vision.md", vision + "\n")
        if not scaffolded:
            scaffold(project, vision)
        clear_old_staging(project)
        out_before = output_files(project)
        old = old_xls_inputs(project)
        reply, resume = None, False
        if old:                                          # an old .xls is refused before anything is planned
            why = (f"{', '.join('input/' + x for x in old)} is an old Excel .xls file. Distill reads only .xlsx "
                   "files, so it was not read. Open it in Excel, save it as an Excel Workbook (.xlsx), and put that "
                   "file in input/ instead.")
            computed = {"profiles": [], "ran": [], "cannot": [why], "needs": []}
            log(project, f"hub: refused {', '.join(old)}: only .xlsx is supported")
            converse(project, "hub", "person", [f"input/{x}" for x in old], why)
            steps.append({"k": 1, "status": "refused", "why": why, "hub": True})
        else:
            sources = prepare_data(project)             # the hub profiles CSVs and workbooks before planning
            csv_mode = bool(sources)
            if csv_mode:
                computed = {"profiles": list(dict.fromkeys(x["profile"] for x in sources)), "ran": [], "cannot": [],
                            "needs": [], "unusable": [f"{x['id']} was not used: {x['reason']}" for x in sources
                                                      if not x["usable"]]}
                for u in computed["unusable"]:
                    add_status_note(project, u)
            qstate, resume = load_qstate(project), False
            if qstate and qstate.get("status") == "open":
                if qstate.get("ask") == norm_ask(vision) and qstate.get("inputs") == input_digests(project):
                    resume = True
                else:
                    archive_questions(project, "the ask itself or an input file changed, so the planner starts over")
            elif qstate:
                archive_questions(project, "a new run started")
            if resume:
                answers = split_ask((project / "ask.md").read_text(encoding="utf-8"))[1] \
                    if (project / "ask.md").is_file() else {}
                got, stray = apply_answers(project, qstate, answers)
                converse(project, "person", "planner", ["ask.md", "work/questions.md"],
                         (f"Answers to question{'s' if len(got) != 1 else ''} {', '.join(str(x) for x in got)}"
                          if got else "No answer to the open questions") + " in ask.md, under ## Answers" +
                         (f" (also answers numbered {', '.join(str(x) for x in stray)}, which match no open question)"
                          if stray else "") + ". The planner continues from where it stopped and amends work/plan.md.",
                         f"planner-answers-{qstate['round']}")
                set_status(slug, "planning", "The planner is continuing from where it stopped, with your answers.")
                base = (csv_planner_prompt(vision, project, sources) if csv_mode else planner_prompt(vision, project))
                reply = step(project, protect, "planner", resume_prompt(base, qstate), f"planner-answers-{qstate['round']}")
                append_plan(project, qstate, reply)
            else:
                set_status(slug, "planning", "The planner is breaking the vision into steps.")
                prompt = (csv_planner_prompt(vision, project, sources) if csv_mode else planner_prompt(vision, project))
                converse(project, "hub", "planner", ["work/vision.md"] + (computed["profiles"] if csv_mode else []),
                         "The ask" + (" and the profiles of the data files (never the files themselves)" if csv_mode
                                      else "") + ". The planner writes the plan and the step 1 prompt.", "planner")
                reply = step(project, protect, "planner", prompt, "planner")
                safe_write(project / "work" / "plan.md", reply + "\n")
            plan = section(reply, "PLAN", ["SAME PRODUCT", "DATE ORDER", "TOTAL ROWS", "RECIPES", "CHANGES", "CANNOT COMPUTE", "QUESTIONS",
                                           step_heading(1)])
            n = plan_step_count(plan)
            qlines = parse_questions(section(reply, "QUESTIONS", ["PLAN", "SAME PRODUCT", "DATE ORDER", "TOTAL ROWS", "RECIPES", "CHANGES",
                                                                  "CANNOT COMPUTE", step_heading(1)]))
            if qlines:
                rnd = qstate["round"] + 1 if resume else 1
                if rnd > MAX_QUESTION_ROUNDS:
                    first = max([q["n"] for q in qstate["questions"]], default=0) + 1
                    still = open_questions(qstate) + [f"{first + i}. {q}" for i, q in enumerate(qlines)]
                    qstate["status"] = "stopped"
                    save_qstate(project, qstate)
                    with open(project / "work" / "questions.md", "a", encoding="utf-8") as f:
                        f.write(f"\n## Stopped {now()}\n\nAfter two rounds of follow-up questions, these are still not "
                                "answered, so the run stopped:\n\n" + "\n".join(f"- {q}" for q in still) + "\n")
                    converse(project, "planner", "person", "work/questions.md",
                             "The answers still do not settle the questions after two rounds of follow-up questions. "
                             "The run stops; report.md says what is still missing.")
                    steps.append({"k": 1, "status": "question", "why": "Questions are still unanswered after two "
                                                                         "rounds of follow-up questions."})
                    write_summary(project, vision, plan, n, steps, computed)
                    report = write_report(project, vision, steps, computed, n, unanswered=still)
                    set_status(slug, "failed", "Stopped: the questions are still not answered after two rounds of "
                                               f"follow-up questions. report.md says what is missing: {report}")
                    check_run(project, "stopped", out_before)
                    return
                numbered = ask_questions(project, qstate if resume else None, qlines, rnd, vision, reply)
                converse(project, "planner", "person", "work/questions.md",
                         f"{'Follow-up q' if rnd > 1 else 'Q'}uestion{'s' if len(numbered) != 1 else ''} "
                         f"{', '.join(str(q['n']) for q in numbered)} for you (round {rnd}). The run is paused, "
                         "WAITING FOR ANSWERS under ## Answers in ask.md. Nothing was built.")
                steps.append({"k": 1, "status": "question", "why": "The planner needs your answers first: see "
                                                                     "work/questions.md."})
                write_summary(project, vision, plan, n, steps, computed)
                report = write_report(project, vision, steps, computed, n,
                                      questions=[f"{q['n']}. {q['text']}" for q in numbered])
                set_status(slug, "waiting", "The planner's questions are in work/questions.md; "
                                            f"answer them under ## Answers in ask.md. The report is ready: {report}")
                check_run(project, "waiting", out_before)
                return
            if resume:
                qstate["status"] = "answered"
                save_qstate(project, qstate)
            log(project, f"hub: the plan has {n} step{'s' if n != 1 else ''}; every step runs in order")
            used, merge_stop, cleaning, date_order, totals = {"data_cleaning"}, False, None, None, []
            if csv_mode and any(x["sheet"] for x in sources):
                merges, records, problems = parse_merges(reply)
                date_order, dproblems = parse_date_order(reply)
                totals, tproblems = parse_total_rows(reply)
                problems += dproblems + tproblems
                if problems:
                    why = ("The planner's name merges or date order could not be used: " + "; ".join(problems) + ". Distill merges "
                           "two names only with a stated reason, so nothing was merged, nothing was built and no number "
                           "was made up.")
                    computed["cannot"].append(why)
                    add_status_note(project, why)
                    log(project, f"hub: {why}")
                    steps.append({"k": 1, "status": "refused", "why": why})
                    merge_stop = True
                else:
                    for x in sources:
                        if x["sheet"] and x["usable"]:
                            x["rows"] = excel_connector.sheet_rows(project / "input" / x["file"], x["sheet"], merges,
                                                                  date_order, totals)
                    if date_order:
                        log(project, f"hub: slash dates are read {date_order}, as the plan's DATE ORDER says")
                    for r in records:
                        log(project, f"hub: merge {r['from']} = {r['to']} because {r['because']}")
                    cleaning = records
            for k in (range(1, n + 1) if not merge_stop else []):
                if k == 1:
                    sreply = reply
                else:
                    prev = steps[-1]
                    converse(project, "verifier", "planner", prev["report"],
                             f"Step {k - 1}: PASS. The hub promoted {', '.join(prev['promoted']) or '(no files)'}. The "
                             f"planner writes the step {k} prompt.", f"planner-step-{k}")
                    set_status(slug, "planning", f"Step {k} of {n}: the planner is writing the step prompt.")
                    p = (csv_next_step_prompt(vision, plan, k, n, project, computed["cannot"], used, sources) if csv_mode
                         else next_step_prompt(vision, plan, k, n, project))
                    sreply = step(project, protect, "planner", p, f"planner-step-{k}")
                    safe_write(project / "work" / f"plan-step-{k}.md", sreply + "\n")
                sprompt = section(sreply, step_heading(k), ["PLAN", "SAME PRODUCT", "DATE ORDER", "TOTAL ROWS", "RECIPES", "CHANGES",
                                                            "CANNOT COMPUTE", "QUESTIONS"])
                if csv_mode:
                    ran, cannot, refused = run_recipes(project, sreply, sources, k, k == 1, used)
                    computed["ran"] += [(k, a, b, c) for a, b, c in ran]
                    if k == 1 and cleaning is not None:
                        crel, _ = write_cleaning(project, sources, merges, records, date_order, totals)
                        computed["cleaning"] = crel
                        log(project, f"hub: wrote what it cleaned -> {crel}")
                    src = "work/plan.md" if k == 1 else f"work/plan-step-{k}.md"
                    converse(project, "planner", "hub", src,
                             f"Step {k}: {len(ran) + len(refused)} recipe{'s' if len(ran) + len(refused) != 1 else ''} "
                             f"to run. The hub ran {len(ran)} in plain Python" +
                             (f" and refused {len(refused)}" if refused else "") +
                             (f"; {len(cannot)} thing{'s' if len(cannot) != 1 else ''} marked cannot compute" if cannot
                              else "") + ".")
                    for c in cannot:
                        if c not in computed["cannot"]:
                            computed["cannot"].append(c)
                            add_status_note(project, c)
                            log(project, f"hub: {c}")
                    why = None
                    if is_none(sprompt) or sprompt.strip().upper().startswith("NONE"):
                        why = "The planner found that this step cannot be computed with the recipe list."
                    elif refused:
                        why = "A recipe this step needs is outside the recipe list or does not fit the file."
                    elif k == 1 and not ran:
                        why = "The plan has no recipe the hub could run."
                    if why:
                        steps.append({"k": k, "status": "refused", "why": why})
                        break
                if not sprompt:
                    steps.append({"k": k, "status": "error", "why": f"The planner did not return a step {k} prompt. "
                                                                      f"See work/{'plan.md' if k == 1 else f'plan-step-{k}.md'}."})
                    break
                safe_write(project / "work" / f"prompt-step-{k}.md", sprompt + "\n")
                files = [f"work/prompt-step-{k}.md"] + [c for kk, _, _, c in (computed or {}).get("ran", []) if kk == k]
                if k == 1 and (computed or {}).get("cleaning"):
                    files.append(computed["cleaning"])
                converse(project, "planner", "builder", files,
                         f"Step {k} of {n}: the step prompt" + (" and the results the hub computed for it" if csv_mode
                                                                else "") + ".", f"builder-step-{k}")
                ctx = {"k": k, "n": n, "plan": plan, "cannot": computed["cannot"] if csv_mode else []}
                rec = run_step(slug, project, vision, k, sprompt, protect, csv_mode, ctx, computed)
                strays += rec["strays"]
                steps.append(rec)
                if rec["status"] != "pass":
                    break
        last = steps[-1] if steps else None
        if last and last["status"] == "pass":
            converse(project, "verifier", "hub", last["report"],
                     f"Step {last['k']}: PASS. The hub promoted {', '.join(last['promoted']) or '(no files)'}." +
                     (" That was the last step." if len(steps) == n else ""))
        elif last and last["status"] == "refused" and not last.get("hub"):
            converse(project, "planner", "hub", "work/plan.md" if last["k"] == 1 else f"work/plan-step-{last['k']}.md",
                     f"Step {last['k']}: cannot be computed with the recipe list. Nothing is built for it; the run "
                     "stops here.")
        write_summary(project, vision, plan, n, steps, computed, sorted(set(strays)))
        report = write_report(project, vision, steps, computed, n)
        converse(project, "hub", "person", ["work/summary.md", "report.md"],
                 "The run is over. report.md says in plain words what was asked, built and found; the summary has "
                 "the detail.")
        ready = f" The report is ready: {report}"
        last = steps[-1] if steps else None
        report_ok = True
        if csv_mode and last and last["status"] == "pass" and len(steps) == n:
            report_ok = gate_report(project)
            if not report_ok:
                ready = (" The report was held back because some of its numbers trace to no result file: see "
                         "work/hub-gate.md.")
        if not report_ok:
            set_status(slug, "failed", "Every step passed, but the hub's number trace of report.md failed, so the "
                                       "run is not marked PASS." + ready)
        elif last and last["status"] == "pass" and len(steps) == n:
            notcomp = [x for s in steps for x in s.get("notcomp", [])]
            set_status(slug, "done", f"Verified: PASS, all {n} step{'s' if n != 1 else ''}." +
                       (" Not delivered because the recipe list cannot compute them: " + "; ".join(notcomp) + "."
                        if notcomp else "") + ready)
        elif last and last["status"] == "refused" and last["k"] == 1:
            set_status(slug, "failed", f"Stopped before building. {last['why']} Nothing was built and no number was "
                                       "made up. See the notes below and work/summary.md." + ready)
        else:
            k = last["k"] if last else 1
            kept = ((" Step 1 passed and its output was kept." if k == 2 else
                     f" Steps 1 to {k - 1} passed and their output was kept.") if k > 1 else " Nothing was promoted.")
            status = (last or {}).get("status")
            if status == "refused":
                what = f"stopped before building: {last['why']}"
            elif status == "error":
                what = f"did not finish: {last['why']}"
            elif status == "fail":
                what = ("failed verification after one fix retry. Failed items: " +
                        (last.get("failed") or f"see work/verification-step-{k}-fix.md"))
            else:
                what = "did not run"
            what = what.rstrip()
            what += "" if what.endswith((".", "!", "?")) else "."
            set_status(slug, "failed", f"Step {k} of {n} {what}{kept} See work/summary.md." + ready)
        if resume:
            check_run(project, "resumed", out_before)
    except LoopError as e:
        write_summary(project, vision, plan, n, steps + [{"k": len(steps) + 1, "status": "error", "why": str(e)}],
                      computed, sorted(set(strays)))
        report = write_report(project, vision, steps + [{"k": len(steps) + 1, "status": "error", "why": str(e)}],
                              computed, n)
        converse(project, "hub", "person", ["work/summary.md", "report.md"],
                 f"The run stopped with an error: {short(str(e))}")
        set_status(slug, "failed", f"{e} The report is ready: {report}")
    except Exception as e:  # never leave a project stuck on a running step
        safe_write(project / "work" / "error-server.md", f"# Server error\n\n{type(e).__name__}: {e}\n")
        try:
            report = " The report is ready: " + write_report(
                project, vision, steps + [{"k": len(steps) + 1, "status": "error",
                                           "why": f"Server error: {type(e).__name__}."}], computed, n)
        except Exception:
            report = ""
        set_status(slug, "failed", f"Server error: {type(e).__name__}. See work/error-server.md.{report}")
    finally:
        if str(project) in USAGE:
            usage_total(project)
        with LOCK:
            RUNNING.discard(slug)
