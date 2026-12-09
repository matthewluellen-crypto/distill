"""Excel connector - Iteration 5, step 2 (file-talker-design.md section 4, "The Excel connector").

Reads .xlsx workbooks with the standard library only: an .xlsx file is a zip of XML files.

Jobs, the same contract as connectors/csv_connector.py:
1. recognize(path): is this an .xlsx workbook the connector can open? is_old_xls(path): an old binary .xls,
   which the hub refuses with a plain note (only .xlsx is supported).
2. profile(path, work_dir): write work/profile-<name>.json with one profile per sheet (sheet name, row count,
   column names, column types, up to 10 sample rows). A sheet with no header row, a blank first row or no data
   rows is listed as unusable with a plain reason. The profile is the only thing a model ever sees of the file.
3. Recipes: the same v2 vocabulary as the CSV connector (csv_connector.VOCABULARY, which does not grow here).
   sheet_rows(path, sheet) turns a sheet into rows of strings and csv_connector runs the recipe over them, so a
   recipe means exactly the same thing on a sheet as on a CSV.

Cell rules:
- Types: s is an index into the shared strings, str is a formula's string result, inlineStr keeps its text in the
  cell, b is a boolean (TRUE or FALSE), e is an error, n or no type is a number.
- A cell with a formula (an f element) is read from its cached value (the v element). The formula is never
  evaluated. A formula cell with no cached value is unreadable, and so is an error cell: both are left empty and
  listed in the profile under unreadable_cells. No value is invented.
- Dates: a number cell is a date only when its number format is a built-in date format (ids 14 to 22, 27 to 36,
  45 to 49, 50, 57) or a custom format whose code has y, m or d as date parts. Never from a column name. 1900
  system: serial 1 is 1900-01-01, serial 60 is Excel's fake 1900-02-29 (unreadable), serials above 60 shift by
  one day. 1904 system (when workbook.xml says date1904): serial 0 is 1904-01-01. Every date is written
  YYYY-MM-DD. A date that cannot be converted is unreadable, not guessed.

Messy data (Iteration 6, file-talker-design.md section 4, "Messy data"), in plain Python before any recipe runs:
- Text dates: in a date column (one where most filled cells are real dates or text dates), a text cell written
  YYYY-MM-DD, "Nov 3, 2026" or "3 Nov 2026" is read as that date. Any other text in a date column, including a
  date with no year ("Nov 3"), is unreadable: left empty and listed, never guessed.
- Duplicates (order changed in Iteration 9): a row identical in every raw cell (same text, same cell type) to an
  earlier row of the same sheet is removed and counted, FIRST, before any other cleaning. A row is never dropped
  because cleaning made it look like another one (two rows whose dates cannot be read both stay).
- Trimming (Iteration 9): leading and trailing spaces are removed from every text cell before anything is matched,
  so "Oat Latte " is "Oat Latte". The cleaning facts count the cells (text_cells_trimmed).
- Money written as text (Iteration 9): "$12.50", "1,234.00", "(4.50)" are read as numbers, but only in a column
  where every filled cell is a number or money like that. The cleaning facts count them per column
  (money_text_read).
- Total rows (Iteration 9): a row the planner names under === TOTAL ROWS === (passed in as totals, each with a
  reason) is left out first; then each row at the bottom of a sheet whose numbers each equal the total of that
  column over the rows above it (not counting total rows) is left out by the rule. Both are listed with the reason
  (total_rows_removed). A total row is never left for a recipe to filter.
- Slash dates (Iteration 8): 04/03/2026 may be day first or month first. It counts toward making a column a date
  column, but it is read only in the order the owner settled (the planner's === DATE ORDER === line, passed in as
  date_order). Until then it is unreadable and listed, and the profile's cleaning facts show examples under
  slash_dates, including any that can be read only one way, so the planner asks. The order is never guessed.
- Merges: sheet_rows(path, sheet, merges) renames each spelling the planner merged ({"Caffe Latte": "Latte"}) in
  every text column. The hub only passes merges that carry a stated reason.
- Derived columns: weekday (Monday to Sunday) and day_type (weekday or weekend) from the first date column.
- The profile lists the distinct values of short text columns (a count per value, never rows), and the workbook
  profile names the values of a same-named column that appear on one sheet only.

This module never writes outside the work folder it is given and never changes the workbook.
"""
import datetime
import math
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from connectors import csv_connector

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "rel": "http://schemas.openxmlformats.org/package/2006/relationships"}
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
DATE_FORMAT_IDS = set(range(14, 23)) | set(range(27, 37)) | set(range(45, 50)) | {50, 57}
CELL_RE = re.compile(r"^([A-Z]+)(\d+)$")
MAX_SERIAL = 2958465                 # 9999-12-31, the last date Excel can show


