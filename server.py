#!/usr/bin/env python3
"""Distill - local server. The loop itself lives in loop.py (Iteration 3).

Iteration 8, step 2: serves the interface, mockup/index.html, at / (the read-only status page moved to /status).
The page talks only to this server on 127.0.0.1. A run is never started here: the server writes the project's
ask.md (and models.md from the two pickers) and the hub (hub.py) runs it, the same way as a file dropped in
projects/. Answers typed on the page go under "## Answers" in ask.md, which resumes the run. GET
/api/projects/<slug>/view gives the page everything it shows: plan, prompts, checks, the conversation in plain
words, questions, the hub's gate and report.md. If no hub is running, `python3 server.py` starts one and stops it
on exit, so this one command runs everything.

Iteration 3, step 4: serves status.html, a read-only view of what the hub is doing (projects/.hub.json and each
project's work/status.json), plus a Stop button for the hub. mockup/index.html is no longer served; the file is
kept as the record of the mock-up stage.

Also serves a small JSON API on 127.0.0.1. Runs one loop per project:
planner -> builder -> verifier (one fix retry), all through `claude -p` with the prompt read from a file.

    python3 ~/Desktop/distill/server.py

Rules this file keeps:
- Binds 127.0.0.1 only. Standard library only.
- The only command it runs is `claude -p`, with prompt text piped in from a file. Browser text is never run as a command.
- It only writes inside ~/Desktop/distill/projects/.
- No API keys: the CLI uses the existing Claude login, and API-key variables are removed from its environment.
"""
import datetime
import json
import mimetypes
import os
import re
import signal
import sys
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

sys.dont_write_bytecode = True          # importing loop.py must not write __pycache__/ next to the code
import subprocess
from loop import (CLAUDE, PROJECTS, SLUG_RE, inside, list_files, now, project_dir, safe_write, split_ask)

HERE = Path(__file__).resolve().parent
STATUS_PAGE = HERE / "status.html"
APP_PAGE = HERE / "mockup" / "index.html"
# The two pickers on the page, as the names models.md uses. Only claude has a runner on this Mac; the loop falls back
# to claude with a plain note for every other name (see loop.resolve_models).
PICKER_MODELS = {"Claude Code": "claude", "Claude": "claude", "Muse": "muse", "Gemini": "gemini", "OpenAI": "openai",
                 "Grok": "grok", "Llama": "llama", "Mistral": "mistral", "DeepSeek": "deepseek",
                 "Perplexity": "perplexity"}
HUB_FILE = PROJECTS / ".hub.json"
HUB_STALE = 15                     # seconds without a check-in before the hub counts as stopped
PAGE_CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; "
            "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
HOST = "127.0.0.1"
BASE_PORT = 8765
MAX_JSON = 64 * 1024
MAX_UPLOAD = 20 * 1024 * 1024

DEMO_VISION = "Build me a dashboard of my best-selling products from my sales file."
DEMO_SLUG = "demo-shop-dashboard-2026-12-06"
SAMPLE_CSV = """product,units,price,date
Latte,38,4.75,2026-12-01
Espresso,25,3.25,2026-12-01
Croissant,30,3.50,2026-12-01
Cold Brew,22,4.50,2026-12-01
Blueberry Muffin,18,3.25,2026-12-02
Latte,41,4.75,2026-12-02
Cappuccino,27,4.50,2026-12-02
Espresso,19,3.25,2026-12-02
Croissant,24,3.50,2026-12-03
Chai Latte,15,4.95,2026-12-03
"""

STOPWORDS = set("""a an and the of from for to in on at with by my me i we our your you it this that these those
please want wanted would like build make create help can could just some""".split())
PORT = BASE_PORT


# ---------------------------------------------------------------- project helpers (server only)
def make_slug(vision):
    words = [w for w in re.findall(r"[a-z0-9]+", vision.lower()) if w not in STOPWORDS][:4] or ["project"]
    return "-".join(words) + "-" + datetime.date.today().isoformat()


