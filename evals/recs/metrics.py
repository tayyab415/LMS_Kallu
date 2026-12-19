"""Ranking metrics, paired uncertainty and an sklearn cross-check.

NDCG uses linear gains and a log2(rank + 1) discount, which matches
sklearn.metrics.ndcg_score, so the two can be compared row by row.
"""
from __future__ import annotations

import math
import random

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None


def _topk(ranked, k):
    out = []
    for c in ranked[: k * 4] if isinstance(ranked, list) else []:
        if isinstance(c, str) and c not in out:
            out.append(c)
    return out[:k]


def dcg(gains):
    return sum(g / math.log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranked, gains, k=3):
    top = _topk(ranked, k)
    ideal = dcg(sorted(gains.values(), reverse=True)[:k])
    return dcg([gains.get(c, 0) for c in top]) / ideal if ideal > 0 else 0.0


def recall_at_k(ranked, relevant, k=3):
    rel = set(relevant)
    return len(set(_topk(ranked, k)) & rel) / len(rel) if rel else 0.0


def hit_at_k(ranked, relevant, k=3):
    return 1.0 if set(_topk(ranked, k)) & set(relevant) else 0.0


def mrr_at_k(ranked, target, k=3):
    top = _topk(ranked, k)
    return 1.0 / (top.index(target) + 1) if target in top else 0.0


def rank_metrics(ranked, future, gains, k=3):
    return {
        "ndcg": ndcg_at_k(ranked, gains, k),
        "recall": recall_at_k(ranked, future, k),
        "hit": hit_at_k(ranked, future, k),
        "next_hit": hit_at_k(ranked, future[:1], k),
        "mrr": mrr_at_k(ranked, future[0], k),
    }


def sklearn_ndcg(ranked, gains, universe, k=3):
    """NDCG via sklearn for a full-length valid list; None if unavailable."""
    try:
        from sklearn.metrics import ndcg_score
    except Exception:
        return None
    pos = {c: i for i, c in enumerate(ranked)}
    y_true = [[gains.get(c, 0) for c in universe]]
    y_score = [[(len(ranked) - pos[c]) if c in pos else -1.0 for c in universe]]
    return float(ndcg_score(y_true, y_score, k=k))


# ---- uncertainty ------------------------------------------------------------
class Bootstrap:
    """One shared resample index so every comparison is paired across learners."""

    def __init__(self, n, B=2000, seed=99):
        self.n, self.B = n, B
        if np is not None:
            self.idx = np.random.default_rng(seed).integers(0, n, size=(B, n)) if n else None
        else:
            rng = random.Random(seed)
            self.B = min(B, 500)
            self.idx = [[rng.randrange(n) for _ in range(n)] for _ in range(self.B)] if n else None

    def ci(self, values):
        vals = [v for v in values]
        if not vals or self.idx is None:
            return None, None, None
        mean = sum(vals) / len(vals)
        if np is not None:
            arr = np.asarray(vals, dtype=float)
            means = arr[self.idx].mean(axis=1)
            lo, hi = np.percentile(means, [2.5, 97.5])
            return mean, float(lo), float(hi)
        means = sorted(sum(vals[i] for i in row) / len(row) for row in self.idx)
        return mean, means[int(0.025 * len(means))], means[int(0.975 * len(means)) - 1]


def ci_any(values, seed=99, B=2000):
    """Bootstrap CI for a metric whose rows differ from the learner set."""
    vals = [v for v in values if v is not None]
    if not vals:
        return None, None, None
    return Bootstrap(len(vals), B, seed).ci(vals)


def sign_test(diffs):
    """Exact two-sided sign test, ties dropped."""
    w = sum(1 for d in diffs if d > 1e-12)
    l = sum(1 for d in diffs if d < -1e-12)
    n = w + l
    if n == 0:
        return w, l, 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(w, l) + 1)) / 2 ** n
    return w, l, min(1.0, 2 * tail)


def coverage(lists, catalog_ids, k=3):
    counts = {}
    slots = 0
    for r in lists:
        for c in _topk(r, k):
            if c in catalog_ids:
                counts[c] = counts.get(c, 0) + 1
                slots += 1
    return {
        "coverage": len(counts) / len(catalog_ids) if catalog_ids else 0.0,
        "concentration": (max(counts.values()) / slots) if slots else 0.0,
    }
