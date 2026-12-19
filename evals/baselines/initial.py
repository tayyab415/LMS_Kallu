"""Explainable lesson planning and course suggestions.

Pure Python, no network, no randomness. Inputs follow the shared contract:
plain JSON-style dicts for courses, lessons and learner state.

Evidence rules, in one place:
- Knowledge comes only from answers. The latest attempt for a skill wins.
  Diagnostic or independent correct = shown. Practice correct = supported
  (open book: enough to route past a prerequisite, not enough to skip a
  lesson). Latest incorrect = gap, which overrides watching.
- Watching to 90% of unique seconds counts as "covered" for routing only.
  Seeks, pauses, speed, replays and help never count as knowledge.
- Activity only nudges course order (light tie-break), never mastery.
"""

from __future__ import annotations

import math
import re

WATCHED = 0.9
VERIFYING = {"diagnostic", "independent"}
RECENT_EVENTS = 30
RECENT_TYPES = {"watch", "replay", "transcript", "explain", "help"}

# Course score weights. Interest dominates, readiness and stepping stones
# next, behaviour and catalogue shape only break near-ties.
W_INTEREST = 3.0
W_BRIDGE = 2.0
W_READY = 1.5
W_SEMANTIC = 1.5
W_TRANSFER = 1.0
W_PROGRESS = 1.0
W_GAP = 1.0
W_RECENT = 0.3
W_FOUNDATION = 0.25


# ---------------------------------------------------------------- helpers

def _list(x):
    return x if isinstance(x, list) else []


def _dict(x):
    return x if isinstance(x, dict) else {}


def _lessons(course):
    return [l for l in _list(_dict(course).get("lessons"))
            if isinstance(l, dict) and isinstance(l.get("id"), str)]


def _available(item):
    return _dict(item).get("available", True) is not False


def _duration(lesson):
    try:
        return max(0.0, float(lesson.get("duration") or 0))
    except (TypeError, ValueError):
        return 0.0


def _strs(x):
    return [s for s in _list(x) if isinstance(s, str) and s]


def _course_skills(course):
    skills = list(_strs(_dict(course).get("skills")))
    for l in _lessons(course):
        s = l.get("skill")
        if isinstance(s, str) and s and s not in skills:
            skills.append(s)
    return skills


def _external_requires(course):
    """Prerequisites a course does not teach before they are needed."""
    taught, ext = set(), []
    for l in _lessons(course):
        for r in _strs(l.get("requires")):
            if r not in taught and r != l.get("skill") and r not in ext:
                ext.append(r)
        if isinstance(l.get("skill"), str):
            taught.add(l["skill"])
    return ext


def _index(courses):
    return {l["id"]: l for c in courses for l in _lessons(c)}


def _evidence(state, lesson_index):
    """Summarise what the learner has shown, covered or missed, by skill."""
    state = _dict(state)
    latest = {}
    for a in _list(state.get("attempts")):
        if isinstance(a, dict) and isinstance(a.get("skill"), str) and a["skill"]:
            latest[a["skill"]] = (a.get("correct") is True,
                                  a.get("kind") if a.get("kind") in VERIFYING else "practice")
    gap = {s for s, (ok, _) in latest.items() if not ok}
    shown = {s for s, (ok, k) in latest.items() if ok and k in VERIFYING}
    practiced = {s for s, (ok, k) in latest.items() if ok and k == "practice"}

    watched = set()
    for lid, p in _dict(state.get("progress")).items():
        lesson = lesson_index.get(lid)
        if lesson is None or not isinstance(p, dict):
            continue
        try:
            secs = float(p.get("seconds") or 0)
        except (TypeError, ValueError):
            secs = 0.0
        dur = _duration(lesson)
        if (dur == 0 and secs >= 0) or (dur > 0 and min(secs, dur) >= WATCHED * dur):
            watched.add(lid)
    covered = {lesson_index[l].get("skill") for l in watched} - gap - {None}
    return {
        "gap": gap, "shown": shown, "practiced": practiced, "watched": watched,
        "covered": covered, "met": shown | practiced | covered,
    }


def _name_map(courses):
    names = {}
    for c in courses:
        for k, v in _dict(_dict(c).get("skill_names")).items():
            if isinstance(v, str) and v.strip():
                names.setdefault(k, v.strip())
        for l in _lessons(c):
            if isinstance(l.get("skill"), str) and isinstance(l.get("title"), str):
                names.setdefault(l["skill"], l["title"].strip())
    return names


def _humanize(skill, names):
    if skill in names:
        return names[skill]
    words = re.sub(r"[-_./]+", " ", skill).strip()
    return words[:1].upper() + words[1:] if words else "this topic"


