"""Development-only tuning of the four cohort weights (protocol recs2-v1, section 6).

  python3 -m evals.recs2.tune cache    # build .local/recs2/*.pkl from development data
  python3 -m evals.recs2.tune grid     # score the grid, write tuning.json

Development data only: OULAD 2013 runs, the 540 simulated development profiles
and the Canvas tune half. The 2014B runs, the new catalogues, the Canvas check
half and every sealed split are never built here. Aggregates only.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import pickle  # noqa: E402
import statistics  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

from learning import cohort  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = ROOT / ".local" / "recs2"
OULAD_TUNE = ("AAA-2013J", "BBB-2013B", "BBB-2013J", "DDD-2013B", "DDD-2013J",
              "EEE-2013J", "FFF-2013B", "FFF-2013J", "GGG-2013J")
OULAD_HELD_OUT = ("BBB-2014B", "CCC-2014B", "DDD-2014B", "EEE-2014B", "FFF-2014B", "GGG-2014B")
# Stage 1 (stored in tuning-stage1.json) scored trust .2-.5, calm 2-6, settled 0-.5 and
# near 0-1.5 with related-list membership unweighted by rank. Stage 2 (PROTOCOL A1 and A2)
# fixes settled at .25, weights the related list by rank and searches around the stage 1 optimum.
GRID = {"trust": (.3, .4, .5), "calm": (4., 6., 8.), "settled": (.25,), "near": (2., 3., 4., 6.)}
W = [1. / math.log2(i + 2) for i in range(3)]


# ------------------------------------------------------------------ caches

def cache_oulad():
    from evals.nextcourse import data as D
    out = []
    for g in D.iter_groups(D.load_split("dev"), runs=list(OULAD_TUNE)):
        assert g.run in OULAD_TUNE and not g.run.endswith("2014B")
        for case in g.cases:
            pool, rows = cohort.rows(g.catalog, case.state)
            ids = list(pool)
            assert set(ids) == set(case.candidates)
            out.append(dict(
                base=np.array([pool[i][0] for i in ids]), found=np.array([pool[i][1] for i in ids]),
                n=np.array([rows[i]["learners"] for i in ids]), r=np.array([rows[i]["recent"] for i in ids]),
                near=np.array([rows[i]["near"] for i in ids]),
                known=np.array([rows[i]["known"] for i in ids], bool),
                y=np.array([i in case.targets for i in ids], bool), ideal=min(len(case.targets), 3),
                sample=(pool, rows) if len(out) % 500 == 0 else None))
        print(g.run, g.cutoff, len(out), file=sys.stderr, flush=True)
    return out


def cache_sim():
    from evals.recs import baselines, metrics, splits
    from evals.recs.runner import observed_counts
    from evals.recs2.signals import Cohort
    from learning import routing
    _, w, people, _ = splits.load_split("dev")
    crowd = Cohort(w.catalog, people)
    hybrid = baselines.make_rec_hybrid(observed_counts(people))
    out = []
    for i, p in enumerate(people):
        pool, rows = cohort.rows(crowd.attach(w.catalog, i), p["state"])
        out.append(dict(pool=pool, rows=rows, gains=p["gains"], future=p["future"], cohort=p["cohort"],
                        previous=metrics.ndcg_at_k(routing.recommend(w.catalog, p["state"]), p["gains"]),
                        hybrid=metrics.ndcg_at_k(hybrid(w.catalog, p["state"]), p["gains"])))
    return out


def cache_canvas():
    from evals.recs2 import canvas
    from evals.replay import metrics, protocol
    from evals.replay.methods import BASELINES
    out = []
    for ds, f, qq, catalog, state in canvas.cases("tune"):
        pool, rows = cohort.rows(catalog, state)
        rule = BASELINES["history_discipline_new_runs"](qq, ds, f, protocol.K)
        out.append(dict(pool=pool, rows=rows, targets=set(qq.targets), ideal=min(len(qq.targets), 3),
                        rule=metrics.score_ranking(rule, qq.targets, set(qq.candidates), protocol.K)["ndcg@k"]))
    return out


CACHES = {"oulad": cache_oulad, "sim": cache_sim, "canvas": cache_canvas}


def load(name):
    with open(CACHE / f"{name}-tune.pkl", "rb") as fh:
        return pickle.load(fh)


# ----------------------------------------------------------------- scoring

def oulad_scores(c, trust, calm, settled, near):
    """numpy copy of `cohort.blend`, checked against it in `agree`."""
    p = np.exp((c["base"] - c["base"].max()) / calm)
    p /= p.sum()
    known = c["known"]
    q = np.ones(len(p))
    if known.any():
        g = np.log1p(c["r"]) - settled * np.log1p(c["n"]) + near * c["near"]
        q[known] = np.exp(g[known] - g[known].max())
        q[~known] = q[known].mean()
    q /= q.sum()
    t = trust * known.mean() ** 2
    return (1 - t) * p + t * q


def agree(cases, **w):
    """The numpy copy must choose what the product code chooses."""
    n = 0
    for c in cases:
        if c["sample"]:
            pool, rows = c["sample"]
            real = cohort.pick(pool, cohort.blend(pool, rows, **w), 3)
            ids = list(pool)
            s = oulad_scores(c, **w)
            fast = [ids[i] for i in sorted(range(len(ids)), key=lambda i: (-s[i], -c["found"][i]))[:3]]
            assert set(real) == set(fast), (real, fast)
            n += 1
    return n


def oulad_ndcg(cases, **w):
    total = 0.
    for c in cases:
        s = oulad_scores(c, **w)
        top = np.lexsort((-c["found"], -s))[:3]
        total += sum(W[i] for i, j in enumerate(top) if c["y"][j]) / sum(W[:c["ideal"]])
    return total / len(cases)


def sim_ndcg(cases, **w):
    from evals.recs import metrics
    return statistics.mean(metrics.ndcg_at_k(cohort.pick(c["pool"], cohort.blend(c["pool"], c["rows"], **w), 3),
                                             c["gains"]) for c in cases)


def canvas_ndcg(cases, **w):
    total = 0.
    for c in cases:
        top = cohort.pick(c["pool"], cohort.blend(c["pool"], c["rows"], **w), 3)
        total += sum(W[i] for i, cid in enumerate(top) if cid in c["targets"]) / sum(W[:c["ideal"]])
    return total / len(cases)


def grid():
    oulad, sim, canvas = load("oulad"), load("sim"), load("canvas")
    refs = {
        # recent_trend is the best control on dev (nextcourse README); same ordering rule here.
        "oulad": float(np.mean([sum(W[i] for i, j in enumerate(np.lexsort((-c["n"], -c["r"]))[:3]) if c["y"][j])
                                / sum(W[:c["ideal"]]) for c in oulad])),
        "sim": statistics.mean(c["hybrid"] for c in sim),
        "canvas": statistics.mean(c["rule"] for c in canvas),
    }
    before = {"oulad": oulad_ndcg(oulad, trust=0., calm=4., settled=0., near=0.),
              "sim": statistics.mean(c["previous"] for c in sim),
              "canvas": canvas_ndcg(canvas, trust=0., calm=4., settled=0., near=0.)}
    rows = []
    keys = list(GRID)
    for values in itertools.product(*(GRID[k] for k in keys)):
        w = dict(zip(keys, values))
        score = {"oulad": oulad_ndcg(oulad, **w), "sim": sim_ndcg(sim, **w), "canvas": canvas_ndcg(canvas, **w)}
        margin = {k: score[k] - refs[k] for k in score}
        rows.append(dict(weights=w, ndcg=score, margin=margin, mean_margin=statistics.mean(margin.values())))
        print(json.dumps(rows[-1]), file=sys.stderr, flush=True)
    positive = [r for r in rows if all(v > 0 for v in r["margin"].values())]
    best = max(positive or rows, key=lambda r: (round(r["mean_margin"], 6), -json.dumps(r["weights"]).__len__()))
    checked = agree(oulad, **best["weights"])
    return dict(protocol="recs2-v1", cases={"oulad": len(oulad), "sim": len(sim), "canvas": len(canvas)},
                oulad_runs=list(OULAD_TUNE), grid=GRID, references=refs, without_signals=before,
                all_positive=len(positive), selected=best, numpy_copy_checked_on=checked,
                top10=sorted(rows, key=lambda r: -r["mean_margin"])[:10], rows=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("cache", "grid"))
    p.add_argument("--only", choices=tuple(CACHES))
    a = p.parse_args()
    if a.mode == "cache":
        CACHE.mkdir(parents=True, exist_ok=True)
        for name, build in CACHES.items():
            if a.only in (None, name):
                data = build()
                with open(CACHE / f"{name}-tune.pkl", "wb") as fh:
                    pickle.dump(data, fh)
                print(name, len(data))
    else:
        out = grid()
        (HERE / "tuning.json").write_text(json.dumps(out, indent=1) + "\n")
        print(json.dumps({k: out[k] for k in ("references", "without_signals", "all_positive", "selected")}, indent=1))


if __name__ == "__main__":
    main()
