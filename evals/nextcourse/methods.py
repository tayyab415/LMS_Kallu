"""Control rankers. Each takes (group, case, k) and sees pre-cutoff data only,
except `oracle_window`, which is LEAKY by design and never a baseline."""
from __future__ import annotations

from collections import Counter

import numpy as np


def _rank(case, score, k):
    """Deterministic: score desc, then item ID."""
    return sorted(case.candidates, key=lambda i: (-score(i), i))[:k]


def popularity(g, case, k=3):
    return _rank(case, lambda i: g.learners.get(i, 0), k)


def recent_trend(g, case, k=3):
    return _rank(case, lambda i: (g.recent.get(i, 0) * 1e6 + g.learners.get(i, 0)), k)


def type_affinity(g, case, k=3):
    types = Counter(g.item_type[i] for i, _ in case.history)
    n = sum(types.values()) or 1
    return _rank(case, lambda i: types[g.item_type[i]] / n * 1e6 + g.learners.get(i, 0), k)


def item_item(g, case, k=3, last=10):
    recent = list(dict.fromkeys(i for i, _ in reversed(case.history)))[:last]
    rows = [g.index[i] for i in recent]
    sim = g.cos[rows].sum(axis=0) if rows else np.zeros(len(g.items))
    return _rank(case, lambda i: float(sim[g.index[i]]) * 1e6 + g.recent.get(i, 0), k)


def schedule(g, case, k=3):
    return _rank(case, lambda i: (g.planned[i] == g.week) * 1e9 + g.recent.get(i, 0), k)


def oracle_window(g, case, k=3):
    """LEAKY reference: uses the target window's cohort counts."""
    return _rank(case, lambda i: g.window_counts.get(i, 0), k)


CONTROLS = {
    "popularity": popularity,
    "recent_trend": recent_trend,
    "type_affinity": type_affinity,
    "item_item": item_item,
    "schedule": schedule,
}
LEAKY = {"oracle_window_LEAKY": oracle_window}
