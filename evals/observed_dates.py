"""Predeclared sensitivity check. Require known first-interaction dates on both sides.

This is a distinct estimand: choosing another course among people with an
earlier dated interaction, not all registrations. It cannot be a development
target because the file contains no dated interactions before 2015 Q1.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from .replay import run
from .replay.data import ID_PREFIX, Dataset, load, quarter_index
from .replay.protocol import HOLDOUT_QUARTERS


def observed(path, courses):
    data = Dataset(courses=courses)
    with open(path, newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            start = row["start_time_DI"].strip()
            if not start:
                continue
            cid = ID_PREFIX + row["course_id_DI"].strip()
            assert cid in courses
            q = quarter_index(start)
            events = data.events.setdefault(row["userid_DI"].strip(), {})
            events[cid] = min(q, events.get(cid, q))
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-holdout", required=True, action="store_true")
    args = parser.parse_args()
    path = run._verify_default_data()
    out = path.parents[1] / "observed-only.json"
    if out.exists():
        parser.error("This sensitivity analysis has already been run.")
    ds = observed(path, load(path).courses)
    stamp = datetime.now(timezone.utc).isoformat()
    with out.open("x") as f:
        result = run.evaluate(ds, HOLDOUT_QUARTERS, compare=True)
        result["run"] = dict(condition="observed dates only", utc=stamp, pairs=ds.n_rows,
                             code_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                             data_hash=hashlib.sha256(path.read_bytes()).hexdigest())
        json.dump(result, f, indent=2)
        f.write("\n")
    print("Saved observed-only analysis of", result["info"]["queries"], "queries")


if __name__ == "__main__":
    main()
