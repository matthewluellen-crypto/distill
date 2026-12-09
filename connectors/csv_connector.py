"""CSV connector - Iteration 3, step 5; recipe list v2 in Iteration 4, step 1
(file-talker-design.md sections 2 and 4, "Big files").

The hub computes, the model decides what to compute.

Jobs:
1. recognize(path): is this a CSV the connector understands?
2. profile(path, work_dir): write work/profile-<name>.json (columns, types, row count, 10 sample rows,
   min and max per numeric column, missing-value counts). The profile is the only thing a model ever sees
   about the file.
3. parse_recipe(text, profile) and run_recipe(path, recipe): run a recipe written in the fixed vocabulary
   in plain Python and return only the computed result, never raw rows.

The recipe vocabulary (v2) is the VOCABULARY string below. It is the only copy in code: loop.py shows it to the
planner, and file-talker-design.md section 4 carries the same text (tests/check_vocabulary.py checks they match).
Recipes never return raw rows.

Standard library only. This module never writes outside the work folder it is given and never changes the CSV.
"""
import csv
import json
import math
import os
import re
from pathlib import Path

SAMPLE_ROWS = 10
MAX_RESULT_ROWS = 500            # a group_by with more groups than this needs top(n) or limit(n)
SNIFF_BYTES = 4096
VOCABULARY = f"""\
Steps, in the only order allowed, joined with " | ":
1. filter(column, operator, value), zero or more. operator is one of =, !=, >, <, >=, <=.
2. compute(new_col, col_a, *, col_b), zero or more. Makes a new numeric column by multiplying two numeric
   columns row by row, for example compute(revenue, units, *, price). Later steps use new_col like any numeric
   column. It is never written back to the CSV.
3. Exactly one of:
   - one number: sum(column), average(column), median(column), min(column), max(column), count(), or
     distinct(column), the number of distinct non-missing values in a column.
   - group_by(key, aggregation, target): key is a column, or month(date_column) to group by YYYY-MM (date
     columns only). aggregation is sum, count, average or median. target is the numeric column to aggregate
     (for count, any column or *).
4. share(column), optional, only after a group_by with sum, where column is the summed target. Adds a share
   column to each group row: the group's value divided by the total over all groups, from 0 to 1.
5. sort(column, asc or desc), optional, after a group_by. column is the key, the target (or count), or share.
6. top(n) or limit(n), optional, after a group_by.
Results:
- One number comes back as {{"value": ...}}. A group_by comes back as a table whose columns are the key (named
  month for month(date_column)), the target (or count), and share if asked.
- Recipes never return raw rows. A group_by with more than {MAX_RESULT_ROWS} groups needs top(n) or limit(n).
  top(n) or limit(n) with n at or above the number of groups returns all groups.
- Rows with a missing group key go in a "(missing)" group, and the result's notes say how many. Missing or
  non-numeric values are left out of sums, averages, medians, min and max, and the notes say how many.
- share's total is the sum over all groups, including the "(missing)" group.
- On a page, money and revenue are shown with 2 decimals. Raw float noise (for example 648659.9299999999) is
  never shown as a number.
- Nothing else can be computed: no other arithmetic (no adding, subtracting or dividing columns or results),
  no percentiles other than the median, no other statistics."""

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INT_RE = re.compile(r"^[+-]?\d+$")
OPS = ("=", "!=", ">", "<", ">=", "<=")
SCALARS = ("sum", "average", "count", "min", "max", "median", "distinct")
GROUP_AGGS = ("sum", "count", "average", "median")
NAME_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
MONTH_RE = re.compile(r"^month\(\s*([^()]+?)\s*\)$")
NUMERIC = ("integer", "number")


class RecipeError(Exception):
    """A recipe that is not in the vocabulary, or does not fit the file."""


# ---------------------------------------------------------------- recognize
def recognize(path):
    """A .csv file whose first line decodes as UTF-8 text with a comma in it."""
    path = Path(path)
    if path.suffix.lower() != ".csv" or not path.is_file():
        return False
    try:
        with open(path, "rb") as f:
            first = f.readline(SNIFF_BYTES)
        text = first.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return False
    return "\x00" not in text and "," in text