class WorkbookError(Exception):
    """The file cannot be opened as an .xlsx workbook."""


# ---------------------------------------------------------------- recognize
def recognize(path):
    """An .xlsx file that is a zip holding xl/workbook.xml."""
    path = Path(path)
    if path.suffix.lower() != ".xlsx" or not path.is_file():
        return False
    try:
        with zipfile.ZipFile(path) as z:
            return "xl/workbook.xml" in z.namelist()
    except (OSError, zipfile.BadZipFile):
        return False


def is_old_xls(path):
    return Path(path).suffix.lower() == ".xls"


# ---------------------------------------------------------------- workbook parts
def _xml(z, name):
    try:
        return ET.fromstring(z.read(name))
    except KeyError:
        return None
    except ET.ParseError as e:
        raise WorkbookError(f"{name} is not readable XML ({e})")


def _text(el):
    """All text inside a shared-string or inline-string item (plain <t>, or rich-text runs <r><t>)."""
    if el is None:
        return ""
    return "".join(t.text or "" for t in el.iter(f"{{{NS['m']}}}t"))


def is_date_code(code):
    """A custom number format code that shows a date: y, m or d outside quotes, brackets and escapes."""
    code = re.sub(r'"[^"]*"', "", code or "")          # literal text
    code = re.sub(r"\[[^\]]*\]", "", code)             # colours, conditions, locale
    code = re.sub(r"\\.", "", code)                    # escaped characters
    code = code.split(";")[0].lower()
    return bool(re.search(r"[ymd]", code))


def read_workbook(path):
    """Everything the sheets need: sheet names and parts, shared strings, which styles are dates, date system."""
    try:
        z = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        raise WorkbookError(f"not a readable .xlsx file ({e})")
    with z:
        wb = _xml(z, "xl/workbook.xml")
        if wb is None:
            raise WorkbookError("xl/workbook.xml is missing")
        pr = wb.find("m:workbookPr", NS)
        date1904 = pr is not None and pr.get("date1904", "").lower() in ("1", "true")
        rels = {}
        rel_root = _xml(z, "xl/_rels/workbook.xml.rels")
        if rel_root is not None:
            for r in rel_root.findall("rel:Relationship", NS):
                target = r.get("Target", "")
                target = target.lstrip("/") if target.startswith("/") else "xl/" + target
                rels[r.get("Id")] = target
        sheets = []
        for i, s in enumerate(wb.findall("m:sheets/m:sheet", NS), 1):
            part = rels.get(s.get(R_ID)) or f"xl/worksheets/sheet{i}.xml"
            sheets.append({"name": s.get("name"), "sheet_id": s.get("sheetId"), "part": part})
        shared = []
        sst = _xml(z, "xl/sharedStrings.xml")
        if sst is not None:
            shared = [_text(si) for si in sst.findall("m:si", NS)]
        date_styles = set()
        styles = _xml(z, "xl/styles.xml")
        if styles is not None:
            custom = {int(n.get("numFmtId")): n.get("formatCode", "") for n in styles.findall("m:numFmts/m:numFmt", NS)}
            xfs = styles.find("m:cellXfs", NS)
            for idx, xf in enumerate(xfs.findall("m:xf", NS) if xfs is not None else []):
                fid = int(xf.get("numFmtId", "0"))
                if fid in DATE_FORMAT_IDS or (fid in custom and is_date_code(custom[fid])):
                    date_styles.add(idx)
    return {"date1904": date1904, "sheets": sheets, "shared": shared, "date_styles": date_styles}


def serial_to_date(serial, date1904=False):
    """An Excel serial date as YYYY-MM-DD, or None when it is not a real date."""
    if serial is None or not math.isfinite(serial) or serial < 0 or serial > MAX_SERIAL:
        return None
    days = int(math.floor(serial))
    if date1904:
        return (datetime.date(1904, 1, 1) + datetime.timedelta(days=days)).isoformat()
    if days < 1 or days == 60:                         # 0 is "1900-01-00"; 60 is the fake 1900-02-29
        return None
    base = datetime.date(1899, 12, 31) if days < 60 else datetime.date(1899, 12, 30)
    return (base + datetime.timedelta(days=days)).isoformat()


