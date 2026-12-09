#!/usr/bin/env python3
"""Build the second messy workbook (Iteration 8, step 1): a different shop, products, months and messes, with its
own answer key.

    python3 tests/build_messy_shop2_xlsx.py [<out.xlsx>] [<answer_key.json>]

Defaults: tests/messy2/greenleaf-orders.xlsx and tests/messy2_answer_key.json. The workbook is the owner's "own
file": it is brought in through the interface (or copied into a project's input/), never read from tests/ by a model.

Standard library only, written with the helpers of tests/build_test_xlsx.py. Greenleaf is a small plant shop. It
sells in the shop (closed Mondays), on the web (every day) and at a Saturday market stall, June to September 2026.

Sheet "Orders" (Order Date, Item, Qty, Unit Price, Channel). Messes, none of them in the first demo workbook:
- column names with capitals and spaces;
- dates four ways: real Excel dates; text "2026-07-03", "July 3, 2026" and "3 July 2026" (full month names);
  slash dates like "07/03/2026" from a US till (month first, but only the owner can say so: some, like
  "07/14/2026", can only be month first); and three cells that say "pending" (never a date);
- Qty typed as text in some rows ("3"), and returns as rows with Qty -1 in the shop;
- name variants: "monstera deliciosa" and "Zz Plant" (capitals), "Fiddle-Leaf Fig" (one character), and
  "Golden Pothos" for Pothos (different words: only the owner knows);
- missing Unit Price on some rows, missing Channel on a few;
- exact duplicate rows;
- a TOTAL row at the bottom (no date, Item "TOTAL", the Qty total), as many till exports have.
Sheet "Catalog" (Item, Category, Unit Cost): spells "Monstera deliciosa", calls the pot "Ceramic Pot" (Orders says
"Ceramic Pot 6in"), lists "Calathea" (never sold), has no Succulent Trio, and one Unit Cost typed as text.
Sheet "Notes": a note two rows down with row 1 blank, so it has no header row and is not usable.

The answer key is the truth for the owner: every variant merged (Golden Pothos is Pothos, Ceramic Pot is Ceramic Pot
6in), slash dates read month first, "pending" dates left empty (never guessed), duplicates counted once, the TOTAL
row left out, Qty as numbers, returns kept as Qty -1. A run matches it only if the planner asked about what only the
owner knows and was told. The cleaning facts in the key are what the stated cleaning rules give on this file. Since
Iteration 9 the rules leave the TOTAL row out (its Qty is the total of the rows above it).

The story (for whoever checks the run): the market stall falls from August (about half of June and July), the web
grows, the shop holds steady, and Monstera Deliciosa sells out from 10 to 31 August.
"""
import datetime
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_test_xlsx import Date, Money, STYLE_DATE14, STYLE_DATE_CUSTOM, write_xlsx  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "messy2" / "greenleaf-orders.xlsx"
DEFAULT_KEY = HERE / "messy2_answer_key.json"
SEED = 20260930
D = datetime.date
FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
        "November", "December"]

PRICES = {"Monstera Deliciosa": 38.00, "Fiddle Leaf Fig": 45.00, "Pothos": 18.00, "Snake Plant": 24.00,
          "ZZ Plant": 29.00, "Peace Lily": 22.00, "Succulent Trio": 15.00, "Ceramic Pot 6in": 12.00}
BASE = {"Monstera Deliciosa": 2.2, "Fiddle Leaf Fig": 1.6, "Pothos": 3.5, "Snake Plant": 2.6, "ZZ Plant": 2.0,
        "Peace Lily": 2.4, "Succulent Trio": 3.0, "Ceramic Pot 6in": 3.2}
CH_MULT = {"shop": 1.0, "web": 0.8, "market": 3.2}
MONTH_MULT = {"shop": {6: 1.0, 7: 1.0, 8: 0.97, 9: 1.0}, "web": {6: 1.0, 7: 1.1, 8: 1.35, 9: 1.45},
              "market": {6: 1.0, 7: 1.0, 8: 0.5, 9: 0.45}}
VARIANTS = {"Monstera Deliciosa": [("monstera deliciosa", 0.12)], "Fiddle Leaf Fig": [("Fiddle-Leaf Fig", 0.18)],
            "Pothos": [("Golden Pothos", 0.22)], "ZZ Plant": [("Zz Plant", 0.14)]}
CATALOG = [("Monstera deliciosa", "Plant", 17.50), ("Fiddle Leaf Fig", "Plant", 21.00), ("Pothos", "Plant", 6.50),
           ("Snake Plant", "Plant", 9.50), ("ZZ Plant", "Plant", 12.00), ("Peace Lily", "Plant", 8.75),
           ("Ceramic Pot", "Pot", 4.20), ("Calathea", "Plant", 11.00)]
