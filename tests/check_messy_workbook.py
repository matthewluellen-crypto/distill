#!/usr/bin/env python3
"""Iteration 6, step 1 verification: check the messy workbook and recompute its answer key from the file.

    python3 tests/check_messy_workbook.py [<shop-messy.xlsx>] [<messy_answer_key.json>]

Reads the workbook with the independent reader in tests/verify_excel.py (its own zip and XML code; it does not
import the Distill connectors or the builder). Part 1 confirms the workbook is messy in every way prompt 10 asks.
Part 2 cleans the file's rows by hand under the answer key's stated rules (duplicates once, the stated variants
merged, missing prices out of revenue, text dates parsed here with this script's own parser) and compares every
total in the key with the recomputed value. Exit 0 when everything holds, 1 otherwise.
"""
import datetime
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_excel  # noqa: E402

MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_text_date(s):
    s = s.strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return datetime.date(int(m[1]), int(m[2]), int(m[3])).isoformat()
    m = re.fullmatch(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", s)
    if m and m[1].lower() in MON:
        return datetime.date(int(m[3]), MON[m[1].lower()], int(m[2])).isoformat()
    m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3})[a-z]*\.? (\d{4})", s)
    if m and m[2].lower() in MON:
        return datetime.date(int(m[3]), MON[m[2].lower()], int(m[1])).isoformat()
    return None


