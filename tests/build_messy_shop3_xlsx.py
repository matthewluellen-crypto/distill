#!/usr/bin/env python3
"""Build the third messy workbook (Iteration 9, Part 1): a different shop, products, months and messes, with its own
answer key.

    python3 tests/build_messy_shop3_xlsx.py [<out.xlsx>] [<answer_key.json>]

Defaults: tests/messy3/ember-cart-sales.xlsx and tests/messy3_answer_key.json. The workbook is the owner's "own
file": it is brought in through the interface, never read from tests/ by a model.

Standard library only. Ember is a coffee cart that works three spots, January to April 2026: the Pier (every day but
Tuesday), Campus (weekdays) and the Farmers Market (Saturdays, from 7 March).

Sheet "Sales" (Date, Drink, Cups, Price Each, Spot). Messes, none of them in the first two workbooks:
- money written as text: Price Each is "$4.50" in about one row in five (the rest are numbers);
- spaces at the start or end of names: "Oat Latte " and " Mocha" in some rows (trimming makes them the same name),
  and "cold brew " (capitals and a space: a merge once trimmed);
- dates with no year ("Mar 14") and "TBC": unreadable, never guessed. Several of these rows differ only in that
  date cell, so they would look like copies if the dates were read before duplicates were removed;
- a "Subtotal" row after each month (Drink "Subtotal", the month's Cups): the stated rule cannot see these (they are
  not at the bottom), so the planner must name them under TOTAL ROWS;
- a "Grand Total" row at the bottom (the Cups of every sale): the stated rule leaves it out;
- exact duplicate rows, some Price Each and Spot missing;
- "Drip" on Sales and "House Coffee" on Costs (different words: only the owner knows they are the same).
Sheet "Costs" (Drink, Cost Per Cup): every cost written as text money ("$1.10"), "Mocha " with a trailing space,
"House Coffee" for Drip, and "Chai Latte" (never sold).

The answer key is the truth for the owner: Drip is House Coffee, "cold brew" is Cold Brew, unreadable dates left
empty, duplicates counted once, subtotal and grand total rows left out, money read as numbers. The cleaning facts are
what the stated rules give with the planner's TOTAL ROWS line `Drink = Subtotal because ...`.

The story: the Pier grows from February as the weather turns, Campus dips in spring break (16 to 20 March), and the
Farmers Market, from 7 March, sells the most cups per day of the three. Cold Brew takes off in April.
"""
import datetime
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_test_xlsx import Date, Money, STYLE_DATE14, write_xlsx  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "messy3" / "ember-cart-sales.xlsx"
DEFAULT_KEY = HERE / "messy3_answer_key.json"
SEED = 20260430
D = datetime.date
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

PRICES = {"Drip": 3.00, "Oat Latte": 5.25, "Cappuccino": 4.75, "Mocha": 5.50, "Cold Brew": 4.50, "Hot Chocolate": 4.00}
BASE = {"Drip": 9, "Oat Latte": 7, "Cappuccino": 6, "Mocha": 4, "Cold Brew": 3, "Hot Chocolate": 4}
SPOT_MULT = {"Pier": 0.8, "Campus": 1.1, "Farmers Market": 2.4}
MONTH_MULT = {"Pier": {1: 0.7, 2: 0.85, 3: 1.05, 4: 1.35}, "Campus": {1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0},
              "Farmers Market": {3: 1.0, 4: 1.15}}
COLD_BREW_MONTH = {1: 0.5, 2: 0.6, 3: 1.0, 4: 2.6}
COCOA_MONTH = {1: 1.5, 2: 1.3, 3: 0.8, 4: 0.5}
VARIANTS = {"Oat Latte": [("Oat Latte ", 0.15)], "Mocha": [(" Mocha", 0.2)], "Cold Brew": [("cold brew ", 0.25)]}
COSTS = [("Drip", "House Coffee", "$0.55"), ("Oat Latte", "Oat Latte", "$1.40"), ("Cappuccino", "Cappuccino", "$1.15"),
         ("Mocha", "Mocha ", "$1.60"), ("Cold Brew", "Cold Brew", "$0.95"), ("Hot Chocolate", "Hot Chocolate", "$1.05"),
         ("Chai Latte", "Chai Latte", "$1.25")]
N_DUP, N_MISSING_PRICE, N_MISSING_SPOT, N_MONEY_TEXT = 6, 9, 4, 0.2
N_NO_YEAR_PAIRS = 5                     # pairs of sales that differ only in an unreadable date
N_TBC = 3


