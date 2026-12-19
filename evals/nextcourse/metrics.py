"""Ranking metrics with binary relevance and a student-grouped paired bootstrap."""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

K = 3
W = [1.0 / math.log2(i + 2) for i in range(K)]


def score_ranking(ranked, targets, candidates, k=K) -> dict:
    """Invalid (non-candidate) and duplicate IDs use a slot and score zero."""
    ranked = list(ranked)[:k] if isinstance(ranked, (list, tuple)) else []
    seen, rel, invalid = set(), [], 0
    for cid in ranked:
        valid = isinstance(cid, str) and cid in candidates and cid not in seen
        invalid += not valid
        rel.append(1 if valid and cid in targets else 0)
        if isinstance(cid, str):
            seen.add(cid)
    dcg = sum(r * W[i] for i, r in enumerate(rel))
    ideal = min(len(targets), k)
    idcg = sum(W[:ideal])
    hits = sum(rel)
    return {"ndcg@3": dcg / idcg if idcg else 0.0, "hit@3": float(hits > 0),
            "recall@3": hits / ideal if ideal else 0.0, "invalid": invalid}


def random_expectation(n_cands: int, n_targets: int, k=K) -> dict:
    if n_cands == 0 or n_targets == 0:
        return {"ndcg@3": 0.0, "hit@3": 0.0, "recall@3": 0.0, "invalid": 0}
    kk = min(k, n_cands)
    p_miss = math.comb(n_cands - n_targets, kk) / math.comb(n_cands, kk)
    p = n_targets / n_cands
    ideal = min(n_targets, k)
    return {"ndcg@3": p * sum(W[:kk]) / sum(W[:ideal]), "hit@3": 1 - p_miss,
            "recall@3": kk * p / ideal, "invalid": 0}


class Bootstrap:
    """Fixed student-cluster draws shared by every method, so differences are paired."""

    def __init__(self, students, resamples=1000, seed=20261218):
        groups = defaultdict(list)
        for i, s in enumerate(students):
            groups[s].append(i)
        self.keys = list(groups)
        self.idx = [np.asarray(groups[s]) for s in self.keys]
        self.counts = np.array([len(ix) for ix in self.idx], dtype=float)
        rng = np.random.default_rng(seed)
        self.draws = rng.integers(0, len(self.keys), size=(resamples, len(self.keys)))
        self.n = len(students)

    def _cluster_sums(self, values):
        a = np.asarray(values, dtype=float)
        return np.array([a[ix].sum() for ix in self.idx])

    def summary(self, values) -> dict:
        a = np.asarray(values, dtype=float)
        sums = self._cluster_sums(a)
        boot = sums[self.draws].sum(axis=1) / self.counts[self.draws].sum(axis=1)
        return {"mean": float(a.mean()), "lo": float(np.percentile(boot, 2.5)),
                "hi": float(np.percentile(boot, 97.5))}

    def paired(self, a, b) -> dict:
        return self.summary(np.asarray(a, float) - np.asarray(b, float))