def _rows(path):
    """Yield the header, then each row as a list of stripped strings. Read-only."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.reader(f):
            yield [c.strip() for c in row]


# ---------------------------------------------------------------- profile
def _to_number(s):
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def profile(path, work_dir):
    """Build the profile and write it to work_dir/profile-<name>.json. Returns (profile_dict, profile_path)."""
    path = Path(path)
    prof = profile_rows(_rows(path), path.name)
    out = Path(work_dir) / f"profile-{path.stem}.json"
    _write(out, prof, work_dir)
    return prof, out


def profile_rows(it, file_name):
    """The profile of any table given as rows of strings (the header first). Iteration 5: the Excel connector
    profiles each sheet with this, after turning its cells into the same strings a CSV would hold."""
    header = next(it, [])
    n_cols = len(header)
    samples, missing = [], [0] * n_cols
    kinds = [set() for _ in range(n_cols)]           # integer / number / date / text seen per column
    lo, hi = [None] * n_cols, [None] * n_cols
    rows = bad_width = 0
    for row in it:
        if not any(row):
            continue                                    # blank line
        rows += 1
        if len(row) != n_cols:
            bad_width += 1
        if len(samples) < SAMPLE_ROWS:
            samples.append(dict(zip(header, row)))
        for i in range(n_cols):
            v = row[i] if i < len(row) else ""
            if v == "":
                missing[i] += 1
                continue
            if INT_RE.match(v):
                kinds[i].add("integer")
            elif _to_number(v) is not None:
                kinds[i].add("number")
            elif DATE_RE.match(v):
                kinds[i].add("date")
            else:
                kinds[i].add("text")
            num = _to_number(v)
            if num is not None:
                lo[i] = num if lo[i] is None or num < lo[i] else lo[i]
                hi[i] = num if hi[i] is None or num > hi[i] else hi[i]
    columns = []
    for i, name in enumerate(header):
        k = kinds[i]
        if not k:
            t = "empty"
        elif k <= {"integer"}:
            t = "integer"
        elif k <= {"integer", "number"}:
            t = "number"
        elif k == {"date"}:
            t = "date"
        else:
            t = "text"
        col = {"name": name, "type": t, "missing": missing[i]}
        if t in NUMERIC:
            cast = int if t == "integer" else float
            col["min"], col["max"] = cast(lo[i]), cast(hi[i])
        columns.append(col)
    return {
        "file": file_name,
        "row_count": rows,
        "columns": columns,
        "sample_rows": samples,
        "rows_with_wrong_column_count": bad_width,
        "note": "Computed by the Distill hub in plain Python. Sample rows are the first 10 data rows.",
    }


def _write(out, data, work_dir):
    out, work_dir = Path(out), Path(work_dir)
    base, target = os.path.realpath(work_dir), os.path.realpath(out.parent)
    if os.path.commonpath([base, target]) != base:
        raise RuntimeError("csv_connector refused to write outside the work folder")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.name}.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out)


# ---------------------------------------------------------------- recipe parsing
STEP_RE = re.compile(r"^\s*([a-z_]+)\s*\((.*)\)\s*$", re.S)


def _args(text):
    """Split on commas outside double quotes; strip quotes."""
    out, cur, quoted = [], "", False
    for ch in text:
        if ch == '"':
            quoted = not quoted
        elif ch == "," and not quoted:
            out.append(cur.strip())
            cur = ""
            continue
        cur += ch
    if quoted:
        raise RecipeError("unclosed quote")
    if cur.strip() or out:
        out.append(cur.strip())
    return [a[1:-1] if len(a) >= 2 and a[0] == a[-1] == '"' else a for a in out]


def parse_recipe(text, prof):
    """Turn 'filter(region, =, West) | compute(revenue, units, *, price) | group_by(product, sum, revenue) |
    share(revenue) | sort(revenue, desc) | top(10)' into a checked recipe dict. Raises RecipeError for anything
    outside the vocabulary or not fitting the profile."""
    cols = {c["name"]: c["type"] for c in prof["columns"]}
    recipe = {"filters": [], "computes": [], "group_by": None, "scalar": None, "share": None, "sort": None,
              "take": None, "text": text.strip()}
    # stages: 0 filter, 1 compute, 2 group_by or one number, 3 share, 4 sort, 5 top/limit
    stage = 0
    if not text.strip():
        raise RecipeError("empty recipe")

    def need_col(name, numeric=False):
        if name not in cols:
            raise RecipeError(f"unknown column '{name}' (columns: {', '.join(cols)})")
        if numeric and cols[name] not in NUMERIC:
            raise RecipeError(f"column '{name}' is {cols[name]}, not a number")

    def after_group(op):
        if recipe["group_by"] is None:
            raise RecipeError(f"{op} needs a group_by before it")

    for part in text.split("|"):
        m = STEP_RE.match(part)
        if not m:
            raise RecipeError(f"'{part.strip()}' is not a step in the recipe list")
        op, args = m.group(1), _args(m.group(2))
        if op == "filter":
            if stage > 0:
                raise RecipeError("filter must come first")
            if len(args) != 3:
                raise RecipeError("filter needs (column, operator, value)")
            col, cmp, val = args
            need_col(col)
            if cols[col] in NUMERIC and _to_number(val) is None:
                raise RecipeError(f"filter value '{val}' is not a number but column '{col}' is numeric")
            if cmp not in OPS:
                raise RecipeError(f"operator '{cmp}' is not one of {' '.join(OPS)}")
            recipe["filters"].append((col, cmp, val))
        elif op == "compute":
            if stage > 1:
                raise RecipeError("compute must come after filters and before group_by or a single number")
            if len(args) != 4 or args[2] != "*":
                raise RecipeError("compute needs (new_col, col_a, *, col_b); multiplying is the only operation")
            new, a, _, b = args
            if not NAME_RE.match(new):
                raise RecipeError(f"compute: '{new}' is not a valid new column name (lowercase, digits, _)")
            if new in cols:
                raise RecipeError(f"compute: column '{new}' already exists")
            need_col(a, numeric=True)
            need_col(b, numeric=True)
            cols[new] = "integer" if cols[a] == cols[b] == "integer" else "number"
            recipe["computes"].append((new, a, b))
            stage = 1
        elif op == "group_by":
            if stage > 1:
                raise RecipeError("group_by must come after filters and compute, and only once")
            if len(args) != 3:
                raise RecipeError("group_by needs (key, aggregation, target)")
            key, agg, target = args
            mm = MONTH_RE.match(key)
            if mm:
                need_col(mm.group(1))
                if cols[mm.group(1)] != "date":
                    raise RecipeError(f"month() works on date columns only; '{mm.group(1)}' is "
                                      f"{cols[mm.group(1)]}")
                keyspec = ("month", mm.group(1), "month")
            else:
                need_col(key)
                keyspec = ("column", key, key)
            if agg not in GROUP_AGGS:
                raise RecipeError(f"group_by aggregation '{agg}' is not sum, count, average or median")
            if agg == "count":
                if target not in cols and target != "*":
                    raise RecipeError(f"unknown column '{target}'")
            else:
                need_col(target, numeric=True)
                if target == keyspec[2]:
                    raise RecipeError("group_by target cannot be the group key")
            recipe["group_by"] = (keyspec, agg, target)
            stage = 2
        elif op in SCALARS:
            if stage > 1:
                raise RecipeError(f"{op} must come after filters and compute, and only once")
            if op == "count":
                if args not in ([], [""]):
                    raise RecipeError("count() takes no column")
                recipe["scalar"] = ("count", None)
            else:
                if len(args) != 1:
                    raise RecipeError(f"{op} needs one column")
                need_col(args[0], numeric=op in ("sum", "average", "median"))
                if op in ("min", "max") and cols[args[0]] not in NUMERIC + ("date",):
                    raise RecipeError(f"{op} works on number and date columns, not '{args[0]}'")
                recipe["scalar"] = (op, args[0])
            stage = 5                                  # nothing may follow a single number
        elif op == "share":
            after_group(op)
            if stage >= 3:
                raise RecipeError("share must come once, right after group_by")
            keyspec, agg, target = recipe["group_by"]
            if agg != "sum":
                raise RecipeError("share needs a group_by with the sum aggregation")
            if args != [target]:
                raise RecipeError(f"share must name the summed column, here share({target})")
            recipe["share"] = target
            stage = 3
        elif op == "sort":
            after_group(op)
            if stage >= 4:
                raise RecipeError("sort must come once, after group_by (and share) and before top or limit")
            if len(args) != 2 or args[1] not in ("asc", "desc"):
                raise RecipeError("sort needs (column, asc or desc)")
            keyspec, agg, target = recipe["group_by"]
            allowed = {keyspec[2], "count" if agg == "count" else target}
            if recipe["share"]:
                allowed.add("share")
            if args[0] not in allowed:
                raise RecipeError(f"sort column must be one of: {', '.join(sorted(allowed))}")
            recipe["sort"] = (args[0], args[1])
            stage = 4
        elif op in ("top", "limit"):
            after_group(op)
            if stage >= 5:
                raise RecipeError(f"{op} comes last, and only once")
            if len(args) != 1 or not INT_RE.match(args[0]) or int(args[0]) < 1:
                raise RecipeError(f"{op} needs one whole number of 1 or more")
            recipe["take"] = (op, int(args[0]))
            stage = 5
        else:
            raise RecipeError(f"'{op}' is not in the recipe list")
    if recipe["group_by"] is None and recipe["scalar"] is None:
        raise RecipeError("a recipe must have a group_by or one of " + "/".join(SCALARS) +
                          " (recipes never return raw rows)")
    recipe["types"] = cols
    return recipe


# ---------------------------------------------------------------- recipe running
def _cmp(a, op, b):
    return {"=": a == b, "!=": a != b, ">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[op]


def _fmt(v, integer):
    if v is None:
        return None
    if integer and float(v).is_integer():
        return int(v)
    return v


def _median(vals):
    vals = sorted(vals)
    n = len(vals)
    if not n:
        return None
    mid = n // 2
    return vals[mid] if n % 2 else (vals[mid - 1] + vals[mid]) / 2


def run_recipe(path, recipe, prof):
    """Run a parsed recipe over the whole file in plain Python. Returns a dict with only the computed result.
    path may also be a function that returns the rows (header first), which is how the Excel connector runs a
    recipe on one sheet."""
    cols = recipe.get("types") or {c["name"]: c["type"] for c in prof["columns"]}
    it = path() if callable(path) else _rows(path)
    header = next(it, [])
    idx = {name: i for i, name in enumerate(header)}
    filters = []
    for col, op, val in recipe["filters"]:
        numeric = cols[col] in NUMERIC
        filters.append((idx[col], op, float(val) if numeric else val, numeric))

    def cell(row, name):
        i = idx[name]
        return row[i] if i < len(row) else ""

    def value(row, name, computed):
        """Numeric value of a column (CSV or computed) for one row, or None when missing or not a number."""
        if name in computed:
            return computed[name]
        return _to_number(cell(row, name))

    scanned = matched = 0
    gb, sc = recipe["group_by"], recipe["scalar"]
    groups = {}                     # key -> [row count, numeric values]
    missing_key = missing_value = 0
    scalar_vals, scalar_count, distinct = [], 0, set()
    for row in it:
        if not any(row):
            continue
        scanned += 1
        ok = True
        for i, op, val, numeric in filters:
            c = row[i] if i < len(row) else ""
            if numeric:
                num = _to_number(c)
                if num is None or not _cmp(num, op, val):
                    ok = False
                    break
            elif not _cmp(c, op, val):
                ok = False
                break
        if not ok:
            continue
        matched += 1
        computed = {}
        for new, a, b in recipe["computes"]:
            va, vb = value(row, a, computed), value(row, b, computed)
            computed[new] = va * vb if va is not None and vb is not None else None
        if gb:
            keyspec, agg, target = gb
            raw = cell(row, keyspec[1])
            if keyspec[0] == "month":
                key = raw[:7] if DATE_RE.match(raw) else ""
            else:
                key = raw
            if key == "":
                key = "(missing)"
                missing_key += 1
            g = groups.setdefault(key, [0, []])
            g[0] += 1
            if agg != "count":
                v = value(row, target, computed)
                if v is None:
                    missing_value += 1
                else:
                    g[1].append(v)
        else:
            op, col = sc
            if op == "count":
                scalar_count += 1
            elif op == "distinct":
                v = computed[col] if col in computed else cell(row, col)
                if v is None or v == "":
                    missing_value += 1
                else:
                    distinct.add(v)
            elif cols[col] == "date":
                c = cell(row, col)
                if c == "":
                    missing_value += 1
                else:
                    scalar_vals.append(c)
            else:
                v = value(row, col, computed)
                if v is None:
                    missing_value += 1
                else:
                    scalar_vals.append(v)

    out = {"recipe": recipe["text"], "rows_scanned": scanned, "rows_matched": matched}
    notes = []
    if sc:
        op, col = sc
        integer = col is not None and cols.get(col) == "integer"
        if op == "count":
            val = scalar_count
        elif op == "distinct":
            val = len(distinct)
        elif not scalar_vals:
            val = None
        elif op == "sum":
            val = _fmt(math.fsum(scalar_vals), integer)
        elif op == "average":
            val = math.fsum(scalar_vals) / len(scalar_vals)
        elif op == "median":
            val = _fmt(_median(scalar_vals), integer)
        elif op == "min":
            val = _fmt(min(scalar_vals), integer)
        else:
            val = _fmt(max(scalar_vals), integer)
        if missing_value:
            notes.append(f"{missing_value:,} matched rows had no value in '{col}' and were left out.")
        out["result"] = {"value": val}
        if notes:
            out["notes"] = notes
        return out

    keyspec, agg, target = gb
    kname = keyspec[2]
    integer = agg == "count" or (agg in ("sum", "median") and cols.get(target) == "integer")
    value_name = "count" if agg == "count" else target
    rows = []
    for key, (count, vals) in groups.items():
        if agg == "count":
            v = count
        elif agg == "sum":
            v = _fmt(math.fsum(vals), integer)
        elif agg == "average":
            v = math.fsum(vals) / len(vals) if vals else None
        else:
            v = _fmt(_median(vals), integer)
        rows.append({kname: key, value_name: v})
    if recipe["share"]:
        total = math.fsum(r[value_name] for r in rows if r[value_name] is not None)
        for r in rows:
            r["share"] = r[value_name] / total if total and r[value_name] is not None else None
    # Stable default order: by group key. Ties in a sort keep the group-key order.
    rows.sort(key=lambda r: r[kname])
    if recipe["sort"]:
        scol, direction = recipe["sort"]
        none_last = [r for r in rows if r[scol] is None]
        rows = sorted((r for r in rows if r[scol] is not None), key=lambda r: r[scol],
                      reverse=direction == "desc") + none_last
    if recipe["take"]:
        rows = rows[: recipe["take"][1]]
    if len(rows) > MAX_RESULT_ROWS:
        raise RecipeError(f"group_by on '{kname}' gives {len(rows):,} groups; add top(n) or limit(n) "
                          f"(at most {MAX_RESULT_ROWS})")
    if missing_key:
        notes.append(f"{missing_key:,} matched rows had no '{keyspec[1]}' value and are counted in the "
                     f"(missing) group.")
    if missing_value:
        notes.append(f"{missing_value:,} matched rows had no value in '{target}' and were left out of the "
                     f"{agg}.")
    if recipe["share"]:
        notes.append(f"share is each group's {target} divided by the total over all {len(groups)} groups "
                     f"(before any top or limit).")
    out["groups_total"] = len(groups)
    out["result"] = {"columns": [kname, value_name] + (["share"] if recipe["share"] else []), "rows": rows}
    if notes:
        out["notes"] = notes
    return out


def write_result(name, result, work_dir):
    """Write one recipe result to work_dir/results/<name>.json and return the path."""
    out = Path(work_dir) / "results" / f"{name}.json"
    _write(out, result, work_dir)
    return out
