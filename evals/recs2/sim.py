"""Simulated learners: the cohort ranker against the previous ranker and the population reference.

  python3 -m evals.recs2.sim dev                      # the 540 development profiles
  python3 -m evals.recs2.sim assess --out FILE        # 12 new catalogues; once, after the freeze

Signals for each learner come from the other learners' observed histories only
(signals.py). No hidden field and no held-out future reaches a ranker. The recs
holdout split is never built. Aggregates only.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import mean

from evals.profiles.rank import check_picks, overlap
from evals.recs import baselines, metrics, population, rules, runner, splits, world
from evals.recs2 import controls
from evals.recs2.signals import Cohort
from learning import cohort, recommend as original, routing

HERE = Path(__file__).resolve().parent
WORLD_SEED, LEARNER_SEED, CATALOGUES = 21122100, 22122100, 12
USED_WORLD = {7, 90417, 20261218, *range(18122060, 18122072)}
USED_LEARNER = {8, 90418, 1218001, *range(19122060, 19122072)}
SYSTEMS = ("cohort", "previous", "population_reference", "no_activity", "no_interests",
           "signals_shuffled", "counts_alone")
APP = ("cohort", "previous", "no_activity", "no_interests", "signals_shuffled")
MEASURES = ("ndcg", "hit", "next_hit", "interest_recall")


def config(n):
    """Same shapes as profiles/RANKING.md, new seeds."""
    i = n % 3
    assert WORLD_SEED + n not in USED_WORLD and LEARNER_SEED + n not in USED_LEARNER
    return (world.WorldConfig(seed=WORLD_SEED + n, n_domains=(6, 8, 10)[i], n_courses=(22, 30, 38)[i],
                              cross_domain_p=(.10, .18, .26)[i]),
            population.PopulationConfig(seed=LEARNER_SEED + n, n_per_cohort=24,
                                        noise_scale=1.15 if n % 2 else 1.))


def one(w, learners):
    catalogue = w.catalog
    lessons = [l for c in catalogue for l in c["lessons"]]
    counts = runner.observed_counts(learners)
    reference = baselines.make_rec_hybrid(counts)
    popular = baselines.make_rec_popularity(counts)
    crowd = Cohort(catalogue, learners)
    before = w.fingerprint(), population.population_fingerprint(learners)
    failures, flags, plans = Counter(), Counter(), 0
    by_system, by_cohort, choices = defaultdict(list), defaultdict(list), []
    for i, person in enumerate(learners):
        state = person["state"]
        with_signals = crowd.attach(catalogue, i)
        frozen = json.dumps(with_signals, sort_keys=True)
        ev = rules.Evidence(lessons, state)
        likes = set(state.get("interests", []))
        permitted = original.recommend(catalogue, state, len(catalogue))
        options = likes & {s for k in permitted for s in w.course_index[k]["skills"]}
        mine = cohort.recommend(with_signals, state)
        ranked = {
            "cohort": mine,
            "previous": routing.recommend(catalogue, state),
            "population_reference": reference(catalogue, state),
            "no_activity": cohort.recommend(with_signals, dict(state, activity=[])),
            "no_interests": cohort.recommend(with_signals, dict(state, interests=[])),
            "signals_shuffled": controls.recommend(with_signals, state),
            "counts_alone": popular(catalogue, state),
        }
        if mine != cohort.recommend(with_signals, state):
            failures["nondeterminism"] += 1
        if not set(mine) <= set(permitted):
            failures["eligibility"] += 1
        if mine:
            hidden = cohort.recommend(with_signals, dict(state, hidden=mine[:1]))
            if mine[0] in hidden or not set(hidden) <= set(permitted):
                failures["hidden"] += 1
        if cohort.recommend(catalogue, state) != ranked["previous"]:
            failures["changed_without_signals"] += 1
        for role in person["contexts"]:
            c = w.course_index[role["course"]]
            route = cohort.plan(c, state, role["budget"], catalog=catalogue)
            problems, _, _ = rules.check_plan(c, state, role["budget"], route, lessons)
            failures.update(p[0] for p in problems)
            spam = rules.seek_perturb(c, state)
            if route != cohort.plan(c, spam, role["budget"], catalog=catalogue):
                failures["plan_seek"] += 1
            if mine != cohort.recommend(with_signals, spam):
                failures["rank_seek"] += 1
            plans += 1
        if json.dumps(with_signals, sort_keys=True) != frozen:
            failures["input_mutation"] += 1
        for name, order in ranked.items():
            problems = check_picks(w, state, order, ev)
            if name in APP:
                failures.update(f"{name}.{code}" for code in problems)
            else:
                flags.update(f"{name}.{code}" for code in problems)
            found = {s for cid in order for s in w.course_index[cid]["skills"]}
            m = metrics.rank_metrics(order, person["future"], person["gains"])
            m["interest_recall"] = len(options & found) / len(options) if options else None
            by_system[name].append(m)
            by_cohort[person["cohort"], name].append(m["ndcg"])
        choices.append(ranked)
    if before != (w.fingerprint(), population.population_fingerprint(learners)):
        failures["input_mutation"] += 1

    def summary(rows):
        out = {}
        for key in MEASURES:
            values = [r[key] for r in rows if r[key] is not None]
            out[key] = mean(values) if values else None
        return out
    ids = sorted(w.course_index)
    return dict(world=before[0], population=before[1], learners=len(learners), plans=plans,
                failures=dict(failures), reference_flags=dict(flags),
                by_system={k: summary(v) | metrics.coverage([c[k] for c in choices], ids) for k, v in by_system.items()},
                by_cohort={c: {n: mean(by_cohort[c, n]) for n in SYSTEMS[:3]} for c in population.COHORTS},
                prediction_hash=sha256(json.dumps(choices, sort_keys=True).encode()).hexdigest())


def paired(rows):
    """Resample whole catalogues: 10,000 draws, seed 211226."""
    rng = Random(211226)
    n = len(rows)
    draws = [rng.choices(range(n), k=n) for _ in range(10000)]
    out = {}
    for other in SYSTEMS[1:]:
        out[other] = {}
        for key in ("ndcg", "hit"):
            diffs = [r["by_system"]["cohort"][key] - r["by_system"][other][key] for r in rows]
            samples = sorted(sum(diffs[i] for i in d) / n for d in draws)
            out[other][key] = dict(delta=mean(diffs), interval=[samples[249], samples[9749]],
                                   wins=sum(d > 0 for d in diffs), catalogues=n)
    return out


def assess():
    _, dev, seen, _ = splits.load_split("dev")
    known = tuple(set() for _ in range(3))
    overlap(seen, known)
    labels = set(dev.course_index)
    from evals.profiles import rank as earlier
    for n in range(12):  # the 12 catalogues scored on 19 Dec: built only to count overlap
        wc, pc = earlier.config(n)
        w = world.build_world(wc)
        overlap(population.build_population(w, pc), known)
        labels.update(w.course_index)
    shared, rows = Counter(), []
    for n in range(CATALOGUES):
        wc, pc = config(n)
        w = world.build_world(wc)
        people = population.build_population(w, pc)
        shared.update(overlap(people, known))
        shared["course_ids"] += len(labels & w.course_index.keys())
        labels.update(w.course_index)
        rows.append(one(w, people))
        print(n + 1, "of", CATALOGUES, "hard failures", rows[-1]["failures"], flush=True)
    totals = {name: {k: mean(r["by_system"][name][k] for r in rows)
                     for k in (*MEASURES, "coverage", "concentration")} for name in SYSTEMS}
    failures, flags = Counter(), Counter()
    for r in rows:
        failures.update(r["failures"])
        flags.update(r["reference_flags"])
    return dict(protocol="recs2-v1", world_seeds=[WORLD_SEED, WORLD_SEED + CATALOGUES - 1],
                learner_seeds=[LEARNER_SEED, LEARNER_SEED + CATALOGUES - 1],
                learners=sum(r["learners"] for r in rows), plans=sum(r["plans"] for r in rows),
                overlap_with_earlier_samples=dict(shared), metrics=totals, paired=paired(rows),
                hard_failures=dict(failures), hard_failure_total=sum(failures.values()),
                reference_flags=dict(flags),
                cohorts={c: {n: mean(r["by_cohort"][c][n] for r in rows) for n in SYSTEMS[:3]}
                         for c in population.COHORTS},
                catalogues=rows)


def show(metrics_by_system):
    for name in SYSTEMS:
        m = metrics_by_system[name]
        recall = m["interest_recall"]
        print(f"{name:22} nDCG@3 {m['ndcg']:.4f}  hit@3 {m['hit']:.4f}  interests {recall:.3f}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("dev", "assess"))
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if not __debug__:
        p.error("Requires assertions")
    if a.mode == "dev":
        _, w, people, _ = splits.load_split("dev")
        r = one(w, people)
        show(r["by_system"])
        print("hard failures", r["failures"], "reference flags", r["reference_flags"], "plans", r["plans"])
        if a.out:
            a.out.write_text(json.dumps(r, indent=1) + "\n")
    else:
        if not a.out or a.out.exists():
            p.error("the new catalogues are scored once: give a fresh --out path")
        out = assess()
        with a.out.open("x") as fh:
            json.dump(out, fh, indent=1)
            fh.write("\n")
        show(out["metrics"])
        for other, v in out["paired"].items():
            print(f"cohort - {other:22} nDCG@3 {v['ndcg']['delta']:+.4f} {v['ndcg']['interval']} wins {v['ndcg']['wins']}"
                  f"  hit@3 {v['hit']['delta']:+.4f} {v['hit']['interval']}")
        print("hard failures", out["hard_failure_total"], out["hard_failures"], "reference flags", out["reference_flags"])


if __name__ == "__main__":
    main()
