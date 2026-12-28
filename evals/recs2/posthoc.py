"""Exploratory, after the single unseen run (no retuning): why does the population
reference tie the cohort ranker on the new simulated catalogues?

  python3 -m evals.recs2.posthoc

It asks two things of the same 12 catalogues: how much of each learner's future
lies outside the app's eligible pool (courses with no lesson the learner can
start), and how the reference scores when held to that same pool. Aggregates only.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from random import Random
from statistics import mean

from evals.recs import baselines, metrics, population, runner, world
from evals.recs2 import sim
from evals.recs2.signals import Cohort
from learning import cohort, recommend as original

HERE = Path(__file__).resolve().parent


def main():
    rows, by = [], defaultdict(lambda: defaultdict(list))
    for n in range(sim.CATALOGUES):
        wc, pc = sim.config(n)
        w = world.build_world(wc)
        people = population.build_population(w, pc)
        reference = baselines.make_rec_hybrid(runner.observed_counts(people))
        crowd = Cohort(w.catalog, people)
        per = defaultdict(list)
        for i, p in enumerate(people):
            state = p["state"]
            pool = set(original.recommend(w.catalog, state, len(w.catalog)))
            total = sum(p["gains"].values())
            outside = sum(g for c, g in p["gains"].items() if c not in pool) / total
            full = reference(w.catalog, state, len(w.catalog))
            held = [c for c in full if c in pool][:3]
            mine = cohort.recommend(crowd.attach(w.catalog, i), state)
            values = dict(outside=outside, reference=metrics.ndcg_at_k(full[:3], p["gains"]),
                          reference_in_pool=metrics.ndcg_at_k(held, p["gains"]),
                          cohort=metrics.ndcg_at_k(mine, p["gains"]))
            for k, v in values.items():
                per[k].append(v)
                by[p["cohort"]][k].append(v)
        rows.append({k: mean(v) for k, v in per.items()})
    rng = Random(211226)
    draws = [rng.choices(range(len(rows)), k=len(rows)) for _ in range(10000)]

    def paired(a, b):
        diffs = [r[a] - r[b] for r in rows]
        samples = sorted(sum(diffs[i] for i in d) / len(rows) for d in draws)
        return dict(delta=mean(diffs), interval=[samples[249], samples[9749]], wins=sum(d > 0 for d in diffs))
    out = dict(note="exploratory, computed after the single unseen run; nothing was retuned",
               overall={k: mean(r[k] for r in rows) for k in rows[0]},
               paired={"cohort - reference_in_pool": paired("cohort", "reference_in_pool"),
                       "cohort - reference": paired("cohort", "reference")},
               by_cohort={c: {k: mean(v) for k, v in d.items()} for c, d in by.items()})
    (HERE / "posthoc.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
