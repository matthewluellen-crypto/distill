#!/usr/bin/env python3
"""Independent check for the big-CSV tests (Iteration 3 step 5, Iteration 4 step 1).
Shares no code with the hub or the connector.

    python3 tests/check_bigcsv.py <csv path> <dashboard.html>

1. Recomputes from the CSV, with exact decimal arithmetic, every figure the recipe list could plausibly produce:
   - whole file: row count, sum, average, median, min, max of units, price and revenue (units x price);
     distinct counts of every column; first and last date
   - grouped by product, category, region and month (YYYY-MM): row count, sum, average and median of units,
     price and revenue, and each group's share of the units and revenue totals (as 0 to 1 and as a percentage)
   - grouped by product and month together: row count, units and revenue, and each month's share of that
     product's own units and revenue
2. Pulls every number shown on the page (visible text, with scripts and styles removed) and looks each one up in
   that set, allowing for the rounding shown on the page. A number with % is only matched against shares.
3. Prints each match with the figure it matched. A match is marked "weak" when none of the figure's labels
   (for example the product name or the month) appear near the number on the page, since with thousands of
   figures a small number can match by coincidence. Unmatched numbers are listed with their surrounding text.
"""
import csv
import html
import re
import sys
from collections import defaultdict
from decimal import Decimal

COLS = ("units", "price", "revenue")
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["month"] = r["date"][:7]
        r["revenue"] = str(Decimal(r["units"]) * Decimal(r["price"]))
    return rows


def median(vals):
    vals = sorted(vals)
    n = len(vals)
    return vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2


def stats(rs):
    out = {"count": Decimal(len(rs))}
    for col in COLS:
        vals = [Decimal(r[col]) for r in rs if r[col].strip() != ""]
        if vals:
            out[f"sum {col}"] = sum(vals)
            out[f"average {col}"] = sum(vals) / len(vals)
            out[f"median {col}"] = median(vals)
            out[f"min {col}"] = min(vals)
            out[f"max {col}"] = max(vals)
    return out


def figures(rows):
    """Returns (figs, labels): figs maps a figure name to an exact Decimal; labels maps a name to the words that
    identify it on a page (empty for whole-file figures)."""
    figs, labels = {}, {}

    def add(name, value, label=()):
        figs[name] = value
        labels[name] = tuple(label)

    for k, v in stats(rows).items():
        add(f"file {k}", v)
    for col in ("date", "product", "category", "units", "price", "region", "month"):
        add(f"distinct {col}", Decimal(len({r[col] for r in rows if r[col] != ""})))
    totals = {c: sum(Decimal(r[c]) for r in rows) for c in ("units", "revenue")}
    for key in ("product", "category", "region", "month"):
        groups = defaultdict(list)
        for r in rows:
            groups[r[key] or "(missing)"].append(r)
        add(f"number of {key} groups", Decimal(len(groups)))
        for g, rs in groups.items():
            label = [g] + ([MONTHS[int(g[5:7]) - 1]] if key == "month" and g != "(missing)" else [])
            for k, v in stats(rs).items():
                add(f"{k} {key}={g}", v, label)
            for c in ("units", "revenue"):
                share = sum(Decimal(r[c]) for r in rs) / totals[c]
                add(f"share {c} {key}={g}", share, label)
                add(f"share% {c} {key}={g}", share * 100, label)
    pm = defaultdict(list)
    for r in rows:
        pm[(r["product"], r["month"])].append(r)
    product_total = {c: defaultdict(Decimal) for c in ("units", "revenue")}
    for r in rows:
        for c in ("units", "revenue"):
            product_total[c][r["product"]] += Decimal(r[c])
    for (p, m), rs in pm.items():
        label = [p, m, MONTHS[int(m[5:7]) - 1]]
        add(f"count product={p} month={m}", Decimal(len(rs)), label)
        for c in ("units", "revenue"):
            total = sum(Decimal(r[c]) for r in rs)
            add(f"sum {c} product={p} month={m}", total, label)
            # a month's share of that product's own total (filter(product) | group_by(month(date)) | share)
            add(f"share-within-product {c} product={p} month={m}", total / product_total[c][p], label)
            add(f"share%-within-product {c} product={p} month={m}", total / product_total[c][p] * 100, label)
    return figs, labels


NUM = re.compile(r"(?<![\w.])-?\$?\d{1,3}(?:,\d{3})+(?:\.\d+)?%?|(?<![\w.])-?\$?\d+(?:\.\d+)?%?")
DATE_OR_MONTH = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?\b")


def visible_text(page):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\s+", " ", t)


def match(token, figs):
    pct = token.endswith("%")
    raw = token.replace("$", "").replace(",", "").replace("%", "")
    shown = Decimal(raw)
    places = len(raw.split(".")[1]) if "." in raw else 0
    half = Decimal(1).scaleb(-places) / 2 + Decimal("1e-9")
    return [n for n, v in figs.items() if (n.startswith("share%") if pct else not n.startswith("share%"))
            and abs(v - shown) <= half]


def blank_dates(text):
    """Replace dates and months with # of the same length, so numbers inside them are not scanned but every
    position still lines up with the original text (whose context keeps the month labels)."""
    return DATE_OR_MONTH.sub(lambda m: "#" * len(m.group(0)), text)


def check(csv_path, page_path):
    rows = load(csv_path)
    figs, labels = figures(rows)
    print(f"Independent figures from {csv_path}: {len(rows):,} rows, {len(figs):,} figures. Total units "
          f"{figs['file sum units']}, total revenue {figs['file sum revenue']}, "
          f"median price {figs['file median price']}, distinct products {figs['distinct product']}")
    text = visible_text(open(page_path, encoding="utf-8").read())
    shown_dates = DATE_OR_MONTH.findall(text)
    real = {r["date"] for r in rows} | {r["month"] for r in rows}
    bad_dates = sorted(set(d for d in shown_dates if d not in real))
    scan = blank_dates(text)
    strong, weak, unmatched = [], [], []
    for m in NUM.finditer(scan):
        tok = m.group(0)
        ctx = text[max(0, m.start() - 70): m.end() + 40]
        if re.fullmatch(r"20\d\d", tok) and re.search(rf"(?:{'|'.join(MONTHS)})\w*\.? {tok}", ctx):
            continue                                   # the year in a month label such as "Jan 2026"
        hits = match(tok, figs)
        if not hits:
            unmatched.append((tok, ctx))
            continue
        near = [h for h in hits if not labels[h] or any(lbl in ctx for lbl in labels[h])]
        (strong if near else weak).append((tok, (near or hits)[0], len(hits), ctx))
    print(f"\n{len(strong)} numbers match a figure whose label is next to them on the page:")
    for tok, name, n, _ in strong:
        print(f"  OK    {tok:>16}  = {name}" + (f"  (+{n - 1} other)" if n > 1 else ""))
    print(f"\n{len(weak)} numbers match only a figure whose label is not nearby (weak, check by hand):")
    for tok, name, n, ctx in weak:
        print(f"  WEAK  {tok:>16}  = {name} (+{n - 1} other)  ...{ctx}...")
    print(f"\n{len(unmatched)} numbers match no independent figure:")
    for tok, ctx in unmatched:
        print(f"  ??    {tok:>16}  ...{ctx}...")
    print(f"\nDates and months shown: {len(shown_dates)}, not present in the CSV: {bad_dates or 'none'}")
    return figs


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2])
