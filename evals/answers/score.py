"""Test AUC of the app's answer model, with intervals from resampling whole learners.

    python -m evals.answers.score PREDICTIONS.npz [--also NAME=FILE.npz ...] > evals/answers/test.json

PREDICTIONS.npz is the fitting kernel's output: y_test, u_test and one score column per condition.
--also adds a score file from the earlier study (a `test` array in the same row order) to pair with.
Nothing is fitted or chosen here.
"""
import argparse
import json
import sys

import numpy as np

RESAMPLES, SEED = 2000, 20261228


def auc(y, s):
    order = np.argsort(s, kind="mergesort")
    y, s = y[order].astype(np.float64), s[order]
    starts = np.r_[0, np.flatnonzero(s[1:] != s[:-1]) + 1]
    pos, neg = np.add.reduceat(y, starts), np.add.reduceat(1.0 - y, starts)
    return float((pos * (np.cumsum(neg) - neg + 0.5 * neg)).sum() / (pos.sum() * neg.sum()))


def resampled(y, s, learner, counts):
    """AUC for each resample of learners. counts: (resamples, learners) integer weights."""
    order = np.argsort(s, kind="mergesort")
    y, s, u = y[order].astype(np.float64), s[order], learner[order]
    starts = np.r_[0, np.flatnonzero(s[1:] != s[:-1]) + 1]
    out = np.empty(len(counts))
    for r in range(len(counts)):
        w = counts[r][u].astype(np.float64)
        pos, neg = np.add.reduceat(w * y, starts), np.add.reduceat(w * (1.0 - y), starts)
        out[r] = (pos * (np.cumsum(neg) - neg + 0.5 * neg)).sum() / (pos.sum() * neg.sum())
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("predictions")
    p.add_argument("--also", action="append", default=[])
    args = p.parse_args()
    z = np.load(args.predictions, allow_pickle=False)
    y, users = z["y_test"].astype(np.int64), z["u_test"]
    scores = {k: z[k].astype(np.float64) for k in z.files if k not in ("y_test", "u_test")}
    for extra in args.also:
        name, path = extra.split("=", 1)
        scores[name] = np.load(path, allow_pickle=False)["test"].astype(np.float64)
        assert len(scores[name]) == len(y), name
    uniq, learner = np.unique(users, return_inverse=True)
    rng = np.random.default_rng(SEED)
    counts = np.stack([np.bincount(rng.integers(0, len(uniq), len(uniq)), minlength=len(uniq))
                       for _ in range(RESAMPLES)])
    out = dict(rows=int(len(y)), learners=int(len(uniq)), resamples=RESAMPLES, seed=SEED, models={}, paired=[])
    boots = {}
    for name, s in scores.items():
        boots[name] = b = resampled(y, s, learner, counts)
        out["models"][name] = dict(auc=auc(y, s), lo=float(np.percentile(b, 2.5)), hi=float(np.percentile(b, 97.5)),
                                   # a score of zero is an even chance
                                   right_calls=int(((s >= 0) == (y == 1)).sum()) if s.min() < 0 else None)
        print(name, round(out["models"][name]["auc"], 4), file=sys.stderr, flush=True)
    pairs = [("full", "cold"), ("full", "full_hints"), ("cold", "cold_hints"), ("cold", "cold_rate"),
             ("cold", "cold_skill_rate"), ("class3000_0", "cold"), ("class300_0", "cold"), ("class30_0", "cold")]
    pairs += [("full", n.split("=", 1)[0]) for n in args.also] + [("cold", n.split("=", 1)[0]) for n in args.also]
    for a, b in pairs:
        if a in boots and b in boots:
            d = boots[a] - boots[b]
            out["paired"].append(dict(a=a, b=b, diff=out["models"][a]["auc"] - out["models"][b]["auc"],
                                      lo=float(np.percentile(d, 2.5)), hi=float(np.percentile(d, 97.5))))
    json.dump(out, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
