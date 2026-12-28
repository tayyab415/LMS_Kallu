"""OULAD next item with the cohort ranker, through the unchanged nextcourse harness.

  python3 -m evals.recs2.oulad tune       # the nine 2013 dev runs; any number of runs
  python3 -m evals.recs2.oulad heldout    # the six 2014B dev runs; once, after the freeze

Only `--split dev` data is ever loaded. The 2014J final split stays sealed: this
script has no way to pass `confirm_holdout`. Aggregates only.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from evals.nextcourse import data as D
from evals.nextcourse import run as R
from evals.nextcourse.methods import CONTROLS
from evals.nextcourse.metrics import Bootstrap, random_expectation, score_ranking
from evals.recs2.tune import OULAD_HELD_OUT, OULAD_TUNE

HERE = Path(__file__).resolve().parent
MINE = "learning.cohort"
SHUFFLED = "evals.recs2.controls"
RUNS = {"tune": OULAD_TUNE, "heldout": OULAD_HELD_OUT}


def replay(which):
    """The nextcourse loop (same cases, fresh JSON copies, same scoring and bootstrap),
    kept per case in memory so the cohort ranker can be paired with every method."""
    rankers = {"product": R.load_ranker(R.PRODUCT), "peer_next": R.load_ranker(R.CANDIDATE),
               "cohort": R.load_ranker(MINE), "cohort_signals_shuffled": R.load_ranker(SHUFFLED)}
    assert all(run.endswith("2013B") or run.endswith("2013J") or run.endswith("2014B") for run in RUNS[which])
    per = defaultdict(lambda: defaultdict(list))
    shown, universe, errors = defaultdict(set), set(), Counter()
    students, modules = [], []
    for g in D.iter_groups(D.load_split("dev"), runs=list(RUNS[which])):
        assert g.run in RUNS[which]
        cat_json = json.dumps(g.catalog, sort_keys=True)
        for case in g.cases:
            students.append(case.student)
            modules.append(g.module)
            universe.update((g.run, i) for i in case.candidates)
            outs = {name: fn(g, case) for name, fn in CONTROLS.items()}
            for name, fn in rankers.items():
                outs[name], err = R._call(fn, cat_json, case.state)
                errors[name] += bool(err)
            for name, out in outs.items():
                for m, v in score_ranking(out, case.targets, case.candidates).items():
                    per[name][m].append(v)
                shown[name].update((g.run, i) for i in out[:3] if i in case.candidates)
            for m, v in random_expectation(len(case.candidates), len(case.targets)).items():
                per["random_expected"][m].append(v)
        print(f"  {g.run} c={g.cutoff}: {len(students)} cases", file=sys.stderr, flush=True)
    bs = Bootstrap(students)
    out = {"protocol": "recs2-v1 on nextcourse-v1 cases", "split": "dev", "runs": list(RUNS[which]),
           "cases": len(students), "learners": len(set(students)), "methods": {}, "paired": {}, "by_module": {},
           "sha256": {name: R.module_sha(name) for name in (R.PRODUCT, R.CANDIDATE, MINE, SHUFFLED)}}
    for name, values in per.items():
        out["methods"][name] = {m: bs.summary(values[m]) for m in ("ndcg@3", "hit@3")}
        if name != "random_expected":
            out["methods"][name].update(hits=int(sum(values["hit@3"])), invalid_slots=int(sum(values["invalid"])),
                                        exceptions=errors[name], coverage=len(shown[name]) / len(universe))
    for name in per:
        if name != "cohort":
            out["paired"][f"cohort - {name}"] = {m: bs.paired(per["cohort"][m], per[name][m])
                                                 for m in ("ndcg@3", "hit@3")}
    for module in sorted(set(modules)):
        ix = [i for i, m in enumerate(modules) if m == module]
        out["by_module"][module] = {"cases": len(ix), **{name: float(np.mean(np.asarray(per[name]["ndcg@3"])[ix]))
                                                         for name in per}}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("which", choices=tuple(RUNS))
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.out.exists():
        p.error("give a fresh --out path")
    out = replay(a.which)
    with a.out.open("x") as fh:
        json.dump(out, fh, indent=2, default=list)
        fh.write("\n")
    for name, r in sorted(out["methods"].items(), key=lambda kv: -kv[1]["ndcg@3"]["mean"]):
        nd = r["ndcg@3"]
        print(f"{name:28} nDCG@3 {nd['mean']:.4f} [{nd['lo']:.4f}, {nd['hi']:.4f}]  hit@3 {r['hit@3']['mean']:.4f}"
              f"  exceptions {r.get('exceptions', 0)}  invalid {r.get('invalid_slots', 0)}")
    for key, v in out["paired"].items():
        nd, hit = v["ndcg@3"], v["hit@3"]
        print(f"{key:36} nDCG@3 {nd['mean']:+.4f} [{nd['lo']:+.4f}, {nd['hi']:+.4f}]"
              f"  hit@3 {hit['mean']:+.4f} [{hit['lo']:+.4f}, {hit['hi']:+.4f}]")


if __name__ == "__main__":
    main()
