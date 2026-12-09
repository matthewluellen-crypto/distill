#!/usr/bin/env python3
"""Build the messy coffee shop workbook for projects/demo-real-shop, and its answer key (Iteration 6, step 1).

    python3 tests/build_messy_shop_xlsx.py [<out.xlsx>] [<answer_key.json>]

Defaults: projects/demo-real-shop/input/shop-messy.xlsx and tests/messy_answer_key.json.

Standard library only. The workbook is written by hand as a zip of XML files, with the same helpers and method as
tests/build_test_xlsx.py. The data is made up but shaped like a real shop's daily export, and is messy on purpose:

Sheet "Sales" (date, product, channel, units, price), one row per date, product and channel, from 2026-11-01 to
2027-01-31 (the shop is closed on 2026-12-25):
- exact duplicate rows: a few rows appear twice, identical in every cell;
- name variants: "latte" and "Caffe Latte" for Latte, "Capuccino" for Cappuccino, "Cold brew" for Cold Brew;
- a missing price on some rows (the cell is empty);
- dates stored two ways: most as real Excel date serials, some as text ("2026-12-01", "Nov 3, 2026",
  "3 Nov 2026"). Every text date has a year: a year-less text date would be a bug in this builder;
- a handful of rows with units 0.
Sheet "Costs" (product, cost_per_unit, units_bought, total_cost): total_cost is a formula (=B*C) with its result
cached in the file. Costs spells Blueberry Muffin as "Blueberry muffin", lists "Chai Latte" (never sold), and has
no row for Hot Chocolate (sold, but not on the cost sheet), so the join with Sales is not clean.

The answer key is computed from the intended clean data, before the mess is added: duplicates counted once, the
variants merged, rows with a missing price left out of revenue (and counted), text dates as YYYY-MM-DD. It is the
independent check for the dashboard. It lives in tests/, never in a project, and the hub never reads it.

The story inside the data (for whoever checks the run, not for the models): from December, weekend delivery
collapses (about a third of November's level, partly back in January), Cold Brew falls on every day and channel
(it is winter), Hot Chocolate rises, and in-store weekends dip slightly. December also has one weekend day fewer
than November (8 against 9).
"""
import datetime
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_test_xlsx import (Date, Formula, Money, STYLE_DATE14, STYLE_DATE_CUSTOM, STYLE_MONEY,  # noqa: E402
                             write_xlsx)

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE.parent / "projects" / "demo-real-shop" / "input" / "shop-messy.xlsx"
DEFAULT_KEY = HERE / "messy_answer_key.json"

PRICES = {"Latte": 4.75, "Cappuccino": 4.50, "Drip Coffee": 3.00, "Cold Brew": 4.25, "Croissant": 3.50,
          "Blueberry Muffin": 3.25, "Hot Chocolate": 4.00}
BASE = {"Latte": 16, "Cappuccino": 10, "Drip Coffee": 13, "Cold Brew": 8, "Croissant": 9, "Blueberry Muffin": 6,
        "Hot Chocolate": 4}
CHANNELS = ("in-store", "takeaway", "delivery")
CH_MULT = {"in-store": 1.0, "takeaway": 0.7, "delivery": 0.5}
WEEKEND_MULT = {"in-store": 1.3, "takeaway": 1.1, "delivery": 1.9}
DELIVERY_MARKUP = 0.50
VARIANTS = {"Latte": [("latte", 0.10), ("Caffe Latte", 0.10)], "Cappuccino": [("Capuccino", 0.14)],
            "Cold Brew": [("Cold brew", 0.18)]}
COSTS = [("Latte", 1.35, 2600), ("Cappuccino", 1.20, 1500), ("Drip Coffee", 0.55, 1900), ("Cold Brew", 0.95, 700),
         ("Croissant", 1.40, 1300), ("Blueberry muffin", 1.10, 850), ("Chai Latte", 1.25, 300)]
COST_SPELLING = {"Blueberry muffin": "Blueberry Muffin"}        # Costs spelling -> the product it is
N_DUPLICATES, N_MISSING_PRICE, N_ZERO_UNITS = 8, 14, 6
SEED = 20261208
D = datetime.date
MONTHS = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun", 7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct",
          11: "Nov", 12: "Dec"}


def effect(product, channel, d, weekend):
    """How the month changes a product's units on a channel (the story above)."""
    m, f = d.month, 1.0
    if channel == "delivery":
        f *= {11: 1.0, 12: 0.35, 1: 0.70}[m] if weekend else {11: 1.0, 12: 0.95, 1: 1.0}[m]
    if channel == "in-store" and weekend and m == 12:
        f *= 0.92
    if product == "Cold Brew":
        f *= {11: 1.0, 12: 0.45, 1: 0.40}[m]
    if product == "Hot Chocolate":
        f *= {11: 1.0, 12: 1.70, 1: 1.50}[m]
    return f


