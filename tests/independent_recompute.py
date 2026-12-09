#!/usr/bin/env python3
"""Iteration 8, the gate: recompute every result of a Distill run from the raw input files, independently.

    python3 tests/independent_recompute.py <project dir>

Writes <project>/work/independent-check.md and exits 0 only when every number in every result file matches.

This is a second implementation. It imports nothing from connectors/ and nothing from loop.py, and it never reads
an answer key. It does its own work:
- reads each .xlsx itself (zipfile and xml: shared strings, cell types, cached formula values, date serials in the
  1900 and 1904 systems) and each .csv with the csv module;
- applies the cleaning rules as stated in prompts/distill-build-prompt-10-amendment.md: a text date in a date column
  written YYYY-MM-DD, "Nov 3, 2026" or "3 Nov 2026" (month names short or full) is read as that date, any other
  text there is unreadable and left empty; a slash date (04/03/2026) is read only in the order the last DATE ORDER
  section of work/plan.md gives, and is unreadable without one; exact duplicate rows are removed and counted; weekday and day_type are
  added from the first date column. A cell typed as text that is a plain number (12.5) counts as that number, the
  same rule every CSV cell gets. CSV files get no cleaning (the CSV connector does none);
- applies the planner's merges exactly as written in the project's work/plan.md (the last SAME PRODUCT section,
  the one the run used); a merge with no reason is refused, and then nothing matches;
- re-evaluates every recipe and every change in its own code and compares each number in each result file: the
  value or every table cell, shares, rows scanned and matched, group counts, note counts, and the cleaning file.
"""
import csv
import datetime
import json
import math
import re
import statistics
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
DATE_IDS = set(range(14, 23)) | set(range(27, 37)) | set(range(45, 51)) | {57}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


# ---------------------------------------------------------------- read the files, this script's own way
def month_no(word):
    w = word.lower().rstrip(".")
    for i, m in enumerate(MONTHS, 1):
        if w == m or w == m[:3] or (m == "september" and w == "sept"):
            return i
    return None


def text_date(s):
    s = " ".join(s.split())
    try:
        m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", s)
        if m:
            return datetime.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        m = re.fullmatch(r"([A-Za-z]+\.?) (\d{1,2}),? (\d{4})", s)
        if m and month_no(m[1]):
            return datetime.date(int(m[3]), month_no(m[1]), int(m[2])).isoformat()
        m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]+\.?),? (\d{4})", s)
        if m and month_no(m[2]):
            return datetime.date(int(m[3]), month_no(m[2]), int(m[1])).isoformat()
    except ValueError:
        return None
    return None


def slash_date(s, order):
    """04/03/2026 read in the given order ("day first" or "month first"), or None. With no order: None."""
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", " ".join(s.split()))
    if not m:
        return None
    a, b, y = int(m[1]), int(m[2]), int(m[3])
    day, mon = {"day first": (a, b), "month first": (b, a)}.get(order, (None, None))
    try:
        return datetime.date(y, mon, day).isoformat() if day else None
    except ValueError:
        return None


def is_slash_date(s):
    return any(slash_date(s, o) for o in ("day first", "month first"))


