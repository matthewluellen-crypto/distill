"""Distill - the hub's number trace (Iteration 8).

Pulls every number out of a page (HTML or Markdown) and checks that each one traces to a result file in
work/results/. Allowed without a result file: dates (2026-12-31, 2026-12, Dec 31, 31 December 2026), years
(1900 to 2100), clock times in a timestamp, ranks (#1, 1st, No. 1, a numbered list marker), step and round
numbers the hub writes ("step 2 of 3", "round 1"), and digits inside file names. A number traces when a result-file
number rounds to it at the shown precision; a share may be shown as a percent; "$4.1k" or "1.2M" may be scaled; a
signed change may be shown without its sign ("fell by $560").

Iteration 9, small whole numbers: a whole number under 100 shown with no decimals, no $ and no % would otherwise
match almost anything. It traces only when a result file holds exactly that whole number (no rounding; the sign may
be left to the words) and that same result file shares a word with the text around the number on the page (60
characters each side). A result file's words are its name, columns, row labels, measure, sheet and the column names
and values in its recipe, with months spelled out from its dates. Two words are shared when the shorter, at least 3
letters long, starts the longer ("jun" and "june", "row" and "rows").

Standard library only. Plain Python: no model sees or runs this.
"""
import html
import json
import re
from pathlib import Path

MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|"
         r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?")
ALLOWED = [
    (r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?\b", "date"),
    (r"\b\d{1,2}:\d{2}(?::\d{2})?\b", "time"),
    (r"\b\d{4}-\d{2}\b", "month"),
    (rf"\b{MONTH} \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}\b", "date"),
    (rf"\b\d{{1,2}}(?:st|nd|rd|th)? {MONTH},? \d{{4}}\b", "date"),
    (rf"\b{MONTH} \d{{1,2}}(?:st|nd|rd|th)?\b", "date"),
    (rf"\b\d{{1,2}}(?:st|nd|rd|th)? {MONTH}", "date"),
    (r"\b[A-Za-z][\w-]*\d[\w.-]*\.(?:json|md|html|csv|xlsx|txt)\b", "file name"),
    (r"\b[\w./-]*(?:step|run|round)-\d+[\w./-]*", "file name"),
    (r"(?i)\b(?:steps?|rounds?|questions?|attempts?|retry|retries) \d+(?: (?:of|and|to) \d+)?\b", "step"),
    (r"(?i)\b\d+ (?:of|out of) \d+ steps?\b", "step"),
    (r"(?i)\b(?:all |the )?\d+ steps?\b", "step"),
    (r"(?i)#\d+\b|\bNo\. ?\d+\b|\b\d+(?:st|nd|rd|th)\b", "rank"),
    (r"(?m)^\s*\d{1,2}[.)] ", "rank"),
    (r"(?<![\d.,$-])\b(?:19|20)\d{2}\b(?![\d.,%])", "year"),
]
NUMBER = re.compile(r"(?<![\w.])(?P<neg>[-−])?\s?(?P<cur>\$)?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
                    r"(?P<suf>\s?[kKmM]\b)?(?P<pct>\s?%)?")


def page_text(path):
    t = Path(path).read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".html", ".htm"):
        t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", t)
        t = re.sub(r"(?is)<!--.*?-->", " ", t)
        t = re.sub(r"(?is)<table\b.*?</table>", rank_column, t)
        t = re.sub(r"(?is)<(td|th|li|p|div|h\d|tr|br|caption|section)\b[^>]*>", "\n", t)
        t = html.unescape(re.sub(r"(?s)<[^>]+>", " ", t))
    else:
        t = re.sub(r"`[^`\n]*`", " ", t)                      # code spans: file names and recipes, not figures
        t = re.sub(r"\]\([^)]*\)", "]", t)                    # link targets
    return t


FIRST_CELL = re.compile(r"(?is)(<tr\b[^>]*>\s*<t[dh]\b[^>]*>\s*)(\d+)(\s*</t[dh]>)")


def rank_column(m):
    """A table whose first column runs 1, 2, 3, ... n is a rank column: mark those cells as ranks."""
    t = m.group(0)
    firsts = [int(x.group(2)) for x in FIRST_CELL.finditer(t)]
    if firsts and firsts == list(range(1, len(firsts) + 1)):
        return FIRST_CELL.sub(lambda x: x.group(1) + "#" + x.group(2) + x.group(3), t)
    return t


