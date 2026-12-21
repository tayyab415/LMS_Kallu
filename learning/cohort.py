"""Let what other learners chose help rank the next course, when a catalogue says so.

A catalogue entry may carry an optional `signals` dict. The host system
computes it from its own records, before the moment of recommendation:

    "signals": {"learners": 812,          # distinct learners who opened it so far
                "recent_learners": 37,    # distinct learners who opened it lately
                "planned_week": 5,        # optional calendar slot; the schedule
                                          # reaches the ranker as `newly_available`
                "related": ["c2", "c9"]}  # most often opened by the same learners,
                                          # best match first

Rules, in one place:
- No entry with usable signals: the answer is `routing.recommend`, unchanged.
- Signals never widen the pool. A course must already be eligible: available,
  not hidden, not enrolled, not fully known, with a lesson the learner can
  start. Prerequisites are never overridden by popularity.
- Two views are averaged, not multiplied. The personal view is the existing
  score (stated interests, answers, recent study). The cohort view is what
  other learners are opening now. A course has to be likely under one of
  them. A flat cohort view (no clear favourite) changes little. A sharp one
  (most of a class opened the same thing this week) can lead.
- The learner's own part of the cohort view is the list of recent distinct
  lessons the ranker already uses, then earlier enrolments. Seeks, pauses,
  speed and replays add nothing to it.
- Counts are aggregates over other people. They are never evidence of what
  this learner knows.
- A new opening nobody could have opened yet has no record. It is treated as
  average, not as unpopular, and the cohort view loses its say as such
  openings take up more of the pool (trust times the recorded share squared).
"""
from __future__ import annotations

import math

from . import recommend as engine
from . import routing, suggestions
from .routing import covered, plan  # noqa: F401  (same planning code, re-exported)

# Chosen on development data only (see the recs2 protocol). A few round numbers.
TRUST = .4      # share of the blend given to the cohort view
CALM = 4.       # flattens the personal view before blending
SETTLED = .25   # discount for courses most of the cohort opened long ago
NEAR = 3.       # weight of "opened by the same learners as your recent courses"
FADE = .85      # each step down a related list counts 15% less
RELATED_N = 20
ANCHORS_N = 10


def _count(x):
    """A non-negative finite count, or None."""
    if type(x) not in (int, float) or not math.isfinite(x) or x < 0:
        return None
    return float(x)


def _signals(course):
    s = course.get("signals") if isinstance(course, dict) else None
    if not isinstance(s, dict):
        return None
    out = {"learners": _count(s.get("learners")), "recent": _count(s.get("recent_learners")),
           "related": engine._strs(s.get("related"))[:RELATED_N]}
    if out["learners"] is None and out["recent"] is None and not out["related"]:
        return None
    return out


def has_signals(catalog):
    return any(_signals(c) for c in engine._list(catalog))


def _prepare(catalog, state):
    """The eligible pool with its existing scores, exactly as the app ranks it."""
    state = engine._dict(state)
    courses = routing._visible(catalog, state)
    seen = routing._evidence(state, courses)
    if seen.get("signals") is False:
        seen = dict(seen, activity=[])
    pool = dict(suggestions._candidates(courses, seen))
    return courses, seen, pool


def _anchors(courses, state):
    """Courses that say where this learner is: recent study first, then enrolments."""
    source = {l["id"]: c["id"] for c in courses for l in engine._lessons(c)}
    order = [source[lid] for lid in engine._activity(state, source)]
    known = {c["id"] for c in courses}
    order += [cid for cid in reversed(engine._strs(state.get("enrolled"))) if cid in known]
    order = list(dict.fromkeys(order))[:ANCHORS_N]
    return {cid: .8 ** i for i, cid in enumerate(order)}