def new_project(base):
    slug, n = base, 2
    while (PROJECTS / slug).exists():
        slug, n = f"{base}-{n}", n + 1
    p = PROJECTS / slug
    for sub in ("input", "work", "output"):
        (p / sub).mkdir(parents=True)
    return slug, p


def ensure_demo():
    p = PROJECTS / DEMO_SLUG
    if not p.exists():
        for sub in ("input", "work", "output"):
            (p / sub).mkdir(parents=True, exist_ok=True)
        safe_write(p / "input" / "sales-sample.csv", SAMPLE_CSV)


def create_project(vision):
    PROJECTS.mkdir(parents=True, exist_ok=True)
    if vision.strip() == DEMO_VISION:
        ensure_demo()
        demo = PROJECTS / DEMO_SLUG
        if not list_files(demo, "work") and not list_files(demo, "output"):
            return DEMO_SLUG                      # fresh demo folder: use it as is
        slug, p = new_project(DEMO_SLUG)          # demo already ran: copy the sample into a new folder
        safe_write(p / "input" / "sales-sample.csv", (demo / "input" / "sales-sample.csv").read_text(encoding="utf-8"))
        return slug
    slug, _ = new_project(make_slug(vision))
    return slug


def clean_name(name):
    name = os.path.basename((name or "").replace("\\", "/")).strip()
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .")
    return name[:120] or "upload"