def read_xlsx(path):
    """{sheet: (header, [(row number, [(value, kind)])])}; kind is text, number, date, bool or bad."""
    z = zipfile.ZipFile(path)
    wb = ElementTree.fromstring(z.read("xl/workbook.xml"))
    pr = wb.find(M + "workbookPr")
    d1904 = pr is not None and (pr.get("date1904") or "").lower() in ("1", "true")
    rels = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter(REL + "Relationship")}
    strings = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).iter(M + "si"):
            strings.append("".join(t.text or "" for t in si.iter(M + "t")))
    is_date = []
    if "xl/styles.xml" in z.namelist():
        st = ElementTree.fromstring(z.read("xl/styles.xml"))
        fmts = {n.get("numFmtId"): n.get("formatCode") or "" for n in st.iter(M + "numFmt")}
        xfs = st.find(M + "cellXfs")
        for xf in (xfs if xfs is not None else []):
            fid = xf.get("numFmtId", "0")
            code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", fmts.get(fid, ""))
            is_date.append(int(fid) in DATE_IDS or bool(re.search(r"[ymd]", code, re.I)))
    out = {}
    for sh in wb.iter(M + "sheet"):
        target = rels[sh.get(RID)].lstrip("/")
        part = target if target.startswith("xl/") else "xl/" + target
        root = ElementTree.fromstring(z.read(part))
        rows = []
        for row in root.iter(M + "row"):
            cells = {}
            for c in row.findall(M + "c"):
                col, rnum = re.match(r"([A-Z]+)(\d+)", c.get("r")).groups()
                ci = 0
                for ch in col:
                    ci = ci * 26 + ord(ch) - 64
                ci -= 1
                t, v = c.get("t", "n"), c.find(M + "v")
                if t == "inlineStr":
                    cells[ci] = ("".join(x.text or "" for x in c.iter(M + "t")), "text")
                elif v is None or v.text is None:
                    if c.find(M + "f") is not None:
                        cells[ci] = (None, "bad")
                elif t == "s":
                    cells[ci] = (strings[int(v.text)], "text")
                elif t == "str":
                    cells[ci] = (v.text, "text")
                elif t == "b":
                    cells[ci] = ("TRUE" if v.text == "1" else "FALSE", "bool")
                elif t == "e":
                    cells[ci] = (None, "bad")
                else:
                    x = float(v.text)
                    s = int(c.get("s", "0") or 0)
                    if s < len(is_date) and is_date[s]:
                        n = int(math.floor(x))
                        if d1904:
                            cells[ci] = ((datetime.date(1904, 1, 1) + datetime.timedelta(days=n)).isoformat(), "date")
                        elif n == 60 or n < 1:
                            cells[ci] = (None, "bad")
                        else:
                            base = datetime.date(1899, 12, 31) if n < 60 else datetime.date(1899, 12, 30)
                            cells[ci] = ((base + datetime.timedelta(days=n)).isoformat(), "date")
                    else:
                        cells[ci] = (x, "number")
            if any(val not in (None, "") for val, _ in cells.values()) or any(k == "bad" for _, k in cells.values()):
                rows.append((int(row.get("r")), cells))
        if not rows or rows[0][0] != 1:
            out[sh.get("name")] = None                               # no header in row 1: not usable
            continue
        hdr_cells = rows[0][1]
        width = max(hdr_cells) + 1
        header = [hdr_cells.get(i, (None, ""))[0] for i in range(width)]
        out[sh.get("name")] = (header, [(rn, [cells.get(i, (None, "")) for i in range(width)]) for rn, cells in rows[1:]])
    return out


def money(v):
    """'$12.50', '1,234.00', '(4.50)' as a number, or None (this script's own reading)."""
    s = v.strip()
    if not re.fullmatch(r"\(?-?[$\u20ac\u00a3]?\s?-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?\)?", s):
        return None
    neg = (s.startswith("(") and s.endswith(")")) or "-" in s
    x = float(re.sub(r"[()$\u20ac\u00a3,\s-]", "", s))
    return -x if neg else x