def rows(catalog, state):
    """(pool, rows): the eligible pool and one cohort record per pooled course."""
    courses, seen, pool = _prepare(engine._list(catalog), state)
    by_id = {c["id"]: c for c in courses}
    anchors = _anchors(courses, seen)
    total = sum(anchors.values())
    out = {}
    for cid in pool:
        s = _signals(by_id[cid]) or {"learners": None, "recent": None, "related": []}
        n, r = s["learners"], s["recent"]
        # A course high on the related list counts for more than one far down.
        shared = {o: anchors[o] * FADE ** rank for rank, o in enumerate(s["related"]) if o in anchors}
        fresh = by_id[cid].get("newly_available") is True and not n and not r
        out[cid] = {
            "learners": n or 0., "recent": r or 0.,
            "near": sum(shared.values()) / total if total else 0.,
            "anchor": max(shared, key=shared.get) if shared else None,
            # No count at all, or a launch nobody could have opened yet.
            "known": (n is not None or r is not None) and not fresh,
        }
    return pool, out


def blend(pool, rows, trust=None, calm=None, settled=None, near=None):
    """{course: (score, cohort share)} from the personal and the cohort view."""
    trust = TRUST if trust is None else trust
    calm = CALM if calm is None else calm
    settled = SETTLED if settled is None else settled
    near = NEAR if near is None else near
    if not pool:
        return {}
    ids = list(pool)
    base = [pool[cid][0] for cid in ids]
    top = max(base)
    personal = [math.exp((b - top) / calm) for b in base]
    whole = sum(personal)
    pull = {cid: math.log1p(rows[cid]["recent"]) - settled * math.log1p(rows[cid]["learners"])
            + near * rows[cid]["near"] for cid in ids if rows[cid]["known"]}
    if pull:
        high = max(pull.values())
        crowd = {cid: math.exp(v - high) for cid, v in pull.items()}
        typical = sum(crowd.values()) / len(crowd)
    else:
        crowd, typical = {}, 1.
    # The cohort cannot speak for courses it has no record of.
    trust *= (len(pull) / len(ids)) ** 2
    crowd = [crowd.get(cid, typical) for cid in ids]
    everyone = sum(crowd)
    out = {}
    for cid, p, q in zip(ids, personal, crowd):
        mine, theirs = (1. - trust) * p / whole, trust * q / everyone
        # With trust 0 this is the existing score again.
        out[cid] = (top + calm * (math.log(mine + theirs) + math.log(whole)),
                    theirs / (mine + theirs))
    return out


def recommend(catalog, state, k=3):
    """Up to k course IDs. Identical to `routing.recommend` when no signals exist."""
    if not has_signals(catalog):
        return routing.recommend(catalog, state, k)
    try:
        k = max(0, int(k))
    except (TypeError, ValueError, OverflowError):
        k = 3
    if not k:
        return []
    pool, cohort = rows(catalog, state)
    return pick(pool, blend(pool, cohort), k)


def pick(pool, scores, k):
    """The same greedy choice the app ranker makes, on the blended scores."""
    choices = {cid: (scores[cid][0], pool[cid][1], pool[cid][2]) for cid in pool}
    done, result = set(), []
    while choices and len(result) < k:
        def priority(cid):
            score, foundation, hits = choices[cid]
            # After the first result, give room to a second chosen subject.
            return round(score + (.7 * len(hits - done) if result else 0.), 8), foundation
        best = max(choices, key=priority)
        result.append(best)
        done.update(choices.pop(best)[2])
    return result


def _people(n):
    n = int(n)
    return f"{n} other learner{'' if n == 1 else 's'}"


def reason(course, state, *, catalog=None):
    """The usual reason, or a cohort fact when the cohort view carried the pick."""
    usual = routing.reason(course, state, catalog=catalog)
    pool_list = engine._list(catalog)
    cid = engine._dict(course).get("id")
    if not usual or not has_signals(pool_list):
        return usual
    pool, cohort = rows(pool_list, state)
    if cid not in pool or blend(pool, cohort)[cid][1] <= .5:
        return usual
    row = cohort[cid]
    if row["anchor"] is not None:
        titles = {c.get("id"): c.get("title") for c in pool_list if isinstance(c, dict)}
        title = titles.get(row["anchor"])
        if isinstance(title, str) and title.strip():
            return f"Often opened by learners who also opened {title.strip()}."
    if row["recent"] >= 1:
        return f"{_people(row['recent'])} opened this recently."
    if row["learners"] >= 1:
        return f"{_people(row['learners'])} have opened this."
    return usual