def true_sales(rng):
    """[date, drink, spot, cups, price]."""
    rows, d = [], D(2026, 1, 5)
    while d <= D(2026, 4, 30):
        for s in ("Pier", "Campus", "Farmers Market"):
            if (s == "Pier" and d.weekday() == 1) or (s == "Campus" and d.weekday() >= 5) or \
               (s == "Farmers Market" and (d.weekday() != 5 or d < D(2026, 3, 7))):
                continue
            if s == "Campus" and D(2026, 3, 16) <= d <= D(2026, 3, 20):
                continue                                             # spring break
            for p in PRICES:
                if rng.random() > 0.7:
                    continue
                m = SPOT_MULT[s] * MONTH_MULT[s][d.month]
                m *= COLD_BREW_MONTH[d.month] if p == "Cold Brew" else COCOA_MONTH[d.month] if p == "Hot Chocolate" else 1
                q = max(1, round(BASE[p] * m * rng.uniform(0.6, 1.4)))
                rows.append([d, p, s, q, PRICES[p]])
        d += datetime.timedelta(days=1)
    for i in rng.sample(range(len(rows)), N_MISSING_PRICE):
        rows[i][4] = None
    for i in rng.sample([i for i, r in enumerate(rows) if r[4] is not None], N_MISSING_SPOT):
        rows[i][2] = None
    return rows