def _col_index(letters):
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _number_text(v):
    """A number the way the CSV connector expects it: whole numbers without a decimal point."""
    if v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return repr(v)


def _sheet_cells(path, sheet, book):
    """Yield (row number, {column index: (text, kind, has formula)}) for each row in the sheet part. kind is text,
    number, date or bool; an unreadable cell comes back as ('', 'unreadable: <why>', ...)."""
    with zipfile.ZipFile(path) as z:
        try:
            data = z.read(sheet["part"])
        except KeyError:
            raise WorkbookError(f"the sheet part {sheet['part']} is missing")
    root = ET.fromstring(data)
    shared, date_styles, d1904 = book["shared"], book["date_styles"], book["date1904"]
    for row in root.iterfind("m:sheetData/m:row", NS):
        rnum = int(row.get("r", "0") or 0)
        cells = {}
        auto = 0
        for c in row.findall("m:c", NS):
            ref = c.get("r") or ""
            m = CELL_RE.match(ref)
            ci = _col_index(m.group(1)) if m else auto
            if m and not rnum:
                rnum = int(m.group(2))
            auto = ci + 1
            t = c.get("t", "n")
            f = c.find("m:f", NS)
            v = c.find("m:v", NS)
            vtext = v.text if v is not None else None
            formula = f is not None
            if t == "inlineStr":
                cells[ci] = (_text(c.find("m:is", NS)), "text", formula)
                continue
            if vtext is None:
                if formula:
                    cells[ci] = ("", "unreadable: a formula with no saved result in the file", True)
                continue                                   # an empty, styled cell
            if t == "s":
                try:
                    cells[ci] = (shared[int(vtext)], "text", formula)
                except (ValueError, IndexError):
                    cells[ci] = ("", "unreadable: a shared-string index that is not in the file", formula)
            elif t == "str":
                cells[ci] = (vtext, "text", formula)
            elif t == "b":
                cells[ci] = ("TRUE" if vtext.strip() in ("1", "true") else "FALSE", "bool", formula)
            elif t == "e":
                cells[ci] = ("", f"unreadable: an error value ({vtext})", formula)
            else:
                try:
                    num = float(vtext)
                except ValueError:
                    cells[ci] = ("", f"unreadable: '{vtext}' is not a number", formula)
                    continue
                style = int(c.get("s", "0") or 0)
                if style in date_styles:
                    d = serial_to_date(num, d1904)
                    cells[ci] = (d, "date", formula) if d else ("", f"unreadable: date serial {vtext} is not a real date", formula)
                else:
                    cells[ci] = (_number_text(num), "number", formula)
        yield rnum, cells


def _cell_name(ci, rnum):
    letters = ""
    ci += 1
    while ci:
        ci, rem = divmod(ci - 1, 26)
        letters = chr(65 + rem) + letters
    return f"{letters}{rnum}"


def scan_sheet(path, sheet, book):
    """Read one sheet once. Returns (row number of the first non-empty row, its cells, the data rows below it).
    A blank row has no cells (Excel usually leaves it out of the file altogether)."""
    first_rnum, header_cells, rows = None, None, []
    for rnum, cells in _sheet_cells(path, sheet, book):
        if all(txt == "" and not kind.startswith("unreadable") for txt, kind, _ in cells.values()):
            continue
        if header_cells is None:
            first_rnum, header_cells = rnum, cells
            continue
        rows.append((rnum, cells))
    return first_rnum, header_cells, rows


MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"), 1)}
TEXT_DATE_FORMATS = ('YYYY-MM-DD', '"Nov 3, 2026"', '"3 Nov 2026"')
FULL_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december")


def _month(word):
    """The month number of a three-letter or full English month name, or None."""
    w = word.lower()
    if w in MONTHS:
        return MONTHS[w]
    return FULL_MONTHS.index(w) + 1 if w in FULL_MONTHS else (9 if w == "sept" else None)


WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
DISTINCT_MAX, DISTINCT_LEN = 40, 60     # a text column gets a distinct-value list up to 40 values of up to 60 chars


