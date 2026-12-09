#!/usr/bin/env python3
"""Iteration 6, step 3: compare every number in a run's result files with the answer key.

    python3 tests/check_answer_key.py [<project dir>] [<messy_answer_key.json>]

Iteration 8: a key with "format": 2 names its own sheets, columns, date column and alias columns (the second messy
workbook, tests/build_messy_shop2_xlsx.py); the first key is read as before.

Defaults: projects/demo-real-shop and tests/messy_answer_key.json. Writes the full comparison to
<project>/work/answer-key-check.md and exits 0 only when every number matches.

The check is done by this script, not by a model, and shares no code with the Distill connectors. For each result
file it reads the recipe the hub ran, evaluates that recipe itself over the answer key's clean rows (duplicates
counted once, variants merged, missing prices excluded, text dates as YYYY-MM-DD, weekday and day_type from the
date), and compares every number: the value or every table cell, shares, rows scanned and matched, group counts and
the counts in the notes. Change results are checked as later minus earlier of their two results. The cleaning file
(data_cleaning.json) is checked against the key's cleaning facts. Names are compared through the key's variant
groups, so a product may be labelled with any of its spellings, but a product the key merges must not be split.
"""
import datetime
import json
import math
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


ALIAS_COLS = {"product"}             # the columns whose names go through the key's variant groups


class Mismatch(Exception):
    pass


def load_tables(key):
    if key.get("format") == 2:             # Iteration 8: any sheets and columns, named in the key
        out = {}
        for sheet, tb in key["tables"].items():
            rows = []
            for r in tb["rows"]:
                d = dict(zip(tb["columns"], r))
                dc = tb.get("date_column")
                if dc:
                    wd = datetime.date.fromisoformat(d[dc]).weekday() if d.get(dc) else None
                    d["weekday"] = WEEKDAYS[wd] if wd is not None else None
                    d["day_type"] = None if wd is None else ("weekend" if wd >= 5 else "weekday")
                rows.append(d)
            out[sheet] = rows
        return out
    sales = []
    for d, p, c, u, pr in key["clean_sales_rows"]:
        wd = datetime.date.fromisoformat(d).weekday()
        sales.append({"date": d, "product": p, "channel": c, "units": u, "price": pr, "weekday": WEEKDAYS[wd],
                      "day_type": "weekend" if wd >= 5 else "weekday"})
    costs = [dict(zip(key["clean_costs_columns"], r)) for r in key["clean_costs_rows"]]
    return {"Sales": sales, "Costs": costs}


def split_args(s):
    return [a.strip() for a in s.split(",")]


