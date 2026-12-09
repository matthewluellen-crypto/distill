#!/usr/bin/env python3
"""Independent check of a Distill dashboard built from an .xlsx (Iteration 5).

Reads the workbook straight from the zip with its own code: it does not import connectors/excel_connector.py or
csv_connector.py. Then it recomputes, in plain Python, every number a page about this workbook could show (totals,
per-group sums, averages, medians, counts, revenue as units times price, shares, monthly figures, and the cached
formula values), pulls every number out of the page's HTML, and matches each one to an independent value.

    python3 tests/verify_excel.py <workbook.xlsx> <page.html> [<page.html> ...]

Exit 0 when every number on the page(s) matches an independent value, 1 otherwise. Dates on the page must be
YYYY-MM-DD (or a YYYY-MM month); the dates the workbook holds are listed so they can be compared.
"""
import datetime
import html
import itertools
import re
import statistics
import sys
import zipfile
from xml.etree import ElementTree

M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


# ---------------------------------------------------------------- read the workbook, independently
KINDS = {}      # Iteration 6: sheet name -> {cell ref: "date" (a real date serial), "text", "number" or "other"}


def load(path):
    z = zipfile.ZipFile(path)
    wb = ElementTree.fromstring(z.read("xl/workbook.xml"))
    pr = wb.find(M + "workbookPr")
    is1904 = pr is not None and pr.get("date1904") in ("1", "true")
    rels = {r.get("Id"): r.get("Target") for r in ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter(REL + "Relationship")}
    strings = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).iter(M + "si"):
            strings.append("".join(t.text or "" for t in si.iter(M + "t")))
    st = ElementTree.fromstring(z.read("xl/styles.xml"))
    custom = {n.get("numFmtId"): n.get("formatCode") for n in st.iter(M + "numFmt")}
    date_xf = []
    for xf in st.find(M + "cellXfs"):
        fid = xf.get("numFmtId", "0")
        code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", custom.get(fid, ""))
        date_xf.append(int(fid) in [*range(14, 23), *range(27, 37), *range(45, 51), 57] or bool(re.search(r"[ymdYMD]", code)))
    sheets = {}
    formulas = {}
    for sh in wb.iter(M + "sheet"):
        name, target = sh.get("name"), rels[sh.get(RID)]
        root = ElementTree.fromstring(z.read("xl/" + target.lstrip("/").replace("xl/", "", 1)))
        grid = {}
        kinds = KINDS.setdefault(name, {})
        for c in root.iter(M + "c"):
            ref = c.get("r")
            col, row = re.match(r"([A-Z]+)(\d+)", ref).groups()
            v, t = c.find(M + "v"), c.get("t")
            if c.find(M + "f") is not None:
                formulas.setdefault(name, []).append((ref, c.find(M + "f").text, v.text if v is not None else None))
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(M + "t"))
            elif v is None:
                continue
            elif t == "s":
                val = strings[int(v.text)]
                kinds[ref] = "text"
            elif t in ("str", "e"):
                val = v.text
            elif t == "b":
                val = v.text == "1"
            else:
                x = float(v.text)
                kinds[ref] = "date" if date_xf[int(c.get("s", "0"))] else "number"
                if date_xf[int(c.get("s", "0"))]:
                    base = datetime.date(1904, 1, 1) if is1904 else datetime.date(1899, 12, 30)
                    n = int(x)
                    if not is1904 and n < 61:
                        base = datetime.date(1899, 12, 31)
                    val = (base + datetime.timedelta(days=n)).isoformat()
                else:
                    val = x
            grid[(int(row), col)] = val
        rows = sorted({r for r, _ in grid})
        cols = sorted({c for _, c in grid}, key=lambda s: (len(s), s))
        header = [grid.get((rows[0], c)) for c in cols]
        sheets[name] = [dict(zip(header, (grid.get((r, c)) for c in cols))) for r in rows[1:]]
    return sheets, formulas


# ---------------------------------------------------------------- every number a page could show
def facts(sheets):
    out = []                                  # (label, value)

    def add(label, v):
        out.append((label, v))

    for name, rows in sheets.items():
        add(f"{name}: row count", len(rows))
        cols = list(rows[0])
        num = [c for c in cols if all(isinstance(r[c], (int, float)) and not isinstance(r[c], bool) for r in rows)]
        txt = [c for c in cols if c not in num]
        extra = {}
        if {"units", "price"} <= set(num):    # revenue = units x price, row by row
            extra["revenue"] = [r["units"] * r["price"] for r in rows]
        series = {c: [r[c] for r in rows] for c in num}
        series.update(extra)
        for c, vals in series.items():
            add(f"{name}: total {c}", sum(vals))
            add(f"{name}: average {c}", sum(vals) / len(vals))
            add(f"{name}: median {c}", statistics.median(vals))
            add(f"{name}: min {c}", min(vals))
            add(f"{name}: max {c}", max(vals))
            for key in txt + (["month"] if "date" in cols else []):
                groups = {}
                for r, v in zip(rows, vals):
                    k = r["date"][:7] if key == "month" else r[key]
                    groups.setdefault(k, []).append(v)
                tot = sum(vals)
                for k, g in groups.items():
                    add(f"{name}: {c} sum for {key}={k}", sum(g))
                    add(f"{name}: {c} average for {key}={k}", sum(g) / len(g))
                    add(f"{name}: {c} median for {key}={k}", statistics.median(g))
                    add(f"{name}: {c} count for {key}={k}", len(g))
                    if tot:
                        add(f"{name}: {c} share for {key}={k}", sum(g) / tot)
                add(f"{name}: distinct {key}", len(groups))
        for r in rows:
            k = next((r[c] for c in txt if c != "date"), None)
            for c in num:
                add(f"{name}: {c} for {k}", r[c])
    return out


