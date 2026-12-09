#!/usr/bin/env python3
"""Build test .xlsx workbooks by hand: a zip of XML files, standard library only (Iteration 5).

    python3 tests/build_test_xlsx.py step2 <out.xlsx>   two sheets: Sales (real Excel dates) and Costs (a formula column)
    python3 tests/build_test_xlsx.py shop  <out.xlsx>   the coffee shop workbook for projects/demo-excel-shop
    python3 tests/build_test_xlsx.py edge  <out.xlsx>   the connector's edge cases (see EDGE below)
    python3 tests/build_test_xlsx.py edge1904 <out.xlsx>  one sheet in the 1904 date system

Dates are stored as Excel serial numbers with a date number format, the way Excel saves them. Formula cells hold the
formula text in <f> and a cached result in <v>, the way Excel saves them after a recalculation. Strings go in the
shared string table, except cells marked Inline.
"""
import datetime
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

# Styles (cellXfs index): 0 general, 1 built-in date format 14, 2 custom date format "yyyy-mm-dd",
# 3 built-in "0.00" (a number, not a date), 4 custom "#,##0.00 \"d\"" (has a d, but only inside quotes: not a date)
STYLE_DATE14, STYLE_DATE_CUSTOM, STYLE_MONEY, STYLE_QUOTED_D = 1, 2, 3, 4


class Date:
    def __init__(self, d, style=STYLE_DATE14, date1904=False):
        self.d, self.style, self.date1904 = d, style, date1904

    def serial(self):
        if self.date1904:
            return (self.d - datetime.date(1904, 1, 1)).days
        days = (self.d - datetime.date(1899, 12, 30)).days        # right for every date from 1900-03-01
        if self.d < datetime.date(1900, 3, 1):
            days -= 1
        return days


class Serial:                     # a raw date serial (for the fake 1900-02-29, serial 60)
    def __init__(self, n, style=STYLE_DATE14):
        self.n, self.style = n, style


class Formula:
    def __init__(self, text, cached, style=0):
        self.text, self.cached, self.style = text, cached, style


class Money:
    def __init__(self, v):
        self.v = v


class Inline:
    def __init__(self, text):
        self.text = text


class Bool:
    def __init__(self, v):
        self.v = v


class Error:
    def __init__(self, code):
        self.code = code


def col_letters(i):
    s, i = "", i + 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def num(v):
    f = float(v)
    return str(int(f)) if f.is_integer() else repr(f)


def sheet_xml(rows, strings, first_row=1):
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    for ri, row in enumerate(rows):
        r = ri + first_row
        cells = []
        for ci, v in enumerate(row):
            ref = f"{col_letters(ci)}{r}"
            if v is None:
                continue
            if isinstance(v, str):
                if v not in strings:
                    strings.append(v)
                cells.append(f'<c r="{ref}" t="s"><v>{strings.index(v)}</v></c>')
            elif isinstance(v, Inline):
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(v.text)}</t></is></c>')
            elif isinstance(v, Bool):
                cells.append(f'<c r="{ref}" t="b"><v>{1 if v.v else 0}</v></c>')
            elif isinstance(v, Error):
                cells.append(f'<c r="{ref}" t="e"><v>{escape(v.code)}</v></c>')
            elif isinstance(v, Date):
                cells.append(f'<c r="{ref}" s="{v.style}"><v>{v.serial()}</v></c>')
            elif isinstance(v, Serial):
                cells.append(f'<c r="{ref}" s="{v.style}"><v>{v.n}</v></c>')
            elif isinstance(v, Money):
                cells.append(f'<c r="{ref}" s="{STYLE_MONEY}"><v>{num(v.v)}</v></c>')
            elif isinstance(v, Formula):
                if v.cached is None:
                    cells.append(f'<c r="{ref}" s="{v.style}"><f>{escape(v.text)}</f></c>')
                elif isinstance(v.cached, str):
                    cells.append(f'<c r="{ref}" t="str"><f>{escape(v.text)}</f><v>{escape(v.cached)}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" s="{v.style}"><f>{escape(v.text)}</f><v>{num(v.cached)}</v></c>')
            else:
                cells.append(f'<c r="{ref}"><v>{num(v)}</v></c>')
        out.append(f'<row r="{r}">' + "".join(cells) + "</row>")
    out.append("</sheetData></worksheet>")
    return "".join(out)


STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="2"><numFmt numFmtId="164" formatCode="yyyy\\-mm\\-dd"/><numFmt numFmtId="165" formatCode="#,##0.00 &quot;d&quot;"/></numFmts>
<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="1"><fill><patternFill patternType="none"/></fill></fills>
<borders count="1"><border/></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="14" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="2" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
</cellXfs>
</styleSheet>"""


def write_xlsx(path, sheets, date1904=False, first_rows=None):
    """sheets: [(name, rows)]. first_rows: {sheet name: first row number} to leave blank rows on top."""
    strings = []
    parts = {f"xl/worksheets/sheet{i}.xml": sheet_xml(rows, strings, (first_rows or {}).get(name, 1))
             for i, (name, rows) in enumerate(sheets, 1)}
    ct = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
          '<Default Extension="xml" ContentType="application/xml"/>',
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
          '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>']
    ct += [f'<Override PartName="/{p}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
           for p in parts]
    ct.append("</Types>")
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    wb = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
          '<workbookPr date1904="1"/><sheets>' if date1904 else '<workbookPr/><sheets>']
    wb += [f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>' for i, (name, _) in enumerate(sheets, 1)]
    wb.append("</sheets></workbook>")
    n = len(sheets)
    wrels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
    wrels += [f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
              for i in range(1, n + 1)]
    wrels += [f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
              f'<Relationship Id="rId{n + 2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>',
              "</Relationships>"]
    sst = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
           f'count="{len(strings)}" uniqueCount="{len(strings)}">' + "".join(f"<si><t>{escape(s)}</t></si>" for s in strings) + "</sst>")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fixed = (2026, 12, 8, 0, 0, 0)                 # a fixed zip timestamp, so the same build gives the same bytes
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in [("[Content_Types].xml", "".join(ct)), ("_rels/.rels", rels), ("xl/workbook.xml", "".join(wb)),
                           ("xl/_rels/workbook.xml.rels", "".join(wrels)), ("xl/styles.xml", STYLES),
                           ("xl/sharedStrings.xml", sst)] + list(parts.items()):
            z.writestr(zipfile.ZipInfo(name, fixed), data)
    return path


D = datetime.date


def step2():
    """Sales: date, product, units, price, 15 rows in Nov and Dec 2026. Costs: product, cost_per_unit, units
    (units bought from the supplier), total_cost (a formula, =B*C, with the cached result)."""
    sales = [
        (D(2026, 11, 3), "Notebook", 12, 3.50), (D(2026, 11, 5), "Pen", 40, 1.25), (D(2026, 11, 9), "Stapler", 3, 8.99),
        (D(2026, 11, 12), "Notebook", 7, 3.50), (D(2026, 11, 18), "Pen", 25, 1.25), (D(2026, 11, 21), "Folder", 10, 2.10),
        (D(2026, 11, 27), "Notebook", 9, 3.75), (D(2026, 12, 1), "Pen", 33, 1.25), (D(2026, 12, 2), "Stapler", 2, 8.99),
        (D(2026, 12, 4), "Folder", 14, 2.10), (D(2026, 12, 7), "Notebook", 11, 3.75), (D(2026, 12, 9), "Pen", 18, 1.40),
        (D(2026, 12, 11), "Folder", 6, 2.25), (D(2026, 12, 15), "Stapler", 5, 9.49), (D(2026, 12, 19), "Notebook", 4, 3.75),
    ]
    rows = [["date", "product", "units", "price"]]
    for i, (d, p, u, pr) in enumerate(sales):
        rows.append([Date(d, STYLE_DATE14 if i % 2 == 0 else STYLE_DATE_CUSTOM), p, u, Money(pr)])
    costs = [("Notebook", 1.80, 60), ("Pen", 0.45, 150), ("Stapler", 4.20, 12), ("Folder", 0.95, 40)]
    crows = [["product", "cost_per_unit", "units", "total_cost"]]
    for i, (p, c, u) in enumerate(costs, 2):
        crows.append([p, Money(c), u, Formula(f"B{i}*C{i}", round(c * u, 2), STYLE_MONEY)])
    return [("Sales", rows), ("Costs", crows)]


def shop():
    """A coffee shop, Nov and Dec 2026. Sales: one row per product per sale day (date, product, units, price).
    Costs: product, cost_per_unit, units (bought from suppliers), total_cost (=B*C, cached)."""
    prices = {"Latte": 4.75, "Cappuccino": 4.50, "Drip Coffee": 2.75, "Cold Brew": 4.25, "Croissant": 3.50,
              "Blueberry Muffin": 3.25}
    days = [D(2026, 11, d) for d in (6, 13, 20, 27)] + [D(2026, 12, d) for d in (4, 11, 18)]
    base = {"Latte": 38, "Cappuccino": 22, "Drip Coffee": 41, "Cold Brew": 15, "Croissant": 19, "Blueberry Muffin": 12}
    rows = [["date", "product", "units", "price"]]
    for di, d in enumerate(days):
        for pi, (p, pr) in enumerate(prices.items()):
            u = base[p] + (di * 3 + pi * 5) % 9 - 4 + (6 if d.month == 12 and p in ("Latte", "Cappuccino") else 0)
            if p == "Cold Brew" and d.month == 12:
                u -= 5
            price = pr + (0.25 if d.month == 12 and p in ("Latte", "Cappuccino") else 0)
            rows.append([Date(d, STYLE_DATE14 if (di + pi) % 3 else STYLE_DATE_CUSTOM), p, u, Money(price)])
    costs = [("Latte", 1.35, 330), ("Cappuccino", 1.20, 200), ("Drip Coffee", 0.55, 300), ("Cold Brew", 0.95, 110),
             ("Croissant", 1.40, 140), ("Blueberry Muffin", 1.10, 90)]
    crows = [["product", "cost_per_unit", "units", "total_cost"]]
    for i, (p, c, u) in enumerate(costs, 2):
        crows.append([p, Money(c), u, Formula(f"B{i}*C{i}", round(c * u, 2), STYLE_MONEY)])
    return [("Sales", rows), ("Costs", crows)]


def edge():
    """Every cell rule the connector has, in one workbook."""
    good = [["date", "label", "amount", "flag", "calc", "note"],
            [Date(D(1900, 1, 1)), "first day", 1, Bool(True), Formula("C2*2", 2), Inline("inline text")],
            [Date(D(1900, 2, 28)), "day 59", 2.5, Bool(False), Formula("C3*2", None), "shared"],
            [Serial(60), "fake leap day", 3, Bool(True), Formula("C4*2", 6), "x"],
            [Date(D(1900, 3, 1)), "day 61", Money(4.0), Error("#DIV/0!"), Formula('"text"&C5', "text4"), "y"],
            [Date(D(2026, 12, 8), STYLE_DATE_CUSTOM), "custom format", 5, Bool(False), Formula("C6*2", 10), "z"],
            [Serial(46364.75), "date with a time", 6, Bool(True), Formula("C7*2", 12), "w"]]
    quoted = [["value"], [Serial(5, STYLE_QUOTED_D)], [Serial(6, STYLE_QUOTED_D)]]
    numbers_head = [[2026, "b"], [1, "x"]]
    only_header = [["a", "b"]]
    blank_first = [["a", "b"], [1, 2]]
    return [("Good", good), ("QuotedD", quoted), ("NumberHeader", numbers_head), ("OnlyHeader", only_header),
            ("BlankFirst", blank_first), ("Empty", [])], {"BlankFirst": 3}


def edge1904():
    return [("Dates", [["d"], [Date(D(1904, 1, 1), date1904=True)], [Date(D(2026, 12, 8), date1904=True)]])]


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("step2", "shop", "edge", "edge1904"):
        sys.exit(__doc__)
    which, out = sys.argv[1], sys.argv[2]
    if which == "edge":
        sh, first = edge()
        write_xlsx(out, sh, first_rows=first)
    elif which == "edge1904":
        write_xlsx(out, edge1904(), date1904=True)
    else:
        write_xlsx(out, {"step2": step2, "shop": shop}[which]())
    print(f"wrote {out}")