def parse_text_date(text):
    """A text date as YYYY-MM-DD, or None. Only YYYY-MM-DD, 'Nov 3, 2026' and '3 Nov 2026' (full month names too).
    No year means no date: it is never guessed."""
    t = " ".join(text.strip().split())
    try:
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", t)
        if m:
            return datetime.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        m = re.fullmatch(r"([A-Za-z]+)\.? (\d{1,2}), ?(\d{4})", t) or re.fullmatch(r"([A-Za-z]+)\.? (\d{1,2}) (\d{4})", t)
        if m and _month(m[1]):
            return datetime.date(int(m[3]), _month(m[1]), int(m[2])).isoformat()
        m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]+)\.?,? (\d{4})", t)
        if m and _month(m[2]):
            return datetime.date(int(m[3]), _month(m[2]), int(m[1])).isoformat()
    except ValueError:
        return None
    return None


SLASH_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
DATE_ORDERS = ("day first", "month first")


def slash_readings(text):
    """A slash date (04/03/2026) read both ways: {"day first": date or None, "month first": date or None}, or None
    when the text is not a slash date."""
    m = SLASH_RE.fullmatch(" ".join(text.strip().split()))
    if not m:
        return None
    a, b, y = int(m[1]), int(m[2]), int(m[3])
    out = {}
    for order, (d, mo) in (("day first", (a, b)), ("month first", (b, a))):
        try:
            out[order] = datetime.date(y, mo, d).isoformat()
        except ValueError:
            out[order] = None
    return out if any(out.values()) else None


MONEY_RE = re.compile(r"^\(?-?[$\u20ac\u00a3]?\s?-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?\)?$")