def plain_number(v):
    return isinstance(v, str) and bool(re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?", v, re.I))


def clean_sheet(header, rows, merges, order=None, totals=()):
    """The stated cleaning rules (Iteration 9 order). Returns (dict rows, facts).
    1. exact duplicates on the raw cells; 2. trim text; 3. money text in an otherwise numeric column;
    4. total rows (bottom rows that total the rows above, and rows the plan names); 5. dates, merges, weekday."""
    width = len(header)
    seen, keep = set(), set()
    for i, (_, r) in enumerate(rows):
        key = tuple(r)
        if key not in seen:
            seen.add(key)
            keep.add(i)
    date_cols = []
    for ci in range(width):
        filled = [r[ci] for _, r in rows if r[ci][0] not in (None, "")]
        good = sum(1 for v, k in filled if k == "date" or (k == "text" and (text_date(v) or is_slash_date(v))))
        if filled and good >= 0.8 * len(filled) and good:
            date_cols.append(ci)
    parsed = unreadable = trimmed = 0
    table = []
    for i, (_, r) in enumerate(rows):
        vals = []
        for ci in range(width):
            v, k = r[ci]
            if k == "text" and v != v.strip():
                trimmed += i in keep
                v = v.strip()
            if k == "bad":
                v = None
            elif ci in date_cols and v not in (None, "") and k != "date":
                d = (text_date(v) or slash_date(v, order)) if k == "text" else None
                if d:
                    parsed += 1
                    v = d
                else:
                    unreadable += 1
                    v = None
            elif k == "text" and plain_number(v):
                v = float(v)                       # a number typed as text is a number, the rule every CSV cell gets
            vals.append(v)
        table.append(vals)
    money_read = {}
    for ci in range(width):
        if ci in date_cols:
            continue
        filled = [(i, vals[ci]) for i, vals in enumerate(table) if vals[ci] not in (None, "")]
        if filled and all(num(v) or money(v) is not None for _, v in filled) and any(isinstance(v, str) for _, v in filled):
            for i, v in filled:
                if isinstance(v, str):
                    table[i][ci] = money(v)
                    if i in keep:
                        money_read[header[ci]] = money_read.get(header[ci], 0) + 1
    gone = set()
    for col, value in totals:                      # rows the plan names as totals come out first
        if col in header:
            ci = header.index(col)
            gone |= {j for j, vals in enumerate(table) if vals[ci] == value}
    numeric = [ci for ci in range(width) if ci not in date_cols and any(v[ci] not in (None, "") for v in table)
               and all(num(v[ci]) for v in table if v[ci] not in (None, ""))]
    rest = [j for j in range(len(table)) if j not in gone]
    i = len(rest) - 1
    while i >= 2 and numeric:                      # then bottom rows that total the rows above them
        row = table[rest[i]]
        filled = [ci for ci in numeric if row[ci] not in (None, "")]
        if not filled or any(abs(row[ci] - math.fsum(table[j][ci] for j in rest[:i] if num(table[j][ci]))) > 0.005
                             for ci in filled):
            break
        gone.add(rest[i])
        i -= 1
    kept = [list(vals) for j, vals in enumerate(table) if j in keep and j not in gone]
    renamed = {}
    for vals in kept:
        for ci in range(width):
            if ci not in date_cols and isinstance(vals[ci], str) and vals[ci] in merges:
                renamed[vals[ci]] = renamed.get(vals[ci], 0) + 1
                vals[ci] = merges[vals[ci]]
    out = []
    for vals in kept:
        d = dict(zip(header, vals))
        if date_cols and "weekday" not in header and "day_type" not in header:
            dv = vals[date_cols[0]]
            if dv:
                wd = datetime.date.fromisoformat(dv).weekday()
                d["weekday"], d["day_type"] = WEEKDAYS[wd], ("weekend" if wd >= 5 else "weekday")
            else:
                d["weekday"] = d["day_type"] = None
        out.append(d)
    cols = list(header) + (["weekday", "day_type"] if out and "weekday" in out[0] and "weekday" not in header else [])
    missing = {h: sum(1 for d in out if d.get(h) in (None, "")) for h in cols}
    facts = {"rows_in_file": len(rows), "duplicate_rows_removed": len(rows) - len(keep),
             "rows_after_cleaning": len(kept), "text_dates_parsed": parsed, "text_dates_unreadable": unreadable,
             "missing_values": {h: n for h, n in missing.items() if n}, "merged_rows": renamed,
             "text_cells_trimmed": trimmed, "total_rows_removed": len(gone & keep), "money_text_read": money_read}
    return out, facts


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        it = csv.reader(f)
        header = next(it)
        rows = []
        for r in it:
            if not any(r):
                continue
            d = {}
            for h, v in zip(header, r + [""] * (len(header) - len(r))):
                if v == "":
                    d[h] = None
                else:
                    try:
                        d[h] = float(v)
                    except ValueError:
                        d[h] = v
            rows.append(d)
    return rows


def plan_date_order(plan_text):
    """The last DATE ORDER section of work/plan.md: "day first", "month first" or None."""
    parts = re.split(r"^===\s*DATE ORDER\s*===\s*$", plan_text, flags=re.M | re.I)
    if len(parts) < 2:
        return None
    body = re.split(r"^===", parts[-1], maxsplit=1, flags=re.M)[0]
    words = [l.strip().strip("`\"'.").lower() for l in body.splitlines() if l.strip()]
    return words[0] if words and words[0] in ("day first", "month first") else None


def plan_totals(plan_text):
    """The last TOTAL ROWS section of work/plan.md: [(column, value)], each line `<column> = <value> because ...`."""
    parts = re.split(r"^===\s*TOTAL ROWS\s*===\s*$", plan_text, flags=re.M | re.I)
    if len(parts) < 2:
        return []
    body = re.split(r"^===", parts[-1], maxsplit=1, flags=re.M)[0]
    out = []
    for line in body.splitlines():
        m = re.match(r"""^\s*[-*]?\s*["'`]?(.+?)["'`]?\s*=\s*["'`]?(.+?)["'`]?\s+because\b""", line, re.I)
        if m:
            out.append((m.group(1).strip(), m.group(2).strip()))
    return out


def plan_merges(plan_text):
    """The merges in the last SAME PRODUCT section of work/plan.md: ({spelling: name}, problems)."""
    parts = re.split(r"^===\s*SAME PRODUCT\s*===\s*$", plan_text, flags=re.M | re.I)
    if len(parts) < 2:
        return {}, []
    body = re.split(r"^===", parts[-1], maxsplit=1, flags=re.M)[0]
    merges, problems = {}, []
    for line in body.splitlines():
        line = line.strip().lstrip("-*").strip()
        if not line or line.lower().strip(".") in ("none", "(none)", "n/a"):
            continue
        m = re.match(r"""^["'`]?(.+?)["'`]?\s*=\s*["'`]?(.+?)["'`]?(?:\s+because\b\s*(.*))?$""", line, re.I | re.S)
        if not m:
            problems.append(f"not a merge line: {line}")
            continue
        if not (m.group(3) or "").strip():
            problems.append(f"merge without a reason: {line}")
            continue
        if m.group(1).strip() != m.group(2).strip():
            merges[m.group(1).strip()] = m.group(2).strip()
    for _ in range(10):
        merges = {k: merges.get(v, v) for k, v in merges.items()}
    return merges, problems


# ---------------------------------------------------------------- evaluate a recipe, this script's own way
def args_of(s):
    return [a.strip() for a in s.split(",")]


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def evaluate(recipe, rows):
    steps = [x.strip() for x in recipe.split("|") if x.strip()]
    matched, computes = list(rows), []
    gb = scalar = share = sort = take = None
    for st in steps:
        m = re.match(r"^([a-z_]+)\((.*)\)$", st, re.S)
        op, a = m.group(1), m.group(2)
        if op == "filter":
            col, cmp_, val = args_of(a)

            def keep(r, col=col, cmp_=cmp_, val=val):
                v = r.get(col)
                if v in (None, ""):
                    return False
                if num(v):
                    try:
                        x, y = float(v), float(val)
                    except ValueError:
                        return False
                else:
                    x, y = str(v), val
                return {"=": x == y, "!=": x != y, ">": x > y, "<": x < y, ">=": x >= y, "<=": x <= y}[cmp_]
            matched = [r for r in matched if keep(r)]
        elif op == "compute":
            new, x, _, y = args_of(a)
            computes.append((new, x, y))
        elif op == "group_by":
            gb = args_of(a)
        elif op == "share":
            share = a.strip()
        elif op == "sort":
            sort = args_of(a)
        elif op in ("top", "limit"):
            take = int(a)
        else:
            scalar = (op, a.strip())
    work = []
    for r in matched:
        r = dict(r)
        for new, x, y in computes:
            r[new] = r[x] * r[y] if num(r.get(x)) and num(r.get(y)) else None
        work.append(r)
    out = {"rows_scanned": len(rows), "rows_matched": len(work)}
    if scalar:
        op, col = scalar
        if op == "count":
            out["value"] = len(work)
            return out
        vals = [r.get(col) for r in work]
        good = [v for v in vals if v not in (None, "")]
        out["missing_value"] = len(vals) - len(good)
        if op == "distinct":
            out["value"] = len(set(good))
            return out
        if op in ("min", "max") and good and not all(num(v) for v in good):
            out["value"] = (min if op == "min" else max)(str(v) for v in good)
            return out
        good = [v for v in good if num(v)]
        out["missing_value"] = len(vals) - len(good)
        if not good:
            out["value"] = None
        else:
            out["value"] = {"sum": math.fsum, "average": lambda g: math.fsum(g) / len(g), "median": statistics.median,
                            "min": min, "max": max}[op](good)
        return out
    key, agg, target = gb
    mm = re.match(r"^month\((.+)\)$", key)
    groups, mk, mv = {}, 0, 0
    for r in work:
        raw = r.get(mm.group(1).strip()) if mm else r.get(key)
        k = (raw[:7] if isinstance(raw, str) and raw else None) if mm else raw
        if num(k) and float(k).is_integer():
            k = str(int(k))
        if k in (None, ""):
            k, mk = "(missing)", mk + 1
        g = groups.setdefault(str(k), [0, []])
        g[0] += 1
        if agg != "count":
            v = r.get(target)
            if num(v):
                g[1].append(v)
            else:
                mv += 1
    table = {}
    for k, (n, vals) in groups.items():
        table[k] = (n if agg == "count" else math.fsum(vals) if agg == "sum" else
                    (math.fsum(vals) / len(vals) if vals else None) if agg == "average" else
                    (statistics.median(vals) if vals else None))
    out.update({"table": table, "groups": len(table), "missing_key": mk, "missing_value": mv, "take": take,
                "sort": sort, "key": "month" if mm else key})
    if share:
        tot = math.fsum(v for v in table.values() if v is not None)
        out["share"] = {k: (v / tot if tot and v is not None else None) for k, v in table.items()}
    return out


def close(a, b, tol=0.005):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    return abs(float(a) - float(b)) <= tol


# ---------------------------------------------------------------- compare
def main():
    proj = Path(sys.argv[1]).resolve()
    plan = (proj / "work" / "plan.md").read_text(encoding="utf-8") if (proj / "work" / "plan.md").is_file() else ""
    merges, problems = plan_merges(plan)
    order = plan_date_order(plan)
    totals = plan_totals(plan)
    rows_out, bad = [], 0
    sources, facts = {}, {}

    def add(f, what, got, want, ok):
        nonlocal bad
        bad += not ok
        rows_out.append((f, what, got, want, "OK" if ok else "MISMATCH"))

    for p in problems:
        add("work/plan.md", "SAME PRODUCT", p, "every merge gives a reason", False)
    for f in sorted((proj / "input").iterdir()) if (proj / "input").is_dir() else []:
        if f.suffix.lower() == ".xlsx":
            for sheet, data in read_xlsx(f).items():
                if data:
                    rows, fx = clean_sheet(data[0], data[1], merges, order, totals)
                    sources[f"input/{f.name}#{sheet}"] = rows
                    facts[(f"input/{f.name}", sheet)] = fx
        elif f.suffix.lower() == ".csv":
            sources[f"input/{f.name}"] = read_csv(f)
    results = sorted((proj / "work" / "results").glob("*.json")) if (proj / "work" / "results").is_dir() else []
    cache = {}

    def run(name):
        if name not in cache:
            d = json.loads((proj / "work" / "results" / f"{name}.json").read_text())
            cache[name] = (d, evaluate(d["recipe"], sources[d["source"]]))
        return cache[name]

    for f in results:
        d = json.loads(f.read_text())
        name = f.name
        if f.stem == "data_cleaning":
            for wb in d["result"]["workbooks"]:
                for sh in wb["sheets"]:
                    fx = facts.get((wb["file"], sh["sheet"]))
                    if fx is None:
                        add(name, f"{sh['sheet']}", "in the cleaning file", "a usable sheet", False)
                        continue
                    for k in ("rows_in_file", "duplicate_rows_removed", "rows_after_cleaning", "text_dates_parsed",
                              "text_dates_unreadable"):
                        add(name, f"{sh['sheet']}: {k}", sh.get(k), fx[k], sh.get(k) == fx[k])
                    if "text_cells_trimmed" in sh:
                        add(name, f"{sh['sheet']}: text cells trimmed", sh["text_cells_trimmed"], fx["text_cells_trimmed"],
                            sh["text_cells_trimmed"] == fx["text_cells_trimmed"])
                    if "total_rows_removed" in sh:
                        n = len(sh["total_rows_removed"])
                        add(name, f"{sh['sheet']}: total rows left out", n, fx["total_rows_removed"],
                            n == fx["total_rows_removed"])
                    add(name, f"{sh['sheet']}: money written as text, read as numbers", sh.get("money_text_read", {}),
                        fx["money_text_read"], sh.get("money_text_read", {}) == fx["money_text_read"])
                    add(name, f"{sh['sheet']}: missing values", sh.get("missing_values", {}), fx["missing_values"],
                        sh.get("missing_values", {}) == fx["missing_values"])
                    for sp, n in sh.get("merged_rows", {}).items():
                        add(name, f"{sh['sheet']}: rows renamed from {sp}", n, fx["merged_rows"].get(sp, 0),
                            n == fx["merged_rows"].get(sp, 0))
                cols = {}
                for (wfile, sheet), _ in facts.items():
                    if wfile != wb["file"]:
                        continue
                    for r in sources[f"{wfile}#{sheet}"]:
                        for h, v in r.items():
                            if isinstance(v, str) and h not in ("weekday", "day_type"):
                                cols.setdefault(h, {}).setdefault(sheet, set()).add(v)
                want = {}
                for h, by in cols.items():
                    if len(by) < 2 or any(len(v) > 40 for v in by.values()):
                        continue
                    only = {s: sorted(v - set().union(*(o for s2, o in by.items() if s2 != s))) for s, v in by.items()}
                    only = {s: v for s, v in only.items() if v}
                    if only:
                        want[h] = only
                got = {u["column"]: {s: sorted(v) for s, v in u["only_on"].items()} for u in wb.get("only_on_one_sheet", [])}
                want = {h: v for h, v in want.items() if h in got or h in ("product", "item", "name")}
                add(name, "names on one sheet only", got, want, got == want)
            if "date_order" in d["result"]:
                add(name, "date order used", d["result"]["date_order"], order or "not settled",
                    d["result"]["date_order"] == (order or "not settled"))
            for m in d["result"].get("merges", []):
                add(name, f"merge {m['from']} = {m['to']}", m["from"], "a merge written in work/plan.md",
                    merges.get(m["from"]) == m["to"] or merges.get(m["from"]) == merges.get(m["to"], m["to"]))
            continue
        recipe = d.get("recipe", "")
        if recipe.startswith("change:"):
            later, earlier = [x.strip() for x in recipe.split(":", 1)[1].split(" - ")]
            le, ee = run(later)[1], run(earlier)[1]
            r = d["result"]
            if "rows" not in r:
                ch = le["value"] - ee["value"] if num(le["value"]) and num(ee["value"]) else None
                add(name, "earlier", r["earlier"], ee["value"], close(r["earlier"], ee["value"]))
                add(name, "later", r["later"], le["value"], close(r["later"], le["value"]))
                add(name, "change", r["change"], ch, close(r["change"], ch))
                continue
            kcol = r["columns"][0]
            for row in r["rows"]:
                k = str(row[kcol])
                ev, lv = ee["table"].get(k), le["table"].get(k)
                ch = lv - ev if ev is not None and lv is not None else None
                add(name, f"{kcol}={k} {earlier}", row[earlier], ev, close(row[earlier], ev))
                add(name, f"{kcol}={k} {later}", row[later], lv, close(row[later], lv))
                add(name, f"{kcol}={k} change", row["change"], ch, close(row["change"], ch))
            missing = (set(ee["table"]) | set(le["table"])) - {str(row[kcol]) for row in r["rows"]}
            for k in sorted(missing):
                add(name, f"{kcol}={k}", "missing", "a row", False)
            continue
        if d["source"] not in sources:
            add(name, "source", d["source"], "a source this script can read", False)
            continue
        ev = evaluate(recipe, sources[d["source"]])
        add(name, "rows scanned", d["rows_scanned"], ev["rows_scanned"], d["rows_scanned"] == ev["rows_scanned"])
        add(name, "rows matched", d["rows_matched"], ev["rows_matched"], d["rows_matched"] == ev["rows_matched"])
        r = d["result"]
        if "value" in r:
            add(name, "value", r["value"], ev["value"], close(r["value"], ev["value"]))
        else:
            kcol, vcol = r["columns"][0], r["columns"][1]
            add(name, "groups", d.get("groups_total"), ev["groups"], d.get("groups_total") == ev["groups"])
            seen = set()
            for row in r["rows"]:
                k = str(row[kcol])
                if k in seen:
                    add(name, f"{kcol}={k}", "a second row", "one row", False)
                seen.add(k)
                want = ev["table"].get(k, "no such group")
                add(name, f"{kcol}={k} {vcol}", row[vcol], want, want != "no such group" and close(row[vcol], want))
                if "share" in r["columns"]:
                    add(name, f"{kcol}={k} share", row["share"], ev["share"].get(k), close(row["share"], ev["share"].get(k), 1e-9))
            if not ev["take"]:
                for k in ev["table"]:
                    if k not in seen:
                        add(name, f"{kcol}={k}", "missing from the result", ev["table"][k], False)
        for note in d.get("notes", []):
            m = re.match(r"^([\d,]+) matched rows had no value in '([^']+)'", note)
            if m:
                n = int(m.group(1).replace(",", ""))
                add(name, f"note: rows with no {m.group(2)}", n, ev.get("missing_value"), n == ev.get("missing_value"))
            m = re.match(r"^([\d,]+) matched rows had no '([^']+)' value", note)
            if m:
                n = int(m.group(1).replace(",", ""))
                add(name, f"note: rows with no {m.group(2)}", n, ev.get("missing_key"), n == ev.get("missing_key"))
            m = re.search(r"over all ([\d,]+) groups", note)
            if m:
                n = int(m.group(1).replace(",", ""))
                add(name, "note: groups in the share total", n, ev.get("groups"), n == ev.get("groups"))

    def show(v):
        return f"{v:.6f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)

    ok = bad == 0 and bool(rows_out)
    lines = ["# Independent check", "",
             f"Written by tests/independent_recompute.py on {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}. "
             "A second implementation, sharing no code with the Distill connectors and reading no answer key, read "
             "the raw input files itself, applied the stated cleaning rules and the merges in work/plan.md, "
             "recomputed every recipe and change, and compared every number in work/results/.", "",
             f"Result files: {len(results)}. Numbers compared: {len(rows_out)}. Mismatches: {bad}.", "",
             f"**Result: {'PASS, every number matches the independent recompute' if ok else 'FAIL'}**", "",
             "| Result file | What | In the result file | Recomputed | |", "|---|---|---|---|---|"]
    lines += [f"| {a} | {b} | {show(c)} | {show(dd)} | {e} |" for a, b, c, dd, e in rows_out]
    (proj / "work" / "independent-check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{'PASS' if ok else 'FAIL'}: {len(results)} result files, {len(rows_out)} numbers compared, {bad} mismatches")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
