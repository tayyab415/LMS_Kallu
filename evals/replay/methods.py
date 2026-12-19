"""Baselines and the product adapter. All see the same candidates and k; prefix always excluded."""
from __future__ import annotations

import copy
import importlib
from collections import Counter
from typing import Callable

from .data import Dataset, tie_key, to_contract_course
from .split import FitData, Query


def _rank(cands, score) -> list[str]:
    return sorted(cands, key=lambda c: (*(-s for s in score(c)), tie_key(c)))


def popularity(q: Query, ds: Dataset, f: FitData, k: int) -> list[str]:
    return _rank(q.candidates, lambda c: (f.course_count[c], f.disc_count[ds.courses[c].discipline]))[:k]


def recent_popularity(q: Query, ds: Dataset, f: FitData, k: int) -> list[str]:
    return _rank(q.candidates, lambda c: (f.recent_course_count[c],
                                          f.recent_disc_count[ds.courses[c].discipline]))[:k]


def history_discipline(q: Query, ds: Dataset, f: FitData, k: int) -> list[str]:
    hist = Counter(ds.courses[c].discipline for c in q.prefix)
    return _rank(q.candidates, lambda c: (hist[ds.courses[c].discipline], f.course_count[c],
                                          f.disc_count[ds.courses[c].discipline]))[:k]


def discipline_transition(q: Query, ds: Dataset, f: FitData, k: int) -> list[str]:
    probs: dict[str, Counter] = {}
    for d, row in f.transitions.items():
        tot = sum(row.values())
        probs[d] = Counter({d2: n / tot for d2, n in row.items()}) if tot else Counter()
    prefix_d = [ds.courses[c].discipline for c in q.prefix]

    def score(c):
        d2 = ds.courses[c].discipline
        return (sum(probs.get(d, Counter())[d2] for d in prefix_d), f.course_count[c], f.disc_count[d2])
    return _rank(q.candidates, score)[:k]


def new_runs_first(q: Query, ds: Dataset, f: FitData, k: int) -> list[str]:
    """A1: scheduled launches at q first (catalog metadata known in advance), then popularity."""
    return _rank(q.candidates, lambda c: (int(ds.courses[c].start_q == q.quarter), f.course_count[c],
                                          f.disc_count[ds.courses[c].discipline]))[:k]


def history_discipline_new_runs(q: Query, ds: Dataset, f: FitData, k: int) -> list[str]:
    """A1: scheduled launches at q first, then history_discipline order."""
    hist = Counter(ds.courses[c].discipline for c in q.prefix)
    return _rank(q.candidates, lambda c: (int(ds.courses[c].start_q == q.quarter), hist[ds.courses[c].discipline],
                                          f.course_count[c], f.disc_count[ds.courses[c].discipline]))[:k]


def make_oracle(future: Counter):
    """LEAKY reference: ranks by registrations at q itself."""
    def oracle_quarter_popularity(q: Query, ds: Dataset, f: FitData, k: int) -> list[str]:
        return _rank(q.candidates, lambda c: (future[c],))[:k]
    return oracle_quarter_popularity


BASELINES: dict[str, Callable] = {
    "popularity": popularity,
    "recent_popularity": recent_popularity,
    "history_discipline": history_discipline,
    "discipline_transition": discipline_transition,
    "new_runs_first": new_runs_first,                            # amendment A1
    "history_discipline_new_runs": history_discipline_new_runs,  # amendment A1
}


def build_state(q: Query, ds: Dataset, condition: str) -> dict:
    state = {"enrolled": list(q.prefix)}
    if condition == "interests":
        seen: list[str] = []
        for c in q.prefix:
            s = ds.courses[c].skill
            if s not in seen:
                seen.append(s)
        state["interests"] = seen
    elif condition != "history_only":
        raise ValueError(condition)
    return state


def build_catalog(q: Query, ds: Dataset, cache: dict) -> list[dict]:
    ids = sorted(set(q.candidates) | set(q.prefix), key=tie_key)
    out = []
    for cid in ids:
        if cid not in cache:
            cache[cid] = to_contract_course(ds.courses[cid])
        out.append(copy.deepcopy(cache[cid]))
    return out


def load_product():
    """Return learning.recommend.recommend, or (None, reason) if it cannot be imported."""
    try:
        mod = importlib.import_module("learning.recommend")
        fn = getattr(mod, "recommend")
        return fn, None
    except Exception as exc:  # product not ready yet is a normal state for dev runs
        return None, f"{type(exc).__name__}: {exc}"