def _cos(a, b):
    if not (isinstance(a, list) and isinstance(b, list)) or len(a) != len(b) or not a:
        return None
    try:
        dot = sum(float(x) * float(y) for x, y in zip(a, b))
        na = math.sqrt(sum(float(x) ** 2 for x in a))
        nb = math.sqrt(sum(float(y) ** 2 for y in b))
    except (TypeError, ValueError):
        return None
    return dot / (na * nb) if na and nb else None


def _mean(vectors):
    vectors = [(w, v) for w, v in vectors if isinstance(v, list) and v]
    if not vectors:
        return None
    dim = len(vectors[0][1])
    vectors = [(w, v) for w, v in vectors if len(v) == dim]
    total = sum(w for w, _ in vectors)
    try:
        return [sum(w * float(v[i]) for w, v in vectors) / total for i in range(dim)]
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------- plan

def plan(course, state, budget=None, *, catalog=None):
    """Lesson IDs to do next in this course, in order.

    `catalog` is optional: pass it so lessons watched in other courses count
    toward prerequisites. Each suggested lesson costs its full duration.
    """
    if not _available(course):
        return []
    lessons = [l for l in _lessons(course) if _available(l)]
    index = _index(_list(catalog) + [course])
    ev = _evidence(state, index)

    needed = []
    for l in lessons:
        skill = l.get("skill")
        if skill in ev["gap"]:
            needed.append(l)                       # missed check: revisit
        elif skill in ev["shown"] or l["id"] in ev["watched"]:
            continue                               # shown, or already seen
        else:
            needed.append(l)

    met = set(ev["met"])
    remaining = None if budget is None else float(budget)
    chosen, pending = [], list(needed)
    while pending:
        pick = None
        for l in pending:
            reqs = [r for r in _strs(l.get("requires")) if r != l.get("skill")]
            fits = remaining is None or _duration(l) <= remaining
            if fits and all(r in met for r in reqs):
                pick = l
                break
        if pick is None:
            break
        pending.remove(pick)
        chosen.append(pick["id"])
        if isinstance(pick.get("skill"), str):
            met.add(pick["skill"])
        if remaining is not None:
            remaining -= _duration(pick)
    return chosen


# -------------------------------------------------------------- recommend

def _profile(course, catalog, state, ev):
    """Facts about one course for this learner. Shared by recommend/reason."""
    state = _dict(state)
    skills = _course_skills(course)
    ext = _external_requires(course)
    interests = _strs(state.get("interests"))
    enrolled = set(_strs(state.get("enrolled")))
    by_id = {c.get("id"): c for c in catalog if isinstance(c, dict)}
    in_progress = {s for cid in enrolled for s in _course_skills(by_id.get(cid))}

    def novelty(s):
        if s in ev["gap"]:
            return 1.0
        if s in ev["shown"]:
            return 0.0
        if s in ev["practiced"] or s in ev["covered"] or s in in_progress:
            return 0.5
        return 1.0

    hits = [s for s in interests if s in skills]
    # Interest courses the learner cannot start yet, and what they lack.
    bridges = []
    for other in catalog:
        if (not isinstance(other, dict) or other.get("id") == _dict(course).get("id")
                or other.get("id") in enrolled):
            continue
        other_skills = _course_skills(other)
        if not any(s in other_skills for s in interests):
            continue
        missing = [r for r in _external_requires(other) if r not in ev["met"] and r in skills]
        if missing:
            bridges.append((other, missing))
    return {
        "skills": skills, "ext": ext,
        "met_ext": [r for r in ext if r in ev["met"]],
        "unmet_ext": [r for r in ext if r not in ev["met"]],
        "interest_hits": hits, "interests": interests,
        "progress": sum(novelty(s) for s in skills) / len(skills) if skills else 0.0,
        "gaps": [s for s in skills if s in ev["gap"]],
        "bridges": bridges,
    }


def _recent_skills(state, index):
    events = [e for e in _list(_dict(state).get("activity"))
              if isinstance(e, dict) and e.get("type") in RECENT_TYPES]
    lessons = {e.get("lesson") for e in events[-RECENT_EVENTS:]}
    return {index[l].get("skill") for l in lessons if l in index} - {None}


def _semantic(course, state, ev, recent_lessons):
    vecs = _dict(_dict(state).get("skill_vectors"))
    parts = [(1.0, vecs.get(s)) for s in _strs(_dict(state).get("interests"))]
    if not any(isinstance(v, list) for _, v in parts):
        parts += [(0.5, vecs.get(s)) for s in sorted(ev["met"])]
    parts += [(0.25, l.get("vector")) for l in recent_lessons]
    prof = _mean(parts)
    return None if prof is None else _cos(_dict(course).get("vector"), prof)