def clean_rows(rng):
    """The intended clean data: one row per (date, product, channel), at most. [date, product, channel, units,
    price]; price None means the price is missing in the file."""
    rows, d = [], D(2026, 11, 1)
    while d <= D(2027, 1, 31):
        if d != D(2026, 12, 25):
            weekend = d.weekday() >= 5
            for p in PRICES:
                for c in CHANNELS:
                    if rng.random() > 0.78:
                        continue                                       # not every product sells every day
                    mult = CH_MULT[c] * (WEEKEND_MULT[c] if weekend else 1.0) * effect(p, c, d, weekend)
                    units = max(1, round(BASE[p] * mult * rng.uniform(0.75, 1.25)))
                    price = round(PRICES[p] + (DELIVERY_MARKUP if c == "delivery" else 0), 2)
                    rows.append([d, p, c, units, price])
        d += datetime.timedelta(days=1)
    for i in rng.sample(range(len(rows)), N_ZERO_UNITS):
        rows[i][3] = 0
    for i in rng.sample(range(len(rows)), N_MISSING_PRICE):
        rows[i][4] = None
    return rows


def text_date(d, k):
    return [d.isoformat(), f"{MONTHS[d.month]} {d.day}, {d.year}", f"{d.day} {MONTHS[d.month]} {d.year}"][k % 3]


def messy(rows, rng):
    """The file's rows: variants, text dates, duplicates. Returns (sheet rows, facts about the mess)."""
    out, spellings, text_dates = [], {}, {"YYYY-MM-DD": 0, "Mon D, YYYY": 0, "D Mon YYYY": 0}
    k = 0
    for d, p, c, u, pr in rows:
        name = p
        r = rng.random()
        acc = 0.0
        for v, share in VARIANTS.get(p, []):
            acc += share
            if r < acc:
                name = v
                break
        spellings.setdefault(p, {}).setdefault(name, 0)
        spellings[p][name] += 1
        if rng.random() < 0.08:
            dcell = text_date(d, k)
            text_dates[list(text_dates)[k % 3]] += 1
            k += 1
        else:
            dcell = Date(d, STYLE_DATE14 if rng.random() < 0.7 else STYLE_DATE_CUSTOM)
        out.append([dcell, name, c, u, Money(pr) if pr is not None else None])
    priced = [i for i, r in enumerate(out) if r[4] is not None]
    dup_src = sorted(rng.sample(priced, N_DUPLICATES))
    for i in reversed(dup_src):                       # each copy goes just after its original, from the end back
        out.insert(i + 1 + rng.randint(0, 3), list(out[i]))
    clean_text = dict(text_dates)
    text_dates = {"YYYY-MM-DD": 0, "Mon D, YYYY": 0, "D Mon YYYY": 0}     # text date cells in the file, copies too
    for r in out:
        if isinstance(r[0], str):
            fmt = ("YYYY-MM-DD" if r[0][:4].isdigit() else "D Mon YYYY" if r[0][0].isdigit() else "Mon D, YYYY")
            text_dates[fmt] += 1
    text_dates_clean = sum(clean_text.values())
    return out, {"spellings": spellings, "text_dates": text_dates, "duplicate_sources": len(dup_src),
                 "text_dates_clean": text_dates_clean}


def money2(x):
    return round(math.fsum(x), 2)