CATALOG_TRUE = {"Monstera deliciosa": "Monstera Deliciosa", "Ceramic Pot": "Ceramic Pot 6in"}
COST_AS_TEXT = "Snake Plant"                 # its Unit Cost is typed as text in the file
N_DUP, N_MISSING_PRICE, N_MISSING_CHANNEL, N_RETURNS, N_QTY_TEXT = 7, 10, 5, 8, 12
N_PENDING = 3


def clean_rows(rng):
    """The true sales: [date, item, channel, qty, price]; price None = missing in the file, channel None too."""
    rows, d = [], D(2026, 6, 1)
    while d <= D(2026, 9, 30):
        for c in ("shop", "web", "market"):
            if (c == "shop" and d.weekday() == 0) or (c == "market" and d.weekday() != 5):
                continue
            for p in PRICES:
                if p == "Monstera Deliciosa" and D(2026, 8, 10) <= d <= D(2026, 8, 31):
                    continue                                         # sold out
                if rng.random() > 0.58:
                    continue
                q = max(1, round(BASE[p] * CH_MULT[c] * MONTH_MULT[c][d.month] * rng.uniform(0.6, 1.4)))
                rows.append([d, p, c, q, PRICES[p]])
        d += datetime.timedelta(days=1)
    shop = [i for i, r in enumerate(rows) if r[2] == "shop"]
    for i in rng.sample(shop, N_RETURNS):                            # a return: its own row, Qty -1
        d, p = rows[i][0], rows[i][1]
        rows.append([d, p, "shop", -1, PRICES[p]])
    rows.sort(key=lambda r: (r[0], ("shop", "web", "market").index(r[2]), list(PRICES).index(r[1]), r[3]))
    for i in rng.sample(range(len(rows)), N_MISSING_PRICE):
        rows[i][4] = None
    for i in rng.sample([i for i, r in enumerate(rows) if r[4] is not None], N_MISSING_CHANNEL):
        rows[i][2] = None
    return rows


def date_cell(d, rng, k):
    """How the till wrote this date. Returns (cell, kind): kind is real, text, slash."""
    r = rng.random()
    if r < 0.05:
        return f"{d.month:02d}/{d.day:02d}/{d.year}", "slash"
    if r < 0.12:
        return [d.isoformat(), f"{FULL[d.month - 1]} {d.day}, {d.year}", f"{d.day} {FULL[d.month - 1]} {d.year}"][k % 3], "text"
    return Date(d, STYLE_DATE14 if rng.random() < 0.6 else STYLE_DATE_CUSTOM), "real"


