"""Contract-only candidate: cohort momentum + "opened next by peers" + schedule.

Uses only `recommend(catalog, state, k=3)` inputs. Every signal is something an
LMS can compute from its own records before the moment of recommendation:
- `signals.recent_learners`: peers who opened the item in the last 7 days
- `signals.learners`: peers who have opened it so far
- `signals.related`: items most often opened by the same peers (ranked list)
- `newly_available`: the item's planned week is now
- the learner's own activity types (first skill of each lesson they opened)

When no catalogue entry carries `signals` (the local six-course demo has no
cohort), it delegates to the unchanged product ranker, so it can sit in front
of `learning.recommend` without changing its single-learner behaviour.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

CONFIG = Path(__file__).with_name("peer_next.json")
DEFAULT_WEIGHTS = {"trend": 1.0, "related": 1.0, "schedule": 1.0, "type": 1.0, "popularity": 0.25}
# Dev-only tuning grid (PROTOCOL.md, "Tuning and freezing"). Popularity stays fixed.
GRID = {"trend": (0.5, 1.0, 2.0), "related": (0.5, 1.0, 2.0),
        "schedule": (0.0, 1.0, 2.0), "type": (0.0, 0.5, 1.0)}
# Amendment A2: stage 1 selected its own edge (trend 2.0, related 0.5, schedule 0,
# type 0). Stage 2 widens the grid. It selects on the 2013 dev runs and reports
# 2014B dev runs as an inner check. Still dev-only.
GRID2 = {"trend": (2.0, 4.0, 8.0), "related": (0.0, 0.25, 0.5), "schedule": (0.0, 0.25),
         "type": (0.0, 0.25), "popularity": (0.0, 0.25)}
FEATURES = ("trend", "related", "schedule", "type", "popularity")
LAST = 10


def _load():
    try:
        return {**DEFAULT_WEIGHTS, **json.loads(CONFIG.read_text())["weights"]}
    except (OSError, ValueError, KeyError, TypeError):
        return dict(DEFAULT_WEIGHTS)


WEIGHTS = _load()


def _signals(c):
    s = c.get("signals") if isinstance(c, dict) else None
    return s if isinstance(s, dict) else None


def features(catalog, state):
    """(ids, rows) for every available, unenrolled item. Rows follow FEATURES."""
    catalog = [c for c in (catalog or []) if isinstance(c, dict) and isinstance(c.get("id"), str)]
    state = state if isinstance(state, dict) else {}
    enrolled = set(x for x in state.get("enrolled") or [] if isinstance(x, str))
    by_lesson, skill_of = {}, {}
    for c in catalog:
        for l in c.get("lessons") or []:
            if isinstance(l, dict) and isinstance(l.get("id"), str):
                by_lesson[l["id"]] = c["id"]
        sk = c.get("skills") or []
        skill_of[c["id"]] = sk[0] if sk and isinstance(sk[0], str) else None
    # learner's recent distinct items, most recent first
    recent = []
    for a in reversed(state.get("activity") or []):
        cid = by_lesson.get(a.get("lesson")) if isinstance(a, dict) else None
        if cid and cid not in recent:
            recent.append(cid)
    types = {}
    for cid in recent + [e for e in enrolled if e not in recent]:
        t = skill_of.get(cid)
        if t:
            types[t] = types.get(t, 0) + 1
    ntypes = sum(types.values()) or 1
    related_score = {}
    sig = {c["id"]: _signals(c) or {} for c in catalog}
    for pos, cid in enumerate(recent[:LAST]):
        for r, other in enumerate(sig.get(cid, {}).get("related") or []):
            if isinstance(other, str):
                related_score[other] = related_score.get(other, 0.0) + (0.8 ** pos) / (1 + r)
    cands = [c for c in catalog if c["id"] not in enrolled and c.get("available", True) is not False]
    max_r = max([sig[c["id"]].get("recent_learners") or 0 for c in cands] + [0])
    max_l = max([sig[c["id"]].get("learners") or 0 for c in cands] + [0])
    max_rel = max(list(related_score.values()) + [0.0])
    ids, rows = [], []
    for c in cands:
        s = sig[c["id"]]
        rl, ln = s.get("recent_learners") or 0, s.get("learners") or 0
        ids.append(c["id"])
        rows.append((
            math.log1p(rl) / math.log1p(max_r) if max_r else 0.0,
            related_score.get(c["id"], 0.0) / max_rel if max_rel else 0.0,
            1.0 if c.get("newly_available") is True else 0.0,
            types.get(skill_of.get(c["id"]), 0) / ntypes,
            math.log1p(ln) / math.log1p(max_l) if max_l else 0.0,
        ))
    return ids, rows


def rank(ids, rows, weights, k=3):
    w = [weights[f] for f in FEATURES]
    scored = [(-sum(a * b for a, b in zip(r, w)), i) for i, r in zip(ids, rows)]
    return [i for _, i in sorted(scored)[:k]]


def recommend(catalog, state, k=3):
    try:
        k = int(k)
    except (TypeError, ValueError):
        k = 3
    if not any(_signals(c) for c in (catalog or [])):
        from learning.recommend import recommend as product
        return product(catalog, state, k)
    ids, rows = features(catalog, state)
    return rank(ids, rows, WEIGHTS, max(0, k))