# ---------------------------------------------------------------- status (step 4, read-only)
def read_json_file(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def seconds_since(stamp):
    try:
        then = datetime.datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None
    return (datetime.datetime.now() - then).total_seconds()


def pid_alive(pid):
    try:
        os.kill(pid, 0)            # signal 0 only checks that the process exists
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def hub_state():
    data = read_json_file(HUB_FILE)
    pid, last = data.get("pid"), data.get("last_checkin")
    age = seconds_since(last)
    alive = (bool(data) and not data.get("stopped") and isinstance(pid, int) and pid > 1 and pid_alive(pid)
             and age is not None and age < HUB_STALE)
    return {"alive": alive, "last_checkin": last, "started": data.get("started"), "running": data.get("running", []),
            "seen": bool(data), "pid": pid if alive else None}


def all_status():
    projects = []
    if PROJECTS.is_dir():
        for p in sorted(PROJECTS.iterdir()):
            if not (p.is_dir() and SLUG_RE.match(p.name)):
                continue
            st = read_json_file(p / "work" / "status.json")
            projects.append({
                "slug": p.name,
                "status": st or None,
                "summary": (p / "work" / "summary.md").is_file(),
                "outputs": list_files(p, "output"),
            })
    runs = [x for x in projects if x["status"] and x["status"].get("started")]
    last = max(runs, key=lambda x: x["status"]["started"], default=None)
    return {"hub": hub_state(), "server_time": now(), "last_run": last["slug"] if last else None, "projects": projects}


# ---------------------------------------------------------------- Iteration 8: what the page shows
def read_text(path, limit=200_000):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def last_section(text, name):
    """The body of the last === NAME === section in a planner reply or plan.md."""
    parts = re.split(rf"^===\s*{re.escape(name)}\s*===\s*$", text or "", flags=re.M)
    return re.split(r"^===", parts[-1], maxsplit=1, flags=re.M)[0].strip() if len(parts) > 1 else ""


def plan_steps(project):
    """The plan's numbered steps: [{k, title, details}] from the last PLAN section of work/plan.md."""
    body = last_section(read_text(project / "work" / "plan.md"), "PLAN")
    body = re.sub(r"^\s*Questions and answers:.*?(?:\n\s*\n|\Z)", "", body, flags=re.S)
    steps, cur = [], None
    for line in body.splitlines():
        m = re.match(r"^(\d+)[.)]\s*(.*)$", line)
        if m:
            cur = {"k": int(m.group(1)), "title": m.group(2).strip(), "details": []}
            steps.append(cur)
        elif cur and line.strip():
            cur["details"].append(line.strip().lstrip("-* ").strip())
    return steps


def verification(project, k):
    """The latest verifier report for step k: {verdict, checks: [[mark, text]], file}, or None."""
    for name in (f"verification-step-{k}-fix.md", f"verification-step-{k}.md"):
        txt = read_text(project / "work" / name)
        if txt:
            verdict = (last_section(txt, "VERDICT").splitlines() or [""])[0]
            gate = "=== HUB GATE" in txt
            if gate:
                verdict = "FAIL (the hub's own gate)"
            checks = re.findall(r"^\s*-\s*\[(PASS|FAIL|NOT COMPUTED)\]\s*(.+)$", txt, re.M | re.I)
            return {"verdict": verdict, "checks": [[a.upper(), b.strip()] for a, b in checks], "file": f"work/{name}"}
    return None


def conversation(project):
    """work/conversation.md as plain entries: [{time, who, to, what}] for the latest run."""
    txt = read_text(project / "work" / "conversation.md")
    run = txt.rsplit("## Run started", 1)[-1] if "## Run started" in txt else txt
    out = []
    for line in run.splitlines():
        m = re.match(r"^- (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) \| (.+?) to (.+?) \| (.*?) \| (.*)$", line)
        if m:
            what = re.sub(r"\s*\(call: [^)]*\)\s*$", "", m.group(5)).strip()
            out.append({"time": m.group(1)[11:], "who": m.group(2), "to": m.group(3), "files": m.group(4),
                        "what": what})
    return out


def gate_summary(project):
    txt = read_text(project / "work" / "hub-gate.md")
    blocks = txt.split("\n# Hub gate ")
    if len(blocks) < 2:
        return []
    out = []
    for b in blocks[1:]:
        head = b.splitlines()[0]
        rec = re.search(r"## Independent recompute: (PASS|FAIL)\s+(.+?)\. Detail", b, re.S)
        tr = re.search(r"Numbers found: (\d+)\..*?Not traced: (\d+)\.", b, re.S)
        out.append({"when": head, "recompute": rec.group(1) if rec else None,
                    "recompute_line": " ".join(rec.group(2).split()) if rec else "",
                    "trace_found": int(tr.group(1)) if tr else None, "trace_missing": int(tr.group(2)) if tr else None})
    return out


def project_view(p):
    """Everything the page shows for one project, read from the project's files (the hub writes them)."""
    st = read_json_file(p / "work" / "status.json")
    q = read_json_file(p / "work" / "questions.json")
    steps = plan_steps(p)
    for s in steps:
        s["prompt"] = read_text(p / "work" / f"prompt-step-{s['k']}.md").strip()
        fix = read_text(p / "work" / f"prompt-step-{s['k']}-fix.md").strip()
        s["fix_prompt"] = fix
        s["check"] = verification(p, s["k"])
    models = re.findall(r"^\| (planner|builder|verifier) \| ([^|]+) \| ([^|]+) \|", read_text(p / "work" / "models.md"), re.M)
    notes = [l[2:].strip() for l in read_text(p / "work" / "status.md").splitlines() if l.startswith("- ")]
    return {
        "slug": p.name, "status": st or None, "steps": steps,
        "questions": [x for x in q.get("questions", []) if q.get("status") == "open"] if q else [],
        "conversation": conversation(p), "gate": gate_summary(p),
        "models": [{"role": a, "named": b.strip(), "used": c.strip()} for a, b, c in models],
        "notes": notes, "report": read_text(p / "report.md").strip(),
        "ask": split_ask(read_text(p / "ask.md"))[0], "files": list_files(p),
    }


def write_ask(p, vision, prompts_by, build_with):
    """Hand a request to the hub: models.md from the pickers (none when both are Auto), then ask.md."""
    roles = []
    if prompts_by in PICKER_MODELS:
        roles.append(f"planner: {PICKER_MODELS[prompts_by]}")
    if build_with in PICKER_MODELS:
        roles.append(f"builder: {PICKER_MODELS[build_with]}")
    if roles:
        safe_write(p / "models.md", "\n".join(roles) + "\n")
    elif (p / "models.md").exists():
        (p / "models.md").unlink()
    safe_write(p / "ask.md", vision.strip() + "\n")


def write_answers(p, answers):
    """Add the owner's answers under "## Answers" in ask.md (earlier answers kept). The hub sees ask.md change and
    resumes the run where it stopped."""
    ask, old = split_ask(read_text(p / "ask.md"))
    merged = dict(old)
    merged.update({int(k): " ".join(str(v).split()) for k, v in answers.items() if str(v).strip()})
    lines = [f"{n}. {merged[n]}" for n in sorted(merged)]
    safe_write(p / "ask.md", ask.strip() + "\n\n## Answers\n\n" + "\n".join(lines) + "\n")


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "Distill/2"

    def log_message(self, fmt, *args):
        sys.stderr.write(f"{now()}  {self.address_string()}  {fmt % args}\n")

    # Only this page may call the API: reject other hosts (DNS rebinding) and other origins (cross-site posts).
    def allowed(self):
        hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
        if self.headers.get("Host") not in hosts:
            return False
        origin = self.headers.get("Origin")
        if self.command == "POST" and origin is not None and origin not in {f"http://{h}" for h in hosts}:
            return False
        return True

    def send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        data = body if isinstance(body, bytes) else (json.dumps(body) if not isinstance(body, str) else body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def error(self, code, msg):
        self.send(code, {"error": msg})

    def read_body(self, limit):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > limit:
            return None
        return self.rfile.read(n)

    def read_json(self):
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return None
        raw = self.read_body(MAX_JSON)
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return None

    def do_GET(self):
        if not self.allowed():
            return self.error(403, "forbidden")
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self.send(200, APP_PAGE.read_bytes(), "text/html; charset=utf-8",
                             {"Content-Security-Policy": PAGE_CSP, "Referrer-Policy": "no-referrer"})
        if path == "/status":
            return self.send(200, STATUS_PAGE.read_bytes(), "text/html; charset=utf-8",
                             {"Content-Security-Policy": PAGE_CSP, "Referrer-Policy": "no-referrer"})
        if path == "/api/status":
            return self.send(200, all_status())
        if path == "/favicon.ico":
            return self.send(204, b"", "image/x-icon")
        m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/(status|view)", path)
        if m:
            p = project_dir(m.group(1))
            if not p:
                return self.error(404, "no such project")
            view = project_view(p)
            view["hub"] = hub_state()["alive"]
            return self.send(200, view)
        m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/files/(.+)", path)
        if m:
            p = project_dir(m.group(1))
            rel = unquote(m.group(2))
            target = (p / rel) if p else None
            if not p or ".." in rel.split("/") or not inside(p, target) or not target.is_file():
                return self.error(404, "not found")
            ctype = mimetypes.guess_type(target.name)[0] or "text/plain"
            if ctype.startswith("text/") or ctype in ("application/json", "text/markdown"):
                ctype += "; charset=utf-8"
            if target.suffix in (".md", ".txt", ".csv"):
                ctype = "text/plain; charset=utf-8"
            # Model-written pages run sandboxed in their own origin, so they cannot call this API.
            return self.send(200, target.read_bytes(), ctype, {"Content-Security-Policy": "sandbox allow-scripts"})
        return self.error(404, "not found")

    def do_POST(self):
        if not self.allowed():
            return self.error(403, "forbidden")
        path = urlparse(self.path).path
        if path == "/api/hub/stop":
            if self.read_json() is None:                   # JSON only, so a plain form post cannot reach this
                return self.error(400, "JSON body required")
            hub = hub_state()
            if not hub["alive"]:
                return self.error(409, "the hub is not running")
            os.kill(hub["pid"], signal.SIGTERM)            # only sent to a hub that checked in within 15 seconds
            return self.send(200, {"status": "stopping"})
        if path == "/api/projects":
            data = self.read_json()
            vision = (data or {}).get("vision", "").strip() if isinstance(data, dict) else ""
            if not vision or len(vision) > 4000:
                return self.error(400, "vision required (at most 4,000 characters)")
            return self.send(200, {"slug": create_project(vision)})
        m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/(vision|ask)", path)
        if m:
            p = project_dir(m.group(1))
            data = self.read_json()
            data = data if isinstance(data, dict) else {}
            vision = str(data.get("vision", "")).strip()
            if not p:
                return self.error(404, "no such project")
            if not vision or len(vision) > 4000:
                return self.error(400, "vision required (at most 4,000 characters)")
            if not hub_state()["alive"]:
                return self.error(409, "the hub is not running, so nothing would run this. Start it with: "
                                       "python3 ~/Desktop/distill/server.py")
            if (read_json_file(p / "work" / "status.json").get("state") == "running"):
                return self.error(409, "a run is already going for this project")
            write_ask(p, vision, str(data.get("prompts_by", "Auto")), str(data.get("build_with", "Auto")))
            return self.send(200, {"status": "handed to the hub"})
        m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/answers", path)
        if m:
            p = project_dir(m.group(1))
            data = self.read_json()
            answers = data.get("answers") if isinstance(data, dict) else None
            if not p:
                return self.error(404, "no such project")
            if not isinstance(answers, dict) or not answers or not all(str(k).isdigit() for k in answers) \
                    or sum(len(str(v)) for v in answers.values()) > 4000:
                return self.error(400, "answers required, as {question number: answer}")
            if not (p / "ask.md").is_file():
                return self.error(409, "this project has no ask.md yet")
            write_answers(p, answers)
            return self.send(200, {"status": "answers saved to ask.md"})
        m = re.fullmatch(r"/api/projects/([a-z0-9-]+)/upload", path)
        if m:
            p = project_dir(m.group(1))
            ctype = self.headers.get("Content-Type") or ""
            if not p:
                return self.error(404, "no such project")
            if not ctype.startswith("multipart/form-data"):
                return self.error(400, "multipart form required")
            raw = self.read_body(MAX_UPLOAD)
            if raw is None:
                return self.error(413, "file missing or larger than 20 MB")
            msg = BytesParser(policy=email_policy).parsebytes(b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + raw)
            part = next((pt for pt in msg.iter_parts() if pt.get_filename()), None) if msg.is_multipart() else None
            if part is None:
                return self.error(400, "no file in the form")
            name = clean_name(part.get_filename())
            dest = p / "input" / name
            stem, suf, n = dest.stem, dest.suffix, 2
            while dest.exists():
                dest, n = p / "input" / f"{stem}-{n}{suf}", n + 1
            if not inside(p / "input", dest):
                return self.error(400, "bad file name")
            dest.write_bytes(part.get_payload(decode=True) or b"")
            return self.send(200, {"name": dest.name})
        return self.error(404, "not found")


def main():
    global PORT
    PROJECTS.mkdir(parents=True, exist_ok=True)
    ensure_demo()
    if not os.path.exists(CLAUDE):
        print("WARNING: the claude CLI was not found; loops will fail.", file=sys.stderr)
    httpd = None
    for port in range(BASE_PORT, BASE_PORT + 20):
        try:
            httpd = ThreadingHTTPServer((HOST, port), Handler)
            PORT = port
            break
        except OSError:
            continue
    if httpd is None:
        sys.exit(f"No free port between {BASE_PORT} and {BASE_PORT + 19}.")
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))   # stop like Ctrl+C
    hub = None
    if not hub_state()["alive"]:
        log = open(PROJECTS / ".hub.log", "a", encoding="utf-8")
        hub = subprocess.Popen([sys.executable, "-B", str(HERE / "hub.py")], stdout=log, stderr=subprocess.STDOUT,
                               cwd=str(HERE))
        print(f"Started the hub (pid {hub.pid}); its log is projects/.hub.log", flush=True)
    else:
        print("A hub is already running; this server hands it the requests.", flush=True)
    print(f"Distill is running at http://{HOST}:{PORT}  (local only; Ctrl+C to stop)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if hub and hub.poll() is None:
            hub.send_signal(signal.SIGTERM)          # the hub marks any run it was in the middle of as stopped
            try:
                hub.wait(timeout=15)
            except subprocess.TimeoutExpired:
                hub.kill()


if __name__ == "__main__":
    main()