def build(out=DEFAULT_OUT, key_path=DEFAULT_KEY):
    rng = random.Random(SEED)
    rows = clean_rows(rng)
    pending, items = set(), set()
    for i in rng.sample(range(len(rows)), len(rows)):          # "pending" rows of different items: never identical
        if rows[i][1] not in items and len(pending) < N_PENDING:
            pending.add(i)
            items.add(rows[i][1])
    qty_text = set(rng.sample(range(len(rows)), N_QTY_TEXT))
    file_rows, truth, spell = [], [], {}
    k = 0
    for i, (d, p, c, q, pr) in enumerate(rows):
        name, r, acc = p, rng.random(), 0.0
        for v, share in VARIANTS.get(p, []):
            acc += share
            if r < acc:
                name = v
        if i in pending:
            dcell, kind = "pending", "pending"
        else:
            dcell, kind = date_cell(d, rng, k)
            k += kind == "text"
        qcell = str(q) if i in qty_text else q
        file_rows.append({"cells": [dcell, name, qcell, Money(pr) if pr is not None else None, c], "kind": kind,
                          "true": [None if i in pending else d.isoformat(), p, q, pr, c]})
    seen = set()
    for r in file_rows:                       # no two different sales may be identical in every cell of the file
        d, name, q, pr, c = r["true"][0], r["cells"][1], r["true"][2], r["true"][3], r["true"][4]
        key_ = (d if r["kind"] != "pending" else "pending", name, q, pr, c)
        assert key_ not in seen, f"two different sales would be identical in the file: {key_}"
        seen.add(key_)
    sources = sorted(rng.sample([i for i in range(len(file_rows)) if file_rows[i]["kind"] != "pending"], N_DUP))
    for i in reversed(sources):
        file_rows.insert(i + 1 + rng.randint(0, 2), dict(file_rows[i], copy=True))
    total_qty = sum(r["true"][2] for r in file_rows)
    sheet = [[*r["cells"]] for r in file_rows] + [[None, "TOTAL", total_qty, None, None]]
    orders = [["Order Date", "Item", "Qty", "Unit Price", "Channel"]] + sheet
    catalog = [["Item", "Category", "Unit Cost"]] + [[n, cat, str(cost) if n == COST_AS_TEXT else Money(cost)]
                                                     for n, cat, cost in CATALOG]
    notes = [["Exported from the till on 2026-10-01. Returns are entered as negative quantities."]]
    write_xlsx(out, [("Orders", orders), ("Catalog", catalog), ("Notes", notes)], first_rows={"Notes": 3})

    # ---- the cleaning facts the stated rules give on this file
    kept = [r for r in file_rows if not r.get("copy")]
    n_file = len(file_rows) + 1                                         # the TOTAL row is a row of the file
    text_parsed = sum(1 for r in file_rows if r["kind"] in ("text", "slash"))
    unreadable = sum(1 for r in file_rows if r["kind"] == "pending")
    miss = {"Order Date": sum(1 for r in kept if r["kind"] == "pending"),
            "Unit Price": sum(1 for r in kept if r["true"][3] is None),
            "Channel": sum(1 for r in kept if r["true"][4] is None)}
    miss["weekday"] = miss["day_type"] = miss["Order Date"]          # the added columns are empty with no date
    for r in kept:
        spell[r["cells"][1]] = spell.get(r["cells"][1], 0) + 1
    for n, _, _ in CATALOG:
        spell[n] = spell.get(n, 0) + 1
    variants = {"Monstera Deliciosa": ["Monstera Deliciosa", "monstera deliciosa", "Monstera deliciosa"],
                "Fiddle Leaf Fig": ["Fiddle Leaf Fig", "Fiddle-Leaf Fig"], "Pothos": ["Pothos", "Golden Pothos"],
                "ZZ Plant": ["ZZ Plant", "Zz Plant"], "Ceramic Pot 6in": ["Ceramic Pot 6in", "Ceramic Pot"]}
    sold = set(PRICES)
    listed = {CATALOG_TRUE.get(n, n) for n, _, _ in CATALOG}
    key = {
        "format": 2,
        "about": "Answer key for the Greenleaf workbook (tests/messy2/greenleaf-orders.xlsx), written by "
                 "tests/build_messy_shop2_xlsx.py. The Distill hub and its models never read this file.",
        "truth": ["Golden Pothos is Pothos; Ceramic Pot (Catalog) is Ceramic Pot 6in (Orders); the other variants "
                  "differ in capitals or one character.",
                  "Slash dates are month first (a US till).", "'pending' is not a date and is never guessed.",
                  "The TOTAL row is not a sale.", "Returns are real rows with Qty -1."],
        "answers_the_owner_would_give": [
            "Golden Pothos and Pothos are the same plant. Ceramic Pot on the Catalog sheet is the Ceramic Pot 6in.",
            "Dates with slashes are month first (07/03/2026 is 3 July 2026).",
            "TOTAL is the till's total row, not a sale: leave it out.",
            "Returns (Qty -1) are real: count them, so sales are net of returns."],
        "cleaning": {
            "alias_columns": ["Item"],
            "variants": variants,
            "sheets": {
                "Orders": {"rows_in_file": n_file, "duplicate_rows_removed": N_DUP,
                           "rows_after_cleaning": n_file - N_DUP - 1, "text_dates_parsed": text_parsed,
                           "text_dates_unreadable": unreadable, "missing_values": miss, "total_rows_removed": 1,
                           "text_cells_trimmed": 0},
                "Catalog": {"rows_in_file": len(CATALOG), "duplicate_rows_removed": 0,
                            "rows_after_cleaning": len(CATALOG), "text_dates_parsed": 0, "text_dates_unreadable": 0,
                            "missing_values": {}},
            },
            "slash_dates": sum(1 for r in file_rows if r["kind"] == "slash"),
            "qty_as_text": N_QTY_TEXT,
            "spelling_counts": spell,
            "only_on_one_sheet": {"Item": {"Orders": sorted(sold - listed), "Catalog": sorted(listed - sold)}},
        },
        "tables": {
            "Orders": {"columns": ["Order Date", "Item", "Qty", "Unit Price", "Channel"], "date_column": "Order Date",
                       "rows": [r["true"] for r in kept]},
            "Catalog": {"columns": ["Item", "Category", "Unit Cost"], "date_column": None,
                        "rows": [[CATALOG_TRUE.get(n, n), cat, cost] for n, cat, cost in CATALOG]},
        },
    }
    rev = {}
    for d, p, q, pr, c in key["tables"]["Orders"]["rows"]:
        if d and pr is not None:
            rev.setdefault(d[:7], {}).setdefault(c or "(missing)", 0)
            rev[d[:7]][c or "(missing)"] += q * pr
    key["revenue_by_month_and_channel"] = {m: {c: round(v, 2) for c, v in sorted(x.items())} for m, x in sorted(rev.items())}
    Path(key_path).parent.mkdir(parents=True, exist_ok=True)
    Path(key_path).write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    return key


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    key_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_KEY
    k = build(out, key_path)
    o = k["cleaning"]["sheets"]["Orders"]
    print(f"wrote {out}: {o['rows_in_file']} Orders rows in the file ({o['duplicate_rows_removed']} duplicates, "
          f"{o['text_dates_parsed']} text dates of which {k['cleaning']['slash_dates']} slash, "
          f"{o['text_dates_unreadable']} unreadable, missing {o['missing_values']})")
    print(f"wrote {key_path}")
    for m, x in k["revenue_by_month_and_channel"].items():
        print(" ", m, x)