def answer_key(rows, facts, n_file_rows):
    """The true totals under the cleaning rules, from the intended clean data."""
    iso = [[d.isoformat(), p, c, u, pr] for d, p, c, u, pr in rows]

    def day_type(s):
        return "weekend" if datetime.date.fromisoformat(s).weekday() >= 5 else "weekday"

    def by(keyf, valf):
        g = {}
        for r in iso:
            v = valf(r)
            g.setdefault(keyf(r), [])
            if v is not None:
                g[keyf(r)].append(v)
        return g

    rev = lambda r: r[3] * r[4] if r[4] is not None else None
    revenue_by_product = {k: money2(v) for k, v in sorted(by(lambda r: r[1], rev).items())}
    units_by_product = {k: sum(v) for k, v in sorted(by(lambda r: r[1], lambda r: r[3]).items())}
    units_by_month = {k: sum(v) for k, v in sorted(by(lambda r: r[0][:7], lambda r: r[3]).items())}
    revenue_by_month = {k: money2(v) for k, v in sorted(by(lambda r: r[0][:7], rev).items())}
    bmd = {}
    for r in iso:
        m, t = r[0][:7], day_type(r[0])
        e = bmd.setdefault(m, {}).setdefault(t, {"units": 0, "revenue": [], "days": set(), "rows": 0})
        e["units"] += r[3]
        e["rows"] += 1
        e["days"].add(r[0])
        if r[4] is not None:
            e["revenue"].append(r[3] * r[4])
    for m in bmd:
        for t in bmd[m]:
            e = bmd[m][t]
            e["revenue"], e["days"] = money2(e["revenue"]), len(e["days"])
    cost_by_product = {}
    for name, c, u in COSTS:
        canon = COST_SPELLING.get(name, name)
        cost_by_product[canon] = round(cost_by_product.get(canon, 0) + round(c * u, 2), 2)
    sold, costed = set(PRICES), {COST_SPELLING.get(n, n) for n, _, _ in COSTS}
    variants = {p: sorted(s) for p, s in ((p, set(sp)) for p, sp in facts["spellings"].items()) if len(s) > 1}
    for spelled, canon in COST_SPELLING.items():
        variants.setdefault(canon, sorted(facts["spellings"].get(canon, {canon: 0})))
        variants[canon] = sorted(set(variants[canon]) | {spelled})
    return {
        "about": "Answer key for projects/demo-real-shop/input/shop-messy.xlsx, computed by "
                 "tests/build_messy_shop_xlsx.py from the intended clean data. The Distill hub never reads this file.",
        "cleaning_rules": [
            "Exact duplicate rows (identical in every cell) are counted once.",
            "Name variants are merged into one product: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in variants.items()),
            "Rows with a missing price are left out of revenue (and counted); their units still count.",
            "Text dates are read as YYYY-MM-DD; every text date in this workbook has a year.",
            "weekday = Monday to Sunday; day_type = weekend for Saturday and Sunday, weekday otherwise.",
            "Revenue = units x price, per row.",
        ],
        "cleaning": {
            "sales_rows_in_file": n_file_rows,
            "duplicate_rows_removed": facts["duplicate_sources"],
            "sales_rows_after_removing_duplicates": len(iso),
            "text_dates": facts["text_dates"],
            "text_dates_total": sum(facts["text_dates"].values()),
            "text_dates_after_removing_duplicates": facts["text_dates_clean"],
            "text_dates_unreadable": 0,
            "missing_price_rows": sum(1 for r in iso if r[4] is None),
            "units_zero_rows": sum(1 for r in iso if r[3] == 0),
            "spellings_in_sales": facts["spellings"],
            "spellings_in_costs": {n: 1 for n, _, _ in COSTS},
            "variants": variants,
            "unmatched_after_merging": {"in_sales_not_in_costs": sorted(sold - costed),
                                        "in_costs_not_in_sales": sorted(costed - sold)},
        },
        "revenue_by_product": revenue_by_product,
        "units_by_product": units_by_product,
        "cost_by_product": dict(sorted(cost_by_product.items())),
        "units_by_month": units_by_month,
        "revenue_by_month": revenue_by_month,
        "by_month_and_day_type": {m: dict(sorted(v.items())) for m, v in sorted(bmd.items())},
        "clean_sales_columns": ["date", "product", "channel", "units", "price"],
        "clean_sales_rows": iso,
        "clean_costs_columns": ["product", "cost_per_unit", "units_bought", "total_cost"],
        "clean_costs_rows": [[COST_SPELLING.get(n, n), c, u, round(c * u, 2)] for n, c, u in COSTS],
    }


def build(out=DEFAULT_OUT, key_path=DEFAULT_KEY):
    rng = random.Random(SEED)
    rows = clean_rows(rng)
    sheet, facts = messy(rows, rng)
    sales = [["date", "product", "channel", "units", "price"]] + sheet
    costs = [["product", "cost_per_unit", "units_bought", "total_cost"]]
    for i, (p, c, u) in enumerate(COSTS, 2):
        costs.append([p, Money(c), u, Formula(f"B{i}*C{i}", round(c * u, 2), STYLE_MONEY)])
    write_xlsx(out, [("Sales", sales), ("Costs", costs)])
    key = answer_key(rows, facts, len(sheet))
    Path(key_path).write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    return key


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    key_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_KEY
    k = build(out, key_path)
    c = k["cleaning"]
    print(f"wrote {out}: {c['sales_rows_in_file']} Sales rows in the file, {c['duplicate_rows_removed']} duplicates, "
          f"{c['text_dates_total']} text dates, {c['missing_price_rows']} missing prices, {c['units_zero_rows']} rows "
          f"with units 0")
    print(f"wrote {key_path}")