def build(out=DEFAULT_OUT, key_path=DEFAULT_KEY):
    rng = random.Random(SEED)
    rows = true_sales(rng)
    # unreadable dates: pairs of sales on different days that differ only in the date cell, written with no year;
    # and a few "TBC"
    by_rest = {}
    for i, r in enumerate(rows):
        by_rest.setdefault((r[1], r[2], r[3], r[4]), []).append(i)
    pairs = [v[:2] for v in by_rest.values() if len(v) >= 2 and rows[v[0]][0] != rows[v[1]][0]
             and rows[v[0]][2] is not None and rows[v[0]][4] is not None]
    no_year = set()
    for a, b in rng.sample(pairs, N_NO_YEAR_PAIRS):
        no_year |= {a, b}
    tbc = set(rng.sample([i for i in range(len(rows)) if i not in no_year], N_TBC))
    file_rows = []
    for i, (d, p, s, q, pr) in enumerate(rows):
        name, r, acc = p, rng.random(), 0.0
        for v, share in VARIANTS.get(p, []):
            acc += share
            if r < acc:
                name = v
        if i in no_year:
            dcell, kind = f"{MON[d.month - 1]} {d.day}", "unreadable"
        elif i in tbc:
            dcell, kind = "TBC", "unreadable"
        elif rng.random() < 0.08:
            dcell, kind = d.isoformat(), "text"
        else:
            dcell, kind = Date(d, STYLE_DATE14), "real"
        if pr is None:
            pcell, money = None, False
        elif rng.random() < N_MONEY_TEXT:
            pcell, money = f"${pr:.2f}", True
        else:
            pcell, money = Money(pr), False
        file_rows.append({"cells": [dcell, name, q, pcell, s], "kind": kind, "money": money,
                          "true": [None if kind == "unreadable" else d.isoformat(), p, q, pr, s], "month": d.month})
    seen = set()
    for r in file_rows:                       # no two different sales may be identical in every raw cell
        c = r["cells"]
        key_ = (c[0].serial() if isinstance(c[0], Date) else c[0], c[1], c[2],
                c[3].v if isinstance(c[3], Money) else c[3], c[4])
        assert key_ not in seen, f"two different sales would be identical in the file: {key_}"
        seen.add(key_)
    sources = sorted(rng.sample([i for i in range(len(file_rows)) if file_rows[i]["kind"] != "unreadable"], N_DUP))
    for i in reversed(sources):
        file_rows.insert(i + 1 + rng.randint(0, 2), dict(file_rows[i], copy=True))
    sheet, month = [], file_rows[0]["month"]
    subtotals = 0
    for r in file_rows + [None]:
        if r is None or r["month"] != month:
            cups = sum(x["true"][2] for x in file_rows if x["month"] == month)
            sheet.append([None, "Subtotal", cups, None, None])
            subtotals += 1
            if r is None:
                break
            month = r["month"]
        sheet.append(r["cells"])
    sheet.append([None, "Grand Total", sum(x["true"][2] for x in file_rows), None, None])
    sales = [["Date", "Drink", "Cups", "Price Each", "Spot"]] + sheet
    costs = [["Drink", "Cost Per Cup"]] + [[shown, cost] for _, shown, cost in COSTS]
    write_xlsx(out, [("Sales", sales), ("Costs", costs)])

    # ---- the cleaning facts the stated rules give on this file (with the planner's TOTAL ROWS line)
    kept = [r for r in file_rows if not r.get("copy")]
    unreadable = sum(1 for r in file_rows if r["kind"] == "unreadable")
    miss = {"Date": sum(1 for r in kept if r["kind"] == "unreadable"),
            "Price Each": sum(1 for r in kept if r["true"][3] is None),
            "Spot": sum(1 for r in kept if r["true"][4] is None)}
    miss["weekday"] = miss["day_type"] = miss["Date"]
    miss = {k: v for k, v in miss.items() if v}
    trimmed = sum(1 for r in kept if r["cells"][1] != r["cells"][1].strip())
    spell = {}
    for r in kept:
        n = r["cells"][1].strip()
        spell[n] = spell.get(n, 0) + 1
    for _, shown, _ in COSTS:
        spell[shown.strip()] = spell.get(shown.strip(), 0) + 1
    sold = set(PRICES)
    listed = {true for true, _, _ in COSTS}
    key = {
        "format": 2,
        "about": "Answer key for the Ember coffee cart workbook (tests/messy3/ember-cart-sales.xlsx), written by "
                 "tests/build_messy_shop3_xlsx.py. The Distill hub and its models never read this file.",
        "truth": ["Drip (Sales) is House Coffee (Costs). 'cold brew' is Cold Brew. Names with spaces at either end "
                  "are the same names without them.",
                  "Dates with no year ('Mar 14') and 'TBC' are not readable dates and are never guessed.",
                  "Subtotal rows (one after each month) and the Grand Total row are not sales.",
                  "Money written as text ('$4.50') is the same money as 4.50."],
        "answers_the_owner_would_give": [
            "Drip on the Sales sheet is House Coffee on the Costs sheet: the same drink.",
            "Subtotal rows are the month's totals, not sales: leave them out."],
        "cleaning": {
            "alias_columns": ["Drink"],
            "variants": {"Drip": ["Drip", "House Coffee"], "Cold Brew": ["Cold Brew", "cold brew"]},
            "sheets": {
                "Sales": {"rows_in_file": len(sheet), "duplicate_rows_removed": N_DUP,
                          "rows_after_cleaning": len(kept), "text_dates_parsed": sum(1 for r in file_rows if r["kind"] == "text"),
                          "text_dates_unreadable": unreadable, "missing_values": miss,
                          "total_rows_removed": subtotals + 1, "text_cells_trimmed": trimmed,
                          "money_text_read": {"Price Each": sum(1 for r in kept if r["money"])}},
                "Costs": {"rows_in_file": len(COSTS), "duplicate_rows_removed": 0, "rows_after_cleaning": len(COSTS),
                          "text_dates_parsed": 0, "text_dates_unreadable": 0, "missing_values": {},
                          "total_rows_removed": 0, "text_cells_trimmed": 1,
                          "money_text_read": {"Cost Per Cup": len(COSTS)}},
            },
            "unreadable_date_rows_that_differ_only_in_the_date": 2 * N_NO_YEAR_PAIRS,
            "spelling_counts": spell,
            "only_on_one_sheet": {"Drink": {k: v for k, v in (("Sales", sorted(sold - listed)),
                                                              ("Costs", sorted(listed - sold))) if v}},
        },
        "tables": {
            "Sales": {"columns": ["Date", "Drink", "Cups", "Price Each", "Spot"], "date_column": "Date",
                      "rows": [r["true"] for r in kept]},
            "Costs": {"columns": ["Drink", "Cost Per Cup"], "date_column": None,
                      "rows": [[true, float(cost[1:])] for true, _, cost in COSTS]},
        },
    }
    rev = {}
    for d, p, q, pr, s in key["tables"]["Sales"]["rows"]:
        if d and pr is not None:
            rev.setdefault(d[:7], {}).setdefault(s or "(missing)", 0)
            rev[d[:7]][s or "(missing)"] += q * pr
    key["revenue_by_month_and_spot"] = {m: {s: round(v, 2) for s, v in sorted(x.items())} for m, x in sorted(rev.items())}
    Path(key_path).parent.mkdir(parents=True, exist_ok=True)
    Path(key_path).write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    return key


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    key_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_KEY
    k = build(out, key_path)
    s = k["cleaning"]["sheets"]["Sales"]
    print(f"wrote {out}: {s['rows_in_file']} Sales rows in the file, {s['rows_after_cleaning']} after cleaning "
          f"({s['duplicate_rows_removed']} duplicates, {s['total_rows_removed']} total rows, {s['text_cells_trimmed']} "
          f"trimmed, money as text {s['money_text_read']}, {s['text_dates_unreadable']} unreadable dates, missing "
          f"{s['missing_values']})")
    print(f"wrote {key_path}")
    for m, x in k["revenue_by_month_and_spot"].items():
        print(" ", m, x)
