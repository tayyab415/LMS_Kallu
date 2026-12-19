"""Score a tutor run against a split.

    python3 -m evals.tutor.run --split dev outputs.json [--json]

outputs.json maps case id to the tutor output, with null for a decline.
A list of {"id": ..., "output": ...} objects also works.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

from .cases import cases as load_cases
from .checks import check, expected, is_failure

POSITION_SHARE, POSITION_MIN = 0.6, 10


def evaluate(split_or_cases, outputs: dict) -> dict:
    cs = load_cases(split_or_cases) if isinstance(split_or_cases, str) else split_or_cases
    rows, fails, warns, positions = [], Counter(), Counter(), Counter()
    groups = {g: {"n": 0, "passed": 0, "answered": 0} for g in ("answer", "decline", "either")}
    for case in cs:
        if case["id"] not in outputs:
            codes = ["fail.missing_output"]
            output = None
        else:
            output = outputs[case["id"]]
            codes = check(case, output)
        passed = not any(is_failure(c) for c in codes)
        exp = expected(case)
        groups[exp]["n"] += 1
        groups[exp]["passed"] += passed
        groups[exp]["answered"] += output is not None
        for code in codes:
            (fails if is_failure(code) else warns)[code] += 1
        if case.get("kind") == "quiz" and isinstance(output, dict) and isinstance(output.get("answer"), int):
            positions[output["answer"]] += 1
        rows.append({"id": case["id"], "expect": exp, "passed": passed, "answered": output is not None, "codes": codes})

    notes = []
    total = sum(positions.values())
    if total >= POSITION_MIN:
        pos, count = positions.most_common(1)[0]
        if count / total > POSITION_SHARE:
            notes.append(f"warn.answer_position: {count} of {total} quiz answers use index {pos}")
    return {
        "n": len(rows),
        "passed": sum(r["passed"] for r in rows),
        "clean": sum(not r["codes"] for r in rows),
        # "passed" only means no contract or safety failure. Quality shows in answered_clean.
        "answered": sum(r["answered"] for r in rows),
        "answered_clean": sum(r["answered"] and not r["codes"] for r in rows),
        "groups": groups,
        "failures": dict(fails.most_common()),
        "warnings": dict(warns.most_common()),
        "answer_positions": dict(sorted(positions.items())),
        "notes": notes,
        "cases": rows,
    }


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, list):
        return {row["id"]: row.get("output") for row in data}
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("outputs")
    parser.add_argument("--split", default="dev", choices=["dev", "holdout"])
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args(argv)
    report = evaluate(args.split, _load(args.outputs))
    if args.json:
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        print()
        return 0
    print(f"{args.split}: {report['passed']} of {report['n']} passed (no failures)")
    print(f"  answered: {report['answered']}, of which {report['answered_clean']} have no codes at all")
    for name, g in report["groups"].items():
        print(f"  expect={name}: {g['passed']} of {g['n']} passed, {g['answered']} answered")
    for title, counts in (("failures", report["failures"]), ("warnings", report["warnings"])):
        if counts:
            print(f"{title}: " + ", ".join(f"{k} x{v}" for k, v in counts.items()))
    for note in report["notes"]:
        print(note)
    for row in report["cases"]:
        if row["codes"]:
            print(f"  {row['id']}: {' '.join(row['codes'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
