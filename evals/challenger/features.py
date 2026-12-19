"""Prior-only features for the LightFM challenger.

Everything here works on a view of the data truncated at the target quarter q: events strictly
before q, and courses scheduled to start at or before q. Advance registrations
retain a history-only subject with no future schedule or course metadata.
Features are categorical tokens
("disc=education", "age=0"). No user ID ever becomes a token, and no ID is used as a number.
Course IDs appear only as categorical indicators (`took=`, `id=`) in the hybrid variant, and only
when the course already had registrations before the quarter being featurised.
"""
from __future__ import annotations

import bisect
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

from evals.replay.data import Course, Dataset, slug
from evals.replay.split import Query, build_queries

USER_TOKEN_PREFIXES = ("ubias", "hd=", "last=", "n=", "gap=", "took=")
ITEM_TOKEN_PREFIXES = ("ibias", "disc=", "age=", "rem=", "creq=", "greq=", "pop=", "rpop=",
                       "discnew=", "id=")


def truncate(ds: Dataset, q: int) -> Dataset:
    """Events < q, courses starting <= q, and subject-only advance bookings."""
    courses = {cid: c for cid, c in ds.courses.items() if c.start_q <= q}
    events = {}
    for user, evs in ds.events.items():
        kept = {cid: eq for cid, eq in evs.items() if eq < q}
        if kept:
            for cid in kept:
                if cid not in courses:
                    # Registration can predate the scheduled opening. Retain
                    # the known subject for the person's history. Mark it closed
                    # throughout this view's lifetime, including evaluation q.
                    courses[cid] = Course(cid, ds.courses[cid].discipline, q + 1, q + 1)
            events[user] = kept
    return Dataset(courses=courses, events=events)


class CountIndex:
    """Registrations per course by quarter, from one truncated view."""

    def __init__(self, view: Dataset):
        by_course: dict[str, list[int]] = defaultdict(list)
        for evs in view.events.values():
            for cid, eq in evs.items():
                by_course[cid].append(eq)
        self._q = {cid: sorted(v) for cid, v in by_course.items()}
        self.horizon = max((v[-1] for v in self._q.values()), default=None)

    def before(self, cid: str, t: int) -> int:
        return bisect.bisect_left(self._q.get(cid, ()), t)

    def at(self, cid: str, t: int) -> int:
        v = self._q.get(cid, ())
        return bisect.bisect_right(v, t) - bisect.bisect_left(v, t)


def _bin(x: int, edges) -> str:
    for e in edges:
        if x < e:
            return f"<{e}"
    return f">={edges[-1]}"


def item_tokens(c: Course, t: int, counts: CountIndex, cfg: dict, identity: bool) -> dict[str, float]:
    """Features of course c as it looked at the start of quarter t (schedule + counts before t)."""
    d = slug(c.discipline)
    age = t - c.start_q
    if age < 0:
        raise ValueError("course not yet launched at t")
    before = counts.before(c.id, t)
    prev = counts.at(c.id, t - 1)
    new = "1" if age == 0 else "0"
    toks = ["ibias", f"disc={d}", f"age={min(age, 2)}", f"rem={min(max(c.end_q - t, 0), 2)}",
            f"creq={c.course_reqs}", f"greq={c.grade_reqs}",
            f"pop={_bin(before, [1] + cfg['count_bins'])}", f"rpop={_bin(prev, [1] + cfg['count_bins'])}",
            f"discnew={d}|{new}"]
    if identity and before > 0:
        toks.append(f"id={c.id}")
    return {tk: 1.0 for tk in toks}


