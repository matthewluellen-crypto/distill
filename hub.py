#!/usr/bin/env python3
"""Distill hub - Iteration 3, steps 1 to 3 of file-talker-design.md.

Step 4: it also writes work/status.json in every project after every step change, and a heartbeat file,
projects/.hub.json, on every check, so the status page (served by server.py) can tell running from stopped.
A run that was cut off by a stop or a crash is marked "stopped before finishing".

Step 5: when a project has a CSV in input/, the run starts by profiling it (connectors/csv_connector.py), the
planner asks for numbers as recipes, and the hub runs them in plain Python. The CSV code lives in loop.py
(prepare_csv, run_recipes) so the hub and the old server path share it.

Iteration 4, step 1c: the loop resolves an optional models.md (who plays each role) into work/models.md and the
hub appends work/conversation.md at every handoff (see loop.py).

Iteration 5: an .xlsx in input/ is read by the Excel connector (inside the loop), an .xls is refused, and a run
paused on questions says WAITING FOR ANSWERS in status.json; saving answers under "## Answers" in ask.md changes
ask.md, so the next check resumes the run (see loop.py). The "## Answers" section is not part of the ask.

Iteration 4, step 1d: start_run scaffolds the run (work/conversation.md, work/models.md, work/usage.md) before the
planner thread starts, and does not start it if that fails. status.json carries the path of report.md, which the
loop writes at the project top when a run ends, and a "waiting" state when the planner asked a question.

Watches ~/Desktop/distill/projects/. When a project folder has a settled file in input/ and an ask.md at its top,
the hub records and protects the inputs, then runs the same loop as Iteration 2 (loop.py) with the result staged
and promoted into output/ only after a PASS.

    python3 ~/Desktop/distill/hub.py        (stop with Ctrl+C)

Rules: standard library only; writes only inside projects/; runs no command except `claude -p` through the loop;
no API keys.
"""
import json
import os
import shutil
import signal
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True          # importing loop.py must not write __pycache__/ next to the code
import loop
from loop import (LOCK, PROJECTS, RUNNING, SLUG_RE, add_status_note, clear_status_notes, inside, list_files,
                  log, make_read_only, now, project_dir, read_manifest, safe_write, sha256, run_loop,
                  write_manifest, write_status_md)

POLL = 5                                   # seconds between checks
WAITING = "File received. Waiting for ask.md to know what you want."


class Seen:
    """What the hub saw in one project on the previous check."""

    def __init__(self):
        self.sigs = {}          # relative path -> (size, mtime_ns), from the last check
        self.queued = False     # one re-run waiting for the current run to finish
        self.noted = set()      # files already noted as changed during the current run
        self.warned = False


SEEN = {}
HUB_FILE = PROJECTS / ".hub.json"
STARTED = now()
JSON_LOCK = threading.Lock()
STOPPED_WORDS = "stopped before finishing"


# ---------------------------------------------------------------- status.json (step 4)
def write_json(path, data):
    """Write JSON atomically (temp file, then rename), only inside projects/."""
    path = Path(path)
    if not inside(PROJECTS, path.parent):
        raise RuntimeError("refused to write outside projects/")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def update_status_json(project, fresh=False, **fields):
    """work/status.json: state, step, project, request, started, ended, verdict, reason, last_checkin."""
    path = project / "work" / "status.json"
    with JSON_LOCK:
        data = {} if fresh else read_json(path)
        data["project"] = project.name
        data.update(fields)
        data["last_checkin"] = now()
        write_json(path, data)


_loop_set_status = loop.set_status


def set_status_with_json(slug, step, message):
    """Same as loop.set_status, plus work/status.json. The loop calls this through loop.set_status."""
    _loop_set_status(slug, step, message)
    p = project_dir(slug)
    if not p:
        return
    one_line = " ".join((message or "").split())
    report = str(p / "report.md") if (p / "report.md").is_file() else None
    if step in ("done", "failed"):
        update_status_json(p, state=step, step=step, verdict="PASS" if step == "done" else "FAIL",
                           reason=one_line, ended=now(), report=report)
    elif step == "waiting":                       # Iteration 5, step 3: paused on the planner's questions
        update_status_json(p, state="WAITING FOR ANSWERS", step="waiting", verdict=None, reason=one_line, ended=now(),
                           report=report, questions=str(p / "work" / "questions.md"))
    else:
        update_status_json(p, state="running", step=step, reason=one_line)