# ---------------------------------------------------------------- the page
NUM = re.compile(r"(?<![\w.])(-?\$?-?\d[\d,]*(?:\.\d+)?)(%?)")


def page_numbers(path):
    text = open(path, encoding="utf-8").read()
    has_script = bool(re.search(r"<script\b", text, re.I))
    body = re.sub(r"<style.*?</style>", " ", text, flags=re.S | re.I)
    body = re.sub(r'style="[^"]*"', " ", body)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    dates = re.findall(r"\b\d{4}-\d{2}(?:-\d{2})?\b", body)
    body = re.sub(r"\b\d{4}-\d{2}(?:-\d{2})?\b", " ", body)
    month_year = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(?:\d{1,2},?\s+)?((?:19|20)\d{2})\b")
    years = month_year.findall(body)                 # "December 2026": a date in words, not a data number
    body = month_year.sub(" ", body)
    nums = []
    for m in NUM.finditer(body):
        raw = m.group(1) + m.group(2)
        val = float(m.group(1).replace("$", "").replace(",", ""))
        dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
        ctx = " ".join(body[max(0, m.start() - 40):m.end() + 25].split())
        after = " ".join(body[m.end():m.end() + 40].split())
        nums.append((raw, val, dec, m.group(2) == "%", ctx, after))
    return nums, dates, has_script, years


def match(val, dec, pct, fs):
    """Independent values that show as this page number at its shown precision."""
    hits = []
    for label, v in fs:
        if isinstance(v, bool):
            continue
        for cand in ((v * 100,) if pct else (v,)):
            if round(cand, dec) == round(val, dec) or abs(cand - val) < 0.5 * 10 ** -dec + 1e-9:
                hits.append((label, cand))
    return hits


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    book, pages = sys.argv[1], sys.argv[2:]
    sheets, formulas = load(book)
    fs = facts(sheets)
    ok = True
    print(f"Workbook {book}: sheets {', '.join(f'{k} ({len(v)} rows)' for k, v in sheets.items())}")
    for name, fl in formulas.items():
        print(f"Formula cells on {name} (cached values read from <v>, never evaluated):")
        for ref, f, v in fl:
            print(f"  {ref} ={f} cached {v}")
    wb_dates = sorted({v for rows in sheets.values() for r in rows for v in r.values() if isinstance(v, str)
                       and re.match(r"^\d{4}-\d{2}-\d{2}$", v)})
    print(f"Dates in the workbook: {wb_dates[0]} to {wb_dates[-1]} ({len(wb_dates)} distinct)" if wb_dates else "No dates.")
    for page in pages:
        nums, dates, script, years = page_numbers(page)
        print(f"\nPage {page}: {len(nums)} numbers, {len(dates)} dates, script tag: {'YES (FAIL)' if script else 'none'}")
        ok &= not script
        months = {d[:7] for d in wb_dates}
        for d in dates:
            good = d in wb_dates or d in months
            if not good:
                print(f"  DATE {d}: not a date or month in the workbook (check: it may be the run date)")
        print(f"  dates on the page that are workbook dates or months: {sum(d in wb_dates or d in months for d in dates)} of {len(dates)}")
        wb_years = {d[:4] for d in wb_dates}
        if years:
            print(f"  dates in words (month and year): {len(years)}, years {sorted(set(years))}, "
                  f"{'all workbook years' if set(years) <= wb_years else 'NOT all workbook years (FAIL)'}")
            ok &= set(years) <= wb_years
        print(f"  {'page number':>14}  {'independent value':>20}  from")
        labels = {v for rows in sheets.values() for r in rows for v in r.values() if isinstance(v, str)}
        seq = 0
        for raw, val, dec, pct, ctx, after in nums:
            if dec == 0 and not pct and "$" not in raw and val == seq + 1 and any(after.startswith(l) for l in labels):
                seq += 1                               # "1 Pen", "2 Notebook": a rank, a position in the list
                print(f"  {raw:>14}  {'(rank)':>20}  position {int(val)} in a ranked list, followed by "
                      f"'{next(l for l in labels if after.startswith(l))}'; not a data number")
                continue
            hits = match(val, dec, pct, fs)
            if hits:
                near = [h for h in hits if any(w and w.lower() in ctx.lower()
                                               for w in re.findall(r"=([^=]+)$", h[0].split(": ", 1)[1]))]
                label, cand = (near or hits)[0]
                print(f"  {raw:>14}  {cand:>20.6g}  {label}" + ("" if near else "  (weak: its label is not next to it)"))
            else:
                ok = False
                print(f"  {raw:>14}  {'NO MATCH':>20}  context: ...{ctx}...")
    print("\nRESULT:", "PASS, every number matches an independent value" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
