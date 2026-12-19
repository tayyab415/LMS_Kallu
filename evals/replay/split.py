"""Build chronological replay queries. See PROTOCOL.md."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from .data import Dataset
from .protocol import MIN_PREFIX


@dataclass(frozen=True)
class Query:
    user: str
    quarter: int
    prefix: tuple[str, ...]      # enrolled before q, oldest first
    targets: frozenset[str]      # chosen at q, open at q, not in prefix
    candidates: tuple[str, ...]  # open at q minus prefix, sorted by id


@dataclass
class QueryStats:
    users_with_event_at_q: int = 0
    with_prefix: int = 0
    dropped_targets_not_open: int = 0
    eligible: int = 0


def build_queries(ds: Dataset, q: int) -> tuple[list[Query], QueryStats]:
    open_ids = sorted(cid for cid, c in ds.courses.items() if c.is_open(q))
    stats = QueryStats()
    queries: list[Query] = []
    for user in sorted(ds.events):
        evs = ds.events[user]
        at_q = [cid for cid, eq in evs.items() if eq == q]
        if not at_q:
            continue
        stats.users_with_event_at_q += 1
        before = sorted(((eq, cid) for cid, eq in evs.items() if eq < q))
        prefix = tuple(cid for _, cid in before)
        if len(prefix) < MIN_PREFIX:
            continue
        stats.with_prefix += 1
        pset = set(prefix)
        targets = frozenset(c for c in at_q if ds.courses[c].is_open(q) and c not in pset)
        stats.dropped_targets_not_open += sum(1 for c in at_q if not ds.courses[c].is_open(q))
        if not targets:
            continue
        cands = tuple(c for c in open_ids if c not in pset)
        queries.append(Query(user, q, prefix, targets, cands))
    stats.eligible = len(queries)
    return queries, stats


@dataclass
class FitData:
    """Everything a baseline may learn, computed only from events strictly before q."""
    q: int
    course_count: Counter
    disc_count: Counter
    recent_course_count: Counter
    recent_disc_count: Counter
    transitions: dict  # d -> Counter(d')


def fit(ds: Dataset, q: int) -> FitData:
    cc, dc, rcc, rdc = Counter(), Counter(), Counter(), Counter()
    trans: dict = defaultdict(Counter)
    for evs in ds.events.values():
        past = [(eq, cid) for cid, eq in evs.items() if eq < q]
        for eq, cid in past:
            d = ds.courses[cid].discipline
            cc[cid] += 1
            dc[d] += 1
            if eq == q - 1:
                rcc[cid] += 1
                rdc[d] += 1
        for eq_a, a in past:
            for eq_b, b in past:
                if eq_a < eq_b:
                    trans[ds.courses[a].discipline][ds.courses[b].discipline] += 1
    return FitData(q, cc, dc, rcc, rdc, dict(trans))


def future_counts(ds: Dataset, q: int) -> Counter:
    """Registrations AT q. Leaky: only for the oracle reference."""
    out = Counter()
    for evs in ds.events.values():
        for cid, eq in evs.items():
            if eq == q:
                out[cid] += 1
    return out