def money_value(txt):
    """'$12.50', '1,234.00', '-$3', '(4.50)' as a number, or None. A plain number counts too."""
    s = txt.strip()
    if not s or not MONEY_RE.match(s):
        return None
    neg = s.startswith("(") and s.endswith(")") or "-" in s
    s = re.sub(r"[()$\u20ac\u00a3,\s-]", "", s)
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def clean_rows(header, rows, merges=None, date_order=None, totals=None):
    """The messy-data rules over one sheet, in this order (Iteration 9):
    1. exact duplicate rows are removed, judged on the raw cells (same text and same cell type in every column),
       before any other cleaning, so a row is dropped only when it is identical in the file;
    2. text cells are trimmed (leading and trailing spaces);
    3. money written as text ($12.50, 1,234.00) is read as a number, only in a column that is otherwise numeric;
    4. total rows are left out: first every row the plan names under TOTAL ROWS (totals: [(column, value, reason)],
       for subtotals in the middle of a sheet), then each row at the bottom whose numbers each equal the total of that
       column over the rows above it that are not total rows themselves;
    5. text dates are read (counted over every row of the file, copies included), merges applied, and weekday and
       day_type added.
    rows: [(row number, {column index: (text, kind, formula)})]. Returns (table: header + rows of strings, facts,
    unreadable cells)."""
    width = len(header)
    merges = merges or {}
    raw_seen, keep_rnums, dup_rows = {}, set(), []
    for rnum, cells in rows:
        key = tuple(cells.get(ci, ("", "", False))[:2] for ci in range(width))
        if key in raw_seen:
            dup_rows.append({"row": rnum, "copy_of_row": raw_seen[key]})
            continue
        raw_seen[key] = rnum
        keep_rnums.add(rnum)
    date_cols = []
    for ci in range(width):
        filled = [cells[ci] for _, cells in rows if ci in cells and cells[ci][0] != ""]
        real = sum(1 for _, kind, _ in filled if kind == "date")
        texty = sum(1 for txt, kind, _ in filled if kind == "text" and (parse_text_date(txt) or slash_readings(txt)))
        if filled and real + texty >= 0.8 * len(filled) and (real or texty):
            date_cols.append(ci)
    parsed, unreadable, out = 0, [], []
    slash = {}                                     # column -> what the planner needs to ask about slash dates
    trimmed = 0
    for rnum, cells in rows:
        vals = []
        for ci in range(width):
            txt, kind, _ = cells.get(ci, ("", "", False))
            if kind == "text" and txt != txt.strip():
                trimmed += rnum in keep_rnums
                txt = txt.strip()
            if ci in date_cols and txt != "" and kind != "date":
                d = parse_text_date(txt) if kind == "text" else None
                both = slash_readings(txt) if kind == "text" and not d else None
                if both:
                    s = slash.setdefault(header[ci], {"column": header[ci], "count": 0, "examples": [],
                                                      "only_day_first": [], "only_month_first": []})
                    s["count"] += 1
                    if len(s["examples"]) < 5:
                        s["examples"].append(txt)
                    for order, other in (("day first", "month first"), ("month first", "day first")):
                        key = "only_" + order.replace(" ", "_")
                        if both[order] and not both[other] and len(s[key]) < 5:
                            s[key].append(txt)
                    d = both.get(date_order) if date_order in DATE_ORDERS else None
                if d:
                    parsed += 1
                    txt = d
                else:
                    why = (f"'{txt}' is a slash date, and whether it is day first or month first is not settled, so "
                           "it was not read (the order is never guessed)" if both and date_order not in DATE_ORDERS else
                           f"'{txt}' is not a real date when read {date_order}" if both else
                           f"'{txt}' in a date column is not a date Distill can read (it reads "
                           f"{', '.join(TEXT_DATE_FORMATS)}, and DD/MM/YYYY or MM/DD/YYYY once the order is known; "
                           "a date with no year is never guessed)")
                    unreadable.append({"cell": _cell_name(ci, rnum), "column": header[ci], "why": why, "date": True})
                    txt = ""
            vals.append(txt)
        out.append((rnum, vals))
    # 3. money written as text, in an otherwise numeric column
    money = {}
    for ci in range(width):
        if ci in date_cols:
            continue
        filled = [(vals[ci], rows[i][1].get(ci, ("", "", False))[1]) for i, (_, vals) in enumerate(out) if vals[ci] != ""]
        if not filled or not all(k == "number" or money_value(v) is not None for v, k in filled):
            continue
        if not any(k == "text" and _to_float(v) is None for v, k in filled):
            continue                               # plain numbers typed as text are already read as numbers
        for i, (_, vals) in enumerate(out):
            v, k = vals[ci], rows[i][1].get(ci, ("", "", False))[1]
            if v != "" and k == "text" and _to_float(v) is None:
                vals[ci] = _number_text(money_value(v))
                if out[i][0] in keep_rnums:
                    money[header[ci]] = money.get(header[ci], 0) + 1
    # 4. total rows: first any the plan names (subtotals in the middle of a sheet), then, by the rule, bottom rows
    #    whose numbers are the totals of the rows above them that are not totals themselves
    total_rows, gone = [], set()
    for col, value, reason in (totals or []):
        if col in header:
            ci = header.index(col)
            for rnum, vals in out:
                if vals[ci] == value and rnum not in gone:
                    gone.add(rnum)
                    if rnum in keep_rnums:
                        total_rows.append({"row": rnum, "why": f"the plan names it as a total row ({col} = {value}) "
                                                               f"because {reason}"})
    numeric = [ci for ci in range(width) if ci not in date_cols and
               any(v[ci] != "" for _, v in out) and all(_to_float(v[ci]) is not None for _, v in out if v[ci] != "")]
    rest = [(rnum, vals) for rnum, vals in out if rnum not in gone]
    i = len(rest) - 1
    while i >= 2 and numeric:
        filled = [ci for ci in numeric if rest[i][1][ci] != ""]
        sums = {ci: math.fsum(_to_float(v[ci]) for _, v in rest[:i] if v[ci] != "") for ci in filled}
        if not filled or any(abs(_to_float(rest[i][1][ci]) - sums[ci]) > 0.005 for ci in filled):
            break
        gone.add(rest[i][0])
        if rest[i][0] in keep_rnums:
            total_rows.append({"row": rest[i][0], "why": "its numbers are the totals of the rows above it (" +
                               ", ".join(f"{header[ci]} {rest[i][1][ci]}" for ci in filled) + ")"})
        i -= 1
    kept = [vals for rnum, vals in out if rnum in keep_rnums and rnum not in gone]
    merged = {}
    if merges:
        text_cols = [ci for ci in range(width) if ci not in date_cols]
        for vals in kept:
            for ci in text_cols:
                to = merges.get(vals[ci])
                if to is not None and to != vals[ci]:
                    merged[vals[ci]] = merged.get(vals[ci], 0) + 1
                    vals[ci] = to
    derived = []
    if date_cols and "weekday" not in header and "day_type" not in header:
        dc = date_cols[0]
        derived = ["weekday", "day_type"]
        for vals in kept:
            if DATE_RE_ISO.match(vals[dc]):
                wd = datetime.date.fromisoformat(vals[dc]).weekday()
                vals += [WEEKDAYS[wd], "weekend" if wd >= 5 else "weekday"]
            else:
                vals += ["", ""]
    facts = {"rows_in_file": len(rows), "duplicate_rows_removed": len(dup_rows),
             "duplicate_rows": dup_rows[:20], "rows_after_cleaning": len(kept),
             "date_columns": [header[ci] for ci in date_cols], "text_dates_parsed": parsed,
             "text_dates_unreadable": len(unreadable), "derived_columns": derived,
             "text_cells_trimmed": trimmed, "total_rows_removed": total_rows}
    if money:
        facts["money_text_read"] = money
    if merges:
        facts["merged_rows"] = merged
    if slash:
        facts["slash_dates"] = list(slash.values())
        facts["date_order"] = date_order if date_order in DATE_ORDERS else "not settled: ask the owner"
    return [list(header) + derived] + kept, facts, unreadable


