#!/usr/bin/env python3
"""Check that the recipe vocabulary has one source.

- file-talker-design.md section 4 must carry exactly the VOCABULARY text from connectors/csv_connector.py.
- loop.py must show the planner csv_connector.VOCABULARY and must not carry its own list of recipe steps.

    python3 tests/check_vocabulary.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from connectors.csv_connector import VOCABULARY  # noqa: E402

ok = True
doc = (ROOT / "file-talker-design.md").read_text(encoding="utf-8")
m = re.search(r"<!-- recipe-vocabulary:start -->\n```\n(.*?)\n```\n<!-- recipe-vocabulary:end -->", doc, re.S)
if not m:
    print("FAIL design doc: no recipe-vocabulary block")
    ok = False
elif m.group(1) != VOCABULARY:
    print("FAIL design doc: vocabulary block differs from csv_connector.VOCABULARY")
    ok = False
else:
    print("OK   design doc section 4 matches csv_connector.VOCABULARY")

loop = (ROOT / "loop.py").read_text(encoding="utf-8")
if "{csv_connector.VOCABULARY}" not in loop:
    print("FAIL loop.py does not show csv_connector.VOCABULARY to the planner")
    ok = False
copies = [s for s in ("group_by(key", "compute(new_col", "distinct(column)", "median(column)", "share(column)",
                      "no median", "no distinct count") if s in loop]
if copies:
    print("FAIL loop.py carries its own vocabulary text: " + ", ".join(copies))
    ok = False
else:
    print("OK   loop.py shows csv_connector.VOCABULARY and carries no copy of its own")
sys.exit(0 if ok else 1)