loop.set_status = set_status_with_json          # run_loop looks set_status up at call time


def write_heartbeat(stopped=False):
    with LOCK:
        busy = sorted(RUNNING)
    write_json(HUB_FILE, {"pid": os.getpid(), "started": STARTED, "last_checkin": now(), "stopped": stopped,
                          "running": busy})


def mark_stopped_runs(only=None):
    """Mark runs that were cut off. On start: any status.json still saying running. On stop: our own runs."""
    for project in sorted(p for p in PROJECTS.iterdir() if p.is_dir() and SLUG_RE.match(p.name)):
        if only is not None and project.name not in only:
            continue
        data = read_json(project / "work" / "status.json")
        if data.get("state") != "running":
            continue
        step = data.get("step", "a")
        reason = (f"Stopped before finishing: the hub stopped during the {step} step "
                  f"(last check-in {data.get('last_checkin', 'unknown')}). Nothing was promoted. "
                  "Save ask.md again to run it again.")
        update_status_json(project, state=STOPPED_WORDS, verdict=None, reason=reason, ended=now())
        write_status_md(project, "Stopped before finishing")
        log(project, f"hub: run marked stopped before finishing (it was in the {step} step)")
        print(f"{now()}  {project.name}: marked stopped before finishing", flush=True)


def sig(path):
    st = path.stat()
    return (st.st_size, st.st_mtime_ns)


def input_names(project):
    return [rel[len("input/"):] for rel in list_files(project, "input")]


def is_settled(state, key, current):
    return state.sigs.get(key) == current


def record_inputs(project, names):
    """Fingerprint every input file, back up new or changed ones, and make the originals read-only."""
    manifest = read_manifest(project)
    files = manifest.setdefault("files", {})
    for name in names:
        f = project / "input" / name
        size, mtime_ns = sig(f)
        rec = files.get(name)
        if rec and rec.get("size") == size and rec.get("mtime_ns") == mtime_ns:
            digest = rec["sha256"]
        else:
            digest = sha256(f)
        if not rec or rec["sha256"] != digest:
            backup = project / "work" / "originals" / name
            if not inside(project / "work" / "originals", backup):
                raise RuntimeError("refused to back up outside work/originals/")
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, backup)
            files[name] = {"size": size, "sha256": digest, "received": now(), "mtime_ns": mtime_ns}
            log(project, f"recorded input/{name} ({size:,} bytes, sha256 {digest[:12]}...) and backed it up to work/originals/")
        else:
            rec["mtime_ns"] = mtime_ns
        make_read_only(f)
    for gone in [n for n in files if n not in names]:
        del files[gone]
    write_manifest(project, manifest)
    return manifest


def start_run(project, names, ask_digest, reason):
    slug = project.name
    manifest = record_inputs(project, names)
    manifest["last_run"] = {"ask_sha256": ask_digest, "inputs": {n: manifest["files"][n]["sha256"] for n in names},
                            "started": now()}
    write_manifest(project, manifest)
    vision = loop.split_ask((project / "ask.md").read_text(encoding="utf-8"))[0]   # answers are not the ask
    safe_write(project / "work" / "vision.md", vision + "\n")
    clear_status_notes(project)
    # Step 1d: the conversation room exists before the planner starts. If it cannot be written, no run starts.
    try:
        loop.scaffold(project, vision)
    except Exception as e:
        msg = (f"The run did not start: the hub could not prepare work/conversation.md, work/models.md and "
               f"work/usage.md ({type(e).__name__}: {e}). The planner was not started. Save ask.md again to retry.")
        safe_write(project / "work" / "status.md", f"Failed. {now()}. {msg}\n")
        update_status_json(project, fresh=True, state="failed", step="failed", request=vision, started=now(),
                           ended=now(), verdict="FAIL", reason=msg, report=None)
        log(project, f"hub: scaffold failed, run not started: {type(e).__name__}: {e}")
        print(f"{now()}  {slug}: scaffold failed, run not started", flush=True)
        return
    log(project, "hub: scaffold ready (work/conversation.md, work/models.md, work/usage.md); starting the planner")
    write_status_md(project, "planning")
    update_status_json(project, fresh=True, state="running", step="planning", request=vision, started=now(),
                       ended=None, verdict=None, reason="Starting.", report=None)
    with LOCK:
        RUNNING.add(slug)
    state = SEEN[slug]
    state.noted = set()
    threading.Thread(target=run_loop, args=(slug, vision, True, True), daemon=True).start()
    print(f"{now()}  started a loop for {slug} ({reason})", flush=True)