def result_numbers(project):
    """Every number in every result file, its absolute value, table sizes and top(N); and, apart, the shares as
    percents. A number shown with % traces only to a share (or a field named percent), never to a plain number."""
    nums, pcts, small = set(), set(), {}
    found = set()

    def walk(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            nums.add(float(x))
            nums.add(abs(float(x)))
            if float(x).is_integer() and abs(x) < 100:
                found.add(int(abs(x)))
        elif isinstance(x, str):
            for m in NUMBER.finditer(x):
                v = float(m.group("num").replace(",", ""))
                nums.add(v)
                if v.is_integer() and v < 100 and "." not in m.group("num"):
                    found.add(int(v))
        elif isinstance(x, dict):
            for k, v in x.items():
                walk(k)
                walk(v)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    if k == "share":
                        pcts.add(abs(v) * 100)
                    elif re.search(r"(?i)pct|percent", str(k)):
                        pcts.add(abs(float(v)))
        elif isinstance(x, list):
            nums.add(float(len(x)))
            if len(x) < 100:
                found.add(len(x))
            for v in x:
                walk(v)
    folder = Path(project) / "work" / "results"
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        found.clear()
        walk(d)
        for m in re.finditer(r"\b(?:top|limit)\((\d+)\)", d.get("recipe", "")):
            nums.add(float(m.group(1)))
            found.add(int(m.group(1)))
        words = file_words(f.stem, d)
        for n in found:
            small.setdefault(n, []).append(words)
    return nums, pcts, small


MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december"]
STOP = set("the and for with from that this was were are has have had not but its into over than then them they "
           "there which what when where who all any each per out off our your you one two".split())


def tokens(text):
    return {w for w in re.findall(r"[a-z]+", str(text).lower().replace("_", " ")) if len(w) >= 3 and w not in STOP}


def file_words(stem, d):
    """The words a result file is about: its name, columns, row labels, measure, source sheet and recipe."""
    words = tokens(stem) | tokens(d.get("recipe", "")) | tokens(d.get("source", "").split("#")[-1])
    res = d.get("result") or {}
    words |= tokens(" ".join(res.get("columns") or [])) | tokens(res.get("measure", ""))
    for row in (res.get("rows") or [])[:500]:
        if isinstance(row, dict):
            words |= tokens(" ".join(str(v) for v in row.values() if isinstance(v, str)))
    for m in re.finditer(r"\d{4}-(\d{2})", d.get("recipe", "") + " " + json.dumps(res)[:20000]):
        if 1 <= int(m.group(1)) <= 12:
            words.add(MONTH_NAMES[int(m.group(1)) - 1])
    if stem == "data_cleaning":
        words |= {"duplicate", "copies", "copy", "rows", "row", "dates", "date", "text", "missing", "merged",
                  "renamed", "cleaned", "trimmed", "spaces", "total", "money", "unreadable", "sheet"}
    return words


def shares_word(a, b):
    for x in a:
        for y in b:
            s, l = (x, y) if len(x) <= len(y) else (y, x)
            if len(s) >= 3 and l.startswith(s):
                return True
    return False


def small_whole(m):
    """A whole number under 100 with no decimals, no $, no % and no k/M."""
    return ("." not in m.group("num") and "," not in m.group("num") and not m.group("cur") and not m.group("pct")
            and not m.group("suf") and int(m.group("num")) < 100)


def traces(m, nums, pcts):
    p = float(m.group("num").replace(",", ""))
    dec = len(m.group("num").split(".")[1]) if "." in m.group("num") else 0
    scale = {"k": 1e3, "m": 1e6}.get((m.group("suf") or "").strip().lower(), 1)
    half = 0.5 * 10 ** -dec + 1e-9
    if m.group("pct"):
        return any(abs(c - p) <= half for c in pcts)
    return any(abs((c / scale) - p) <= half for c in nums)


def trace_file(path, nums, pcts, small=None, extra=()):
    """[(number as shown, context, traced or why allowed)] for one page."""
    text = page_text(path)
    spans = []
    for pat, why in ALLOWED:
        for a in re.finditer(pat, text):
            spans.append((a.start(), a.end(), why))
    out = []
    for m in NUMBER.finditer(text):
        s = m.start("num")
        why = next((w for a, b, w in spans if a <= s < b), None)
        ctx = " ".join(text[max(0, m.start() - 50):m.end() + 30].split())
        if why:
            out.append((m.group(0).strip(), ctx, why))
        elif float(m.group("num").replace(",", "")) in extra:
            out.append((m.group(0).strip(), ctx, "the independent check's own count"))
        elif small is not None and small_whole(m):
            near = tokens(text[max(0, m.start() - 60):m.end() + 60])
            ok = any(shares_word(near, w) for w in small.get(int(m.group("num")), []))
            out.append((m.group(0).strip(), ctx, "result file, same subject" if ok else None))
        else:
            out.append((m.group(0).strip(), ctx, "result file" if traces(m, nums, pcts) else None))
    return out


def trace(project, pages, label, extra=()):
    """Trace every number on the given pages. extra: more numbers that count as traced (report.md may quote the
    independent check's own counts). Returns (ok, markdown lines)."""
    project = Path(project)
    nums, pcts, small = result_numbers(project)
    extra = {float(x) for x in extra}
    rows, bad, n = [], 0, 0
    for page in pages:
        page = Path(page)
        if not page.is_file():
            continue
        for shown, ctx, why in trace_file(page, nums, pcts, small, extra):
            n += 1
            if why is None:
                bad += 1
                rows.append(f"| {page.name} | {shown} | {ctx.replace('|', '/')} |")
    ok = bad == 0
    lines = [f"## Number trace: {label}", "",
             f"Numbers found: {n}. Traced to a result file or allowed (date, year, time, rank, step number, file "
             f"name): {n - bad}. Not traced: {bad}.", "",
             f"**Result: {'PASS, every number traces' if ok else 'FAIL, some numbers trace to no result file'}**", ""]
    if rows:
        lines += ["| Page | Number | Where it appears |", "|---|---|---|"] + rows + [""]
    return ok, lines