def _score_all(catalog, state):
    catalog = [c for c in _list(catalog) if isinstance(c, dict) and isinstance(c.get("id"), str)]
    index = _index(catalog)
    ev = _evidence(state, index)
    enrolled = set(_strs(_dict(state).get("enrolled")))
    candidates = [c for c in catalog if c["id"] not in enrolled and _available(c)]
    recent = _recent_skills(state, index)
    events = [e for e in _list(_dict(state).get("activity")) if isinstance(e, dict)]
    recent_lessons = [index[e["lesson"]] for e in events[-RECENT_EVENTS:]
                      if e.get("type") in RECENT_TYPES and e.get("lesson") in index]

    sims = {c["id"]: _semantic(c, state, ev, recent_lessons) for c in candidates}
    known_sims = sorted(v for v in sims.values() if v is not None)
    fill = known_sims[len(known_sims) // 2] if known_sims else None

    taught = {c["id"]: set(_course_skills(c)) for c in candidates}
    scored = []
    for pos, c in enumerate(candidates):
        p = _profile(c, catalog, state, ev)
        if not p["skills"] or (p["progress"] == 0 and not p["gaps"]):
            continue                                # nothing new to learn here
        interests = p["interests"]
        interest = (0.5 + 0.5 * len(p["interest_hits"]) / len(interests)) if p["interest_hits"] else 0.0
        ready = 1.0 if not p["ext"] else len(p["met_ext"]) / len(p["ext"])
        transfer = len(p["met_ext"]) / len(p["ext"]) if p["ext"] else 0.0
        sim = sims[c["id"]] if sims[c["id"]] is not None else fill
        semantic = max(0.0, min(1.0, sim)) if sim is not None else 0.0
        unlocks = sum(1 for o in candidates if o is not c
                      and set(_external_requires(o)) & taught[c["id"]])
        foundation = unlocks / max(1, len(candidates) - 1)
        touches = (set(p["skills"]) | set(p["ext"])) & recent
        score = (W_INTEREST * interest + W_BRIDGE * (1.0 if p["bridges"] else 0.0)
                 + W_READY * ready + W_SEMANTIC * semantic + W_TRANSFER * transfer
                 + W_PROGRESS * p["progress"] + W_GAP * (1.0 if p["gaps"] else 0.0)
                 + W_RECENT * (1.0 if touches else 0.0) + W_FOUNDATION * foundation)
        scored.append((-round(score, 9), -foundation, pos, c["id"]))
    scored.sort()
    return [cid for *_, cid in scored]


def recommend(catalog, state, k=3):
    """Up to k unenrolled course IDs, most relevant first."""
    try:
        k = int(k)
    except (TypeError, ValueError):
        k = 3
    return _score_all(catalog, state)[:max(0, k)]


# ----------------------------------------------------------------- reason

def reason(course, state, *, catalog=None):
    """One or two short, plain sentences on why this course fits now."""
    course = _dict(course)
    pool = [c for c in _list(catalog) if isinstance(c, dict)]
    if not any(c.get("id") == course.get("id") for c in pool):
        pool.append(course)
    names = _name_map(pool)
    ev = _evidence(state, _index(pool))
    p = _profile(course, pool, state, ev)

    def n(s):
        return _humanize(s, names)

    def needs():
        if not p["unmet_ext"]:
            return "You have what you need to start."
        return f"It helps to cover {n(p['unmet_ext'][0])} first."

    if p["interest_hits"]:
        return f"Matches your interest in {n(p['interest_hits'][0])}. {needs()}"
    if p["bridges"]:
        other, missing = p["bridges"][0]
        title = other.get("title") or "a course you are interested in"
        return f"Covers {n(missing[0])}, which you need for {title}."
    if p["gaps"]:
        return f"Gives you another go at {n(p['gaps'][0])}. Your last answer on it was not right."
    if p["met_ext"]:
        s = p["met_ext"][0]
        how = "you have shown you know" if s in ev["shown"] else "you have already covered"
        return f"Builds on {n(s)}, which {how}."
    vecs = _dict(_dict(state).get("skill_vectors"))
    best = None
    for s in p["interests"]:
        sim = _cos(course.get("vector"), vecs.get(s))
        if sim is not None and sim >= 0.5 and (best is None or sim > best[0]):
            best = (sim, s)
    if best:
        return f"Close to your interest in {n(best[1])}. {needs()}"
    if not p["ext"]:
        first = p["skills"][0] if p["skills"] else None
        start = f" It starts with {n(first)}." if first else ""
        return f"A good place to start: no earlier lessons needed.{start}"
    return f"Teaches {n(p['skills'][0])}. {needs()}" if p["skills"] else needs()