def main():
    root = HERE.parent
    wb = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "projects" / "demo-real-shop" / "input" / "shop-messy.xlsx"
    key = json.loads((Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "messy_answer_key.json").read_text())
    sheets, formulas = verify_excel.load(wb)
    kinds = verify_excel.KINDS
    sales, costs = sheets["Sales"], sheets["Costs"]
    ok = True
    lines = []

    def check(cond, what):
        nonlocal ok
        ok &= bool(cond)
        lines.append(f"  [{'PASS' if cond else 'FAIL'}] {what}")

    # ---------------------------------------------------------------- part 1: the workbook is messy
    print(f"Workbook {wb}\n\nPart 1: the workbook (read with tests/verify_excel.py's own reader)")
    date_kinds = {"date": 0, "text": 0}
    for ref, k in kinds["Sales"].items():
        if ref.startswith("A") and ref != "A1" and k in date_kinds:
            date_kinds[k] += 1
    parsed, unreadable = [], []
    for i, r in enumerate(sales, 2):
        d = r["date"]
        if kinds["Sales"].get(f"A{i}") == "text":
            p = parse_text_date(d)
            if p is None:
                unreadable.append((f"A{i}", d))
            parsed.append(p)
        else:
            parsed.append(d)
    months = sorted({p[:7] for p in parsed if p})
    tuples = [(parsed[i], r["product"], r["channel"], r["units"], r["price"]) for i, r in enumerate(sales)]
    dup_count = len(tuples) - len(set(tuples))
    names = {}
    for r in sales:
        names[r["product"]] = names.get(r["product"], 0) + 1
    variant_groups = [g for g, v in key["cleaning"]["variants"].items() if sum(1 for x in v if x in names) >= 2]
    sales_names, cost_names = set(names), {r["product"] for r in costs}
    check(len(sales) >= 300, f"Sales has at least 300 rows: {len(sales)}")
    check({"2026-11", "2026-12", "2027-01"} <= set(months), f"three months covered: {', '.join(months)}")
    check(dup_count > 0, f"exact duplicate rows present: {dup_count}")
    check(len(variant_groups) >= 2, f"products with two or more spellings in Sales: {len(variant_groups)} "
                                    f"({'; '.join(g + ': ' + ', '.join(x for x in key['cleaning']['variants'][g] if x in names) for g in variant_groups)})")
    miss = sum(1 for r in sales if r["price"] is None)
    check(miss > 0, f"rows with a missing price: {miss}")
    check(date_kinds["date"] > 0 and date_kinds["text"] > 0,
          f"dates stored both ways: {date_kinds['date']} real Excel dates, {date_kinds['text']} text dates")
    check(not unreadable, f"every text date has a year and parses: {len(unreadable)} unreadable {unreadable[:5]}")
    zero = sum(1 for r in sales if r["units"] == 0)
    check(zero > 0, f"rows with units 0: {zero}")
    only_costs, only_sales = sorted(cost_names - sales_names), sorted(sales_names - cost_names)
    check(bool(only_costs), f"the Costs join does not match cleanly: in Costs but not Sales {only_costs}; in Sales "
                            f"but not Costs {only_sales}")
    fcells = formulas.get("Costs", [])
    check(fcells and all(v is not None for _, _, v in fcells),
          f"Costs total_cost is formulas with cached values: {len(fcells)} cells, e.g. {fcells[0][0]} ={fcells[0][1]} "
          f"cached {fcells[0][2]}" if fcells else "Costs has formula cells")
    print("\n".join(lines))
    lines.clear()

    # ---------------------------------------------------------------- part 2: recompute the key from the file
    print("\nPart 2: every total in the answer key, recomputed from the file under the stated cleaning rules")
    canon = {v: g for g, vs in key["cleaning"]["variants"].items() for v in vs}
    seen, clean = set(), []
    for t in tuples:
        if t in seen:
            continue
        seen.add(t)
        d, p, c, u, pr = t
        clean.append([d, canon.get(p, p), c, int(u), pr])
    c = key["cleaning"]

    def money(vals):
        return round(math.fsum(vals), 2)

    def dtype(d):
        return "weekend" if datetime.date.fromisoformat(d).weekday() >= 5 else "weekday"

    rev = lambda r: r[3] * r[4] if r[4] is not None else None
    got = {
        "cleaning.sales_rows_in_file": len(sales),
        "cleaning.duplicate_rows_removed": len(sales) - len(clean),
        "cleaning.sales_rows_after_removing_duplicates": len(clean),
        "cleaning.text_dates_total": date_kinds["text"],
        "cleaning.text_dates_unreadable": len(unreadable),
        "cleaning.missing_price_rows": sum(1 for r in clean if r[4] is None),
        "cleaning.units_zero_rows": sum(1 for r in clean if r[3] == 0),
    }
    want = {k: c[k.split(".", 1)[1]] for k in got}
    prods = sorted({r[1] for r in clean})
    for p in prods:
        got[f"revenue_by_product.{p}"] = money([rev(r) for r in clean if r[1] == p and r[4] is not None])
        got[f"units_by_product.{p}"] = sum(r[3] for r in clean if r[1] == p)
    for m in months:
        got[f"units_by_month.{m}"] = sum(r[3] for r in clean if r[0][:7] == m)
        got[f"revenue_by_month.{m}"] = money([rev(r) for r in clean if r[0][:7] == m and r[4] is not None])
        for t in ("weekday", "weekend"):
            rows = [r for r in clean if r[0][:7] == m and dtype(r[0]) == t]
            got[f"by_month_and_day_type.{m}.{t}.units"] = sum(r[3] for r in rows)
            got[f"by_month_and_day_type.{m}.{t}.revenue"] = money([rev(r) for r in rows if r[4] is not None])
            got[f"by_month_and_day_type.{m}.{t}.days"] = len({r[0] for r in rows})
            got[f"by_month_and_day_type.{m}.{t}.rows"] = len(rows)
    for r in costs:
        p = canon.get(r["product"], r["product"])
        cached = next(v for ref, f, v in fcells if ref == f"D{costs.index(r) + 2}")
        got[f"cost_by_product.{p}"] = round(got.get(f"cost_by_product.{p}", 0) + float(cached), 2)
    for k in got:
        if k.startswith("cleaning."):
            continue
        sec, *rest = k.split(".")
        v = key[sec]
        for part in rest:
            v = v.get(part) if isinstance(v, dict) else None
        want[k] = v
    for sec in ("revenue_by_product", "units_by_product", "cost_by_product", "units_by_month", "revenue_by_month"):
        for k in key[sec]:
            want.setdefault(f"{sec}.{k}", key[sec][k])
            got.setdefault(f"{sec}.{k}", None)
    sold, costed = {r[1] for r in clean}, {canon.get(r["product"], r["product"]) for r in costs}
    um = {"in_sales_not_in_costs": sorted(sold - costed), "in_costs_not_in_sales": sorted(costed - sold)}
    clean_key = [[d, p, ch, u, pr] for d, p, ch, u, pr in key["clean_sales_rows"]]
    print(f"  {'total':58} {'answer key':>12} {'from the file':>14}")
    bad = 0
    for k in sorted(got):
        w, g = want.get(k), got[k]
        same = w is not None and g is not None and abs(float(w) - float(g)) < 0.005
        bad += not same
        print(f"  {k:58} {str(w):>12} {str(g):>14}  {'OK' if same else 'MISMATCH'}")
    check(bad == 0, f"{len(got)} totals compared, {bad} mismatches")
    check(um == c["unmatched_after_merging"], f"unmatched products after merging: {um}")
    check(sorted(map(tuple, clean)) == sorted(map(tuple, clean_key)),
          f"the cleaned rows equal the key's {len(clean_key)} clean rows, row for row")
    print("\n".join(lines))
    print(f"\nRESULT: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