def check_project(project):
    slug = project.name
    state = SEEN.setdefault(slug, Seen())
    if not SLUG_RE.match(slug):
        if not state.warned:
            print(f"{now()}  skipping '{slug}': folder names must be lowercase letters, numbers and hyphens", flush=True)
            state.warned = True
        return
    ask = project / "ask.md"
    names = input_names(project)
    current = {f"input/{n}": sig(project / "input" / n) for n in names}
    if ask.is_file():
        current["ask.md"] = sig(ask)
    settled = all(is_settled(state, k, v) for k, v in current.items())
    previous, state.sigs = state.sigs, current

    with LOCK:
        running = slug in RUNNING

    if running:
        update_status_json(project)                        # check-in time for the running project
        # Note any input change during the run, once per file, and queue exactly one re-run.
        files = read_manifest(project).get("files", {})
        for n in names:
            key = f"input/{n}"
            rec = files.get(n)
            changed = rec is None or (current[key][0], current[key][1]) != (rec.get("size"), rec.get("mtime_ns"))
            if changed and previous.get(key) == current[key] and n not in state.noted:
                if rec is not None and sha256(project / "input" / n) == rec["sha256"]:
                    continue                                   # same content (for example a restore)
                state.noted.add(n)
                state.queued = True
                add_status_note(project, f"{n} changed at {time.strftime('%H:%M')}, after this run started. "
                                         "One new run is queued for when this one finishes.")
                log(project, f"hub: input/{n} changed during the run; queued one new run")
        return

    if not ask.is_file():
        if names and not (project / "work" / "loop-log.md").exists():
            status = project / "work" / "status.md"
            if not status.exists() or status.read_text(encoding="utf-8").strip() != WAITING:
                safe_write(status, WAITING + "\n")
                update_status_json(project, fresh=True, state="waiting", step="waiting", request=None,
                                   started=None, ended=None, verdict=None, reason=WAITING)
        return
    if not names or not settled:
        return

    ask_digest = sha256(ask)
    if state.queued:
        state.queued = False
        start_run(project, names, ask_digest, "queued re-run after an input changed")
        return
    last = read_manifest(project).get("last_run") or {}
    files = read_manifest(project).get("files", {})
    digests = {}
    for n in names:
        rec = files.get(n)
        k = f"input/{n}"
        if rec and (rec.get("size"), rec.get("mtime_ns")) == current[k]:
            digests[n] = rec["sha256"]
        else:
            digests[n] = sha256(project / "input" / n)
    if last.get("ask_sha256") != ask_digest or last.get("inputs") != digests:
        start_run(project, names, ask_digest, "new request or new input")


def stop_on_sigterm(signum, frame):
    raise KeyboardInterrupt          # the Stop button sends SIGTERM; stop the same way as Ctrl+C


def main():
    PROJECTS.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, stop_on_sigterm)
    print("Distill hub watching ~/Desktop/distill/projects/", flush=True)
    try:
        mark_stopped_runs()                                # runs cut off by an earlier stop or crash
        while True:
            write_heartbeat()
            for project in sorted(p for p in PROJECTS.iterdir() if p.is_dir() and not p.name.startswith(".")):
                try:
                    check_project(project)
                except Exception as e:      # one bad folder must not stop the hub
                    print(f"{now()}  error checking {project.name}: {type(e).__name__}: {e}", flush=True)
            time.sleep(POLL)
    except KeyboardInterrupt:
        with LOCK:
            busy = sorted(RUNNING)
        mark_stopped_runs(only=set(busy))
        write_heartbeat(stopped=True)
        print("\nDistill hub stopped." + (f" Loops cut off mid-run: {', '.join(busy)}." if busy else ""), flush=True)


if __name__ == "__main__":
    main()