def evaluate(recipe, rows, alias):
    """This script's own reading of a recipe in the Distill vocabulary, over clean rows (dicts)."""
    steps = [x.strip() for x in recipe.split("|") if x.strip()]
    matched, computes = list(rows), []
    out = {"rows_scanned": len(rows)}
    gb = scalar = share = sort = take = None
    for st in steps:
        m = re.match(r"^([a-z_]+)\((.*)\)$", st, re.S)
        op, args = m.group(1), m.group(2)
        if op == "filter":
            col, cmp_, val = split_args(args)
            canon_val = alias.get(val, val)

            def ok(r, col=col, cmp_=cmp_, val=val, canon_val=canon_val):
                v = r.get(col)
                if v is None or v == "":
                    return False
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    a, b = float(v), float(val)
                elif col in ALIAS_COLS:
                    a, b = alias.get(v, v), canon_val
                else:
                    a, b = str(v), val
                return {"=": a == b, "!=": a != b, ">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[cmp_]
            matched = [r for r in matched if ok(r)]
        elif op == "compute":
            new, a, _star, b = split_args(args)
            computes.append((new, a, b))
        elif op == "group_by":
            gb = split_args(args)
        elif op == "share":
            share = args.strip()
        elif op == "sort":
            sort = split_args(args)
        elif op in ("top", "limit"):
            take = int(args)
        else:
            scalar = (op, args.strip())
    rows2 = []
    for r in matched:
        r = dict(r)
        for new, a, b in computes:
            r[new] = r[a] * r[b] if r.get(a) is not None and r.get(b) is not None else None
        rows2.append(r)
    out["rows_matched"] = len(rows2)
    notes = {}
    if scalar:
        op, col = scalar
        if op == "count":
            out["value"] = len(rows2)
            return out, notes
        vals = [r.get(col) for r in rows2]
        good = [v for v in vals if v is not None and v != ""]
        notes["missing_value"] = len(vals) - len(good)
        if op == "distinct":
            out["value"] = len({alias.get(v, v) if col in ALIAS_COLS else v for v in good})
        elif not good:
            out["value"] = None
        elif op == "sum":
            out["value"] = math.fsum(good)
        elif op == "average":
            out["value"] = math.fsum(good) / len(good)
        elif op == "median":
            out["value"] = statistics.median(good)
        elif op == "min":
            out["value"] = min(good)
        else:
            out["value"] = max(good)
        return out, notes
    keyspec, agg, target = gb
    mm = re.match(r"^month\((.+)\)$", keyspec)
    kname = "month" if mm else keyspec
    groups, missing_key, missing_value = {}, 0, 0
    for r in rows2:
        raw = r.get(mm.group(1).strip()) if mm else r.get(keyspec)
        k = (raw[:7] if raw else "") if mm else (alias.get(raw, raw) if keyspec in ALIAS_COLS else raw)
        if k in (None, ""):
            k = "(missing)"
            missing_key += 1
        g = groups.setdefault(k, [0, []])
        g[0] += 1
        if agg != "count":
            v = r.get(target)
            if v is None or v == "":
                missing_value += 1
            else:
                g[1].append(v)
    vname = "count" if agg == "count" else target
    table = {}
    for k, (n, vals) in groups.items():
        if agg == "count":
            table[k] = n
        elif agg == "sum":
            table[k] = math.fsum(vals)
        elif agg == "average":
            table[k] = math.fsum(vals) / len(vals) if vals else None
        else:
            table[k] = statistics.median(vals) if vals else None
    out["groups_total"] = len(table)
    out["key"], out["value_name"], out["table"] = kname, vname, table
    if share:
        tot = math.fsum(v for v in table.values() if v is not None)
        out["share"] = {k: (v / tot if tot and v is not None else None) for k, v in table.items()}
    out["sort"], out["take"] = sort, take
    notes.update({"missing_key": missing_key, "missing_value": missing_value, "groups": len(table)})
    return out, notes


def close(a, b, tol=0.005):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol


def main():
    proj = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "projects" / "demo-real-shop"
    key = json.loads((Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "messy_answer_key.json").read_text())
    alias = {v: g for g, vs in key["cleaning"]["variants"].items() for v in vs}
    ALIAS_COLS.clear()
    ALIAS_COLS.update(key["cleaning"].get("alias_columns", ["product"]))
    key_name = Path(sys.argv[2]).name if len(sys.argv) > 2 else "messy_answer_key.json"
    tables = load_tables(key)
    rows_out, bad = [], 0
    results = sorted((proj / "work" / "results").glob("*.json"))
    cache = {}

    def add(file, what, got, want, ok):
        nonlocal bad
        bad += not ok
        rows_out.append((file, what, got, want, "OK" if ok else "MISMATCH"))

    def run(name):
        if name in cache:
            return cache[name]
        d = json.loads((proj / "work" / "results" / f"{name}.json").read_text())
        sheet = d["source"].split("#", 1)[1]
        cache[name] = (d, evaluate(d["recipe"], tables[sheet], alias))
        return cache[name]

    for f in results:
        name = f.stem
        d = json.loads(f.read_text())
        if name == "data_cleaning" and key.get("format") == 2:
            c, res = key["cleaning"], d["result"]
            for wb in res["workbooks"]:
                for sh in wb["sheets"]:
                    want = c["sheets"].get(sh["sheet"])
                    if want is None:
                        add(f.name, f"{sh['sheet']}", "a sheet in the cleaning file", "a sheet the key knows", False)
                        continue
                    for k in ("rows_in_file", "duplicate_rows_removed", "rows_after_cleaning", "text_dates_parsed",
                              "text_dates_unreadable"):
                        add(f.name, f"{sh['sheet']}: {k}", sh.get(k), want[k], sh.get(k) == want[k])
                    add(f.name, f"{sh['sheet']}: rows with missing values", sh.get("missing_values", {}),
                        want["missing_values"], sh.get("missing_values", {}) == want["missing_values"])
                    for k in ("total_rows_removed", "text_cells_trimmed", "money_text_read"):
                        if k in want:              # Iteration 9: facts of the new cleaning rules
                            got = sh.get(k)
                            got = len(got) if k == "total_rows_removed" and isinstance(got, list) else got
                            add(f.name, f"{sh['sheet']}: {k}", got, want[k], got == want[k])
                got_un = {u["column"]: {k: sorted(v) for k, v in u["only_on"].items()} for u in wb.get("only_on_one_sheet", [])}
                add(f.name, "names on one sheet only, after merging", got_un, c["only_on_one_sheet"],
                    got_un == c["only_on_one_sheet"])
            for m in res.get("merges", []):
                want_rows = c["spelling_counts"].get(m["from"], 0)
                same_group = alias.get(m["from"]) is not None and alias.get(m["from"]) == alias.get(m["to"])
                add(f.name, f"merge {m['from']} = {m['to']}: rows renamed", m["rows_renamed"], want_rows,
                    m["rows_renamed"] == want_rows and same_group)
            for g, vs in c["variants"].items():
                for v in vs:
                    to = next((m["to"] for m in res.get("merges", []) if m["from"] == v), v)
                    add(f.name, f"variant {v} is counted as {g}", to, f"a spelling of {g}", alias.get(to) == g)
            continue
        if name == "data_cleaning":
            c, res = key["cleaning"], d["result"]
            for wb in res["workbooks"]:
                for sh in wb["sheets"]:
                    if sh["sheet"] == "Sales":
                        want = {"rows_in_file": c["sales_rows_in_file"], "duplicate_rows_removed": c["duplicate_rows_removed"],
                                "rows_after_cleaning": c["sales_rows_after_removing_duplicates"],
                                "text_dates_parsed": c["text_dates_total"], "text_dates_unreadable": c["text_dates_unreadable"]}
                        miss = {"price": c["missing_price_rows"]}
                    else:
                        n = len(key["clean_costs_rows"])
                        want = {"rows_in_file": n, "duplicate_rows_removed": 0, "rows_after_cleaning": n,
                                "text_dates_parsed": 0, "text_dates_unreadable": 0}
                        miss = {}
                    for k, w in want.items():
                        add(f.name, f"{sh['sheet']}: {k}", sh.get(k), w, sh.get(k) == w)
                    add(f.name, f"{sh['sheet']}: rows with missing values", sh.get("missing_values"), miss,
                        sh.get("missing_values", {}) == miss)
                got_un = {u["column"]: {k: sorted(v) for k, v in u["only_on"].items()} for u in wb.get("only_on_one_sheet", [])}
                um = c["unmatched_after_merging"]
                want_un = {"product": {k: v for k, v in (("Sales", um["in_sales_not_in_costs"]), ("Costs", um["in_costs_not_in_sales"])) if v}}
                add(f.name, "names on one sheet only, after merging", got_un, want_un, got_un == want_un)
            counts = dict(c["spellings_in_costs"])
            for spellings in c["spellings_in_sales"].values():
                for sp, n in spellings.items():
                    counts[sp] = counts.get(sp, 0) + n
            for m in res.get("merges", []):
                want_rows = counts.get(m["from"], 0)
                same_group = alias.get(m["from"]) is not None and alias.get(m["from"]) == alias.get(m["to"])
                add(f.name, f"merge {m['from']} = {m['to']}: rows renamed", m["rows_renamed"], want_rows,
                    m["rows_renamed"] == want_rows and same_group)
            merged_from = {m["from"] for m in res.get("merges", [])}
            for g, vs in c["variants"].items():
                for v in vs:
                    to = next((m["to"] for m in res.get("merges", []) if m["from"] == v), v)
                    add(f.name, f"variant {v} is counted as {g}", to, f"a spelling of {g}", alias.get(to) == g)
            continue
        recipe = d.get("recipe", "")
        if recipe.startswith("change:"):
            later, earlier = [x.strip() for x in recipe.split(":", 1)[1].split(" - ")]
            (_, (le, _)), (_, (ee, _)) = run(later), run(earlier)
            r = d["result"]
            if "change" in r and "rows" not in r:
                lv, ev = le.get("value"), ee.get("value")
                add(f.name, "earlier", r["earlier"], ev, close(r["earlier"], ev))
                add(f.name, "later", r["later"], lv, close(r["later"], lv))
                add(f.name, "change", r["change"], lv - ev, close(r["change"], lv - ev))
                continue
            kcol = r["columns"][0]
            seen = {}
            for row in r["rows"]:
                k = alias.get(row[kcol], row[kcol]) if kcol in ALIAS_COLS else row[kcol]
                if k in seen:
                    add(f.name, f"{kcol}={row[kcol]}", "a second row", f"one row for {k}", False)
                seen[k] = row
                ev, lv = ee["table"].get(k), le["table"].get(k)
                ch = lv - ev if ev is not None and lv is not None else None
                add(f.name, f"{kcol}={row[kcol]} {earlier}", row[earlier], ev, close(row[earlier], ev))
                add(f.name, f"{kcol}={row[kcol]} {later}", row[later], lv, close(row[later], lv))
                add(f.name, f"{kcol}={row[kcol]} change", row["change"], ch, close(row["change"], ch))
            continue
        src_sheet = d["source"].split("#", 1)[1]
        ev, notes = evaluate(recipe, tables[src_sheet], alias)
        want_scanned = ev["rows_scanned"]
        add(f.name, "rows scanned", d["rows_scanned"], want_scanned, d["rows_scanned"] == want_scanned)
        add(f.name, "rows matched", d["rows_matched"], ev["rows_matched"], d["rows_matched"] == ev["rows_matched"])
        r = d["result"]
        if "value" in r:
            add(f.name, "value", r["value"], ev["value"], close(r["value"], ev["value"], 0.005))
        else:
            kcol, vcol = r["columns"][0], r["columns"][1]
            add(f.name, "groups", d.get("groups_total"), ev["groups_total"], d.get("groups_total") == ev["groups_total"])
            seen = {}
            for row in r["rows"]:
                k = alias.get(row[kcol], row[kcol]) if kcol in ALIAS_COLS else row[kcol]
                if k in seen:
                    add(f.name, f"{kcol}={row[kcol]}", "a second row", f"one row for {k}", False)
                seen[k] = row
                want = ev["table"].get(k, "no such group")
                add(f.name, f"{kcol}={row[kcol]} {vcol}", row[vcol], want,
                    want != "no such group" and close(row[vcol], want))
                if "share" in r["columns"]:
                    ws = ev.get("share", {}).get(k)
                    add(f.name, f"{kcol}={row[kcol]} share", row["share"], ws, close(row["share"], ws, 1e-9))
            if not ev.get("take"):
                for k in ev["table"]:
                    if k not in seen:
                        add(f.name, f"{kcol}={k}", "missing from the result", ev["table"][k], False)
            if ev.get("sort"):
                scol, dirn = ev["sort"]
                vals = [row.get(scol) for row in r["rows"] if row.get(scol) is not None]
                in_order = vals == sorted(vals, reverse=dirn == "desc")
                add(f.name, f"rows sorted by {scol} {dirn}", "in order" if in_order else "out of order", "in order", in_order)
        for note in d.get("notes", []):
            m = re.match(r"^([\d,]+) matched rows had no value in '([^']+)'", note)
            if m:
                n = int(m.group(1).replace(",", ""))
                add(f.name, f"note: rows with no {m.group(2)}", n, notes.get("missing_value"), n == notes.get("missing_value"))
            m = re.match(r"^([\d,]+) matched rows had no '([^']+)' value", note)
            if m:
                n = int(m.group(1).replace(",", ""))
                add(f.name, f"note: rows with no {m.group(2)}", n, notes.get("missing_key"), n == notes.get("missing_key"))
            m = re.search(r"over all ([\d,]+) groups", note)
            if m:
                n = int(m.group(1).replace(",", ""))
                add(f.name, "note: groups in the share total", n, notes.get("groups"), n == notes.get("groups"))

    def show(v):
        if isinstance(v, float):
            return f"{v:.6f}".rstrip("0").rstrip(".")
        return str(v)

    lines = ["# Answer-key check", "",
             f"Written by tests/check_answer_key.py, a script, not a model, on "
             f"{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}. Every number in work/results/*.json compared with "
             f"tests/{key_name} (the recipe of each result evaluated by this script over the key's clean rows).",
             "", f"Result files: {len(results)}. Numbers compared: {len(rows_out)}. Mismatches: {bad}.", "",
             f"**Result: {'PASS, every number matches the answer key' if bad == 0 and rows_out else 'FAIL'}**", "",
             "| Result file | What | In the result file | Answer key | |", "|---|---|---|---|---|"]
    lines += [f"| {a} | {b} | {show(c)} | {show(d)} | {e} |" for a, b, c, d, e in rows_out]
    (proj / "work" / "answer-key-check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(results)} result files, {len(rows_out)} numbers compared, {bad} mismatches -> "
          f"{proj / 'work' / 'answer-key-check.md'}")
    return 0 if bad == 0 and rows_out else 1


if __name__ == "__main__":
    sys.exit(main())