DATE_RE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _to_float(s):
    try:
        v = float(s)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def distinct_values(table, prof):
    """{column: [{"value": v, "rows": n}]} for short text columns: counts per value, never rows."""
    header, out = table[0], {}
    for i, col in enumerate(prof["columns"]):
        if col["type"] != "text":
            continue
        counts = {}
        for row in table[1:]:
            v = row[i] if i < len(row) else ""
            if v != "":
                counts[v] = counts.get(v, 0) + 1
                if len(counts) > DISTINCT_MAX:
                    break
        if len(counts) <= DISTINCT_MAX and all(len(v) <= DISTINCT_LEN for v in counts):
            out[header[i]] = [{"value": v, "rows": n} for v, n in sorted(counts.items())]
    return out


def unmatched(sheet_profiles):
    """Values of a same-named text column found on one usable sheet only, from the distinct-value lists."""
    out, usable = [], [p for p in sheet_profiles if p.get("usable") and p.get("distinct_values")]
    names = sorted({c for p in usable for c in p["distinct_values"]})
    for col in names:
        having = [p for p in usable if col in p["distinct_values"]]
        if len(having) < 2:
            continue
        sets = {p["sheet"]: {d["value"] for d in p["distinct_values"][col]} for p in having}
        only = {sh: sorted(v - set().union(*(o for s2, o in sets.items() if s2 != sh))) for sh, v in sets.items()}
        if any(only.values()):
            out.append({"column": col, "sheets": list(sets), "only_on": {k: v for k, v in only.items() if v}})
    return out