def user_tokens(prefix: list[tuple[str, int]], t: int, courses: dict[str, Course], cfg: dict,
                took: bool) -> dict[str, float]:
    """Features of a learner at t from their prefix only: [(course id, event quarter)], all < t."""
    if not prefix:
        raise ValueError("empty prefix")
    if any(eq >= t for _, eq in prefix):
        raise ValueError("prefix event at or after t")
    n = len(prefix)
    out: dict[str, float] = {"ubias": 1.0}
    for d, cnt in Counter(slug(courses[c].discipline) for c, _ in prefix).items():
        out[f"hd={d}"] = cnt / n
    last_q = max(eq for _, eq in prefix)
    last = [slug(courses[c].discipline) for c, eq in prefix if eq == last_q]
    for d, cnt in Counter(last).items():
        out[f"last={d}"] = cnt / len(last)
    out[f"n={'1' if n == 1 else '2' if n == 2 else '3-4' if n <= 4 else '5+'}"] = 1.0
    out[f"gap={min(t - last_q, 3)}"] = 1.0
    if took:
        for c, _ in prefix:
            out[f"took={c}"] = 1.0 / n
    return out


@dataclass
class Vocab:
    index: dict[str, int] = field(default_factory=dict)
    frozen: bool = False
    dropped: Counter = field(default_factory=Counter)  # token family -> unseen tokens dropped at transform

    def add(self, toks) -> None:
        if self.frozen:
            raise RuntimeError("vocab frozen")
        for tk in toks:
            self.index.setdefault(tk, len(self.index))

    def matrix(self, rows: list[dict[str, float]]) -> sp.csr_matrix:
        """Rows L1-normalised. Tokens never seen in training rows are dropped and counted."""
        data, ind, ptr = [], [], [0]
        for r in rows:
            kept = [(self.index[tk], w) for tk, w in r.items() if tk in self.index]
            for tk in r:
                if tk not in self.index:
                    self.dropped[tk.split("=")[0]] += 1
            tot = sum(w for _, w in kept) or 1.0
            for j, w in kept:
                ind.append(j)
                data.append(w / tot)
            ptr.append(len(ind))
        return sp.csr_matrix((np.asarray(data, np.float32), np.asarray(ind, np.int32), np.asarray(ptr, np.int32)),
                             shape=(len(rows), len(self.index)))


def prefix_quarters(view: Dataset, qq: Query) -> list[tuple[str, int]]:
    """The query's prefix with its event quarters, read from the truncated view."""
    evs = view.events.get(qq.user, {})
    return [(c, evs[c]) for c in qq.prefix]


@dataclass
class QuarterBlock:
    """One training quarter t: rows are learners with a choice at t, columns are courses open at t."""
    t: int
    items: list[str]
    user_rows: list[dict[str, float]]
    item_rows: list[dict[str, float]]
    pos: list[tuple[int, int]]    # (row, col) chosen at t
    mask: list[tuple[int, int]]   # (row, col) earlier courses still open at t: never sampled as negatives
    queries: list[Query]


def build_block(view: Dataset, counts: CountIndex, t: int, cfg: dict, variant: dict) -> QuarterBlock:
    """Rows for training quarter t. t must be before the view's cut, so its choices are known."""
    queries, _ = build_queries(view, t)
    items = sorted(cid for cid, c in view.courses.items() if c.is_open(t))
    col = {c: j for j, c in enumerate(items)}
    urows, pos, mask = [], [], []
    for i, qq in enumerate(queries):
        urows.append(user_tokens(prefix_quarters(view, qq), t, view.courses, cfg, variant["user_courses"]))
        pos += [(i, col[c]) for c in sorted(qq.targets)]  # sorted: frozenset order varies with PYTHONHASHSEED
        mask += [(i, col[c]) for c in qq.prefix if c in col]
    irows = [item_tokens(view.courses[c], t, counts, cfg, variant["item_identity"]) for c in items]
    return QuarterBlock(t, items, urows, irows, pos, mask, queries)


def interactions(block: QuarterBlock) -> sp.coo_matrix:
    """1 for choices, explicit 0 for masked earlier courses. LightFM skips 0s as positives but keeps
    them in its positives lookup, so they are never drawn as WARP negatives."""
    rows = [r for r, _ in block.pos] + [r for r, _ in block.mask]
    cols = [c for _, c in block.pos] + [c for _, c in block.mask]
    vals = [1.0] * len(block.pos) + [0.0] * len(block.mask)
    return sp.coo_matrix((np.asarray(vals, np.float32), (np.asarray(rows, np.int32), np.asarray(cols, np.int32))),
                         shape=(len(block.user_rows), len(block.items)))