def profile_sheet(path, sheet, book, merges=None, date_order=None, totals=None):
    """One sheet's profile, or an unusable entry with a plain reason. Returns (profile dict, header, rows)."""
    name = sheet["name"]
    try:
        first_rnum, header_cells, rows = scan_sheet(path, sheet, book)
    except (WorkbookError, ET.ParseError) as e:
        return {"sheet": name, "usable": False, "reason": f"The sheet could not be read: {e}."}, None, None
    if header_cells is None:
        return {"sheet": name, "usable": False, "reason": "The sheet is empty: it has no rows at all."}, None, None
    if first_rnum != 1:
        return {"sheet": name, "usable": False,
                "reason": f"The first row is blank (the sheet starts at row {first_rnum}), so there is no header row "
                          "naming the columns. Put the column names in row 1."}, None, None
    width = max(header_cells) + 1
    header = []
    for ci in range(width):
        txt, kind, _ = header_cells.get(ci, ("", "text", False))
        if kind != "text" or txt.strip() == "":
            what = ("is empty" if txt.strip() == "" and not kind.startswith("unreadable") else
                    f"holds a {kind.split(':')[0]} ({txt or 'no value'}), not a column name")
            return {"sheet": name, "usable": False,
                    "reason": f"The first row (row {first_rnum}) is not a header row: cell {_cell_name(ci, first_rnum)} "
                              f"{what}. Every column needs a text name in the first row."}, None, None
        header.append(txt.strip())
    dups = sorted({h for h in header if header.count(h) > 1})
    if dups:
        return {"sheet": name, "usable": False,
                "reason": f"Two columns share the same name ({', '.join(dups)}), so a recipe could not tell them apart."}, None, None
    if not rows:
        return {"sheet": name, "usable": False,
                "reason": "The sheet has a header row but no data rows under it."}, None, None
    unreadable, formula_cols = [], {}
    for rnum, cells in rows:
        for ci, (txt, kind, formula) in cells.items():
            if ci >= width:
                continue
            if formula:
                formula_cols[header[ci]] = formula_cols.get(header[ci], 0) + 1
            if kind.startswith("unreadable"):
                unreadable.append({"cell": _cell_name(ci, rnum), "column": header[ci], "why": kind.split(": ", 1)[1]})
    table, facts, bad_dates = clean_rows(header, rows, merges, date_order, totals)
    unreadable += bad_dates
    prof = csv_connector.profile_rows(iter(table), f"{Path(path).name}, sheet {name}")
    prof.update({"sheet": name, "usable": True})
    prof["note"] = ("Computed by the Distill hub in plain Python from the .xlsx file. Sample rows are the first 10 data "
                    "rows. Dates are YYYY-MM-DD. Formula cells hold the result saved in the file; no formula was "
                    "evaluated.")
    if formula_cols:
        prof["formula_columns"] = [{"column": k, "formula_cells": v,
                                    "values": "the cached results saved in the file"} for k, v in formula_cols.items()]
    prof["unreadable_cells"] = unreadable[:50]
    prof["unreadable_cell_count"] = len(unreadable)
    prof.pop("rows_with_wrong_column_count", None)
    prof["cleaning"] = facts
    prof["distinct_values"] = distinct_values(table, prof)
    prof["note"] += (" Cleaned before profiling: exact duplicate rows removed (row_count is after that), text dates "
                     "read as YYYY-MM-DD where possible" + (", and the columns weekday and day_type added from the date"
                                                            if facts["derived_columns"] else "") +
                     ". distinct_values gives a count per value for short text columns, not rows.")
    return prof, table[0], table


def profile(path, work_dir):
    """Profile every sheet and write work_dir/profile-<name>.json. Returns (workbook profile, profile path)."""
    path = Path(path)
    book = read_workbook(path)
    sheets = [profile_sheet(path, s, book)[0] for s in book["sheets"]]
    prof = {"file": path.name, "kind": "xlsx", "date_system": "1904" if book["date1904"] else "1900",
            "sheets": sheets, "only_on_one_sheet": unmatched(sheets),
            "note": "One profile per sheet, written by the Distill hub in plain Python. A sheet marked usable false "
                    "cannot be used, for the reason given."}
    out = Path(work_dir) / f"profile-{path.stem}.json"
    csv_connector._write(out, prof, work_dir)
    return prof, out


def cleaning_report(path, merges=None, date_order=None, totals=None):
    """Iteration 6: what cleaning did to every usable sheet with these merges applied, and the values still on one
    sheet only afterwards. For work/results/data_cleaning.json."""
    book = read_workbook(path)
    sheets = []
    for s in book["sheets"]:
        prof = profile_sheet(path, s, book, merges, date_order, totals)[0]
        if prof.get("usable"):
            sheets.append(prof)
    return {"sheets": [{"sheet": p["sheet"], **{k: v for k, v in p["cleaning"].items()},
                        "missing_values": {c["name"]: c["missing"] for c in p["columns"] if c["missing"]},
                        "unreadable_dates": [{k: v for k, v in u.items() if k != "date"} for u in p["unreadable_cells"]
                                             if u.get("date")]}
                       for p in sheets],
            "only_on_one_sheet": unmatched(sheets)}


def sheet_rows(path, sheet_name, merges=None, date_order=None, totals=None):
    """A function returning the sheet's cleaned rows as strings (header first), for csv_connector.run_recipe."""
    def rows():
        book = read_workbook(path)
        sheet = next((s for s in book["sheets"] if s["name"] == sheet_name), None)
        if sheet is None:
            raise csv_connector.RecipeError(f"there is no sheet named '{sheet_name}'")
        prof, header, table = profile_sheet(path, sheet, book, merges, date_order, totals)
        if not prof.get("usable"):
            raise csv_connector.RecipeError(f"sheet '{sheet_name}' is unusable: {prof['reason']}")
        return iter(table)
    return rows
