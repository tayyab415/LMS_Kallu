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
- Distinct recent lessons and related subjects help rank future courses.
  Repeats and seeks cannot turn into proof of knowledge.
"""

from __future__ import annotations

from collections import Counter
import math
import re

WATCHED = 0.9
VERIFYING = {"diagnostic", "independent"}
RECENT_TYPES = {"watch", "replay", "transcript", "explain", "help"}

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
        if math.isfinite(secs) and dur > 0 and min(secs, dur) >= WATCHED * dur:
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
    lessons = [l for l in _lessons(course) if _available(l) and _duration(l)>0]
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

    # When time is tight, protect a missed check and the prerequisites
    # needed to revisit it. Preserve teaching order within the two groups.
    focus = set(ev["gap"])
    while focus:
        before = len(focus)
        for lesson in needed:
            if lesson.get("skill") in focus:
                focus.update(set(_strs(lesson.get("requires"))) - ev["met"])
        if len(focus) == before:
            break
    if budget is not None and focus:
        needed.sort(key=lambda lesson: lesson.get("skill") not in focus)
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
    """Facts for a short explanation in the learner’s own vocabulary."""
    state = _dict(state)
    skills = _course_skills(course)
    ext = _external_requires(course)
    interests = _strs(state.get("interests"))
    enrolled = set(_strs(state.get("enrolled")))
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
        "gaps": [s for s in skills if s in ev["gap"]],
        "bridges": bridges,
    }


def _activity(state, index):
    """Recent, distinct lessons. Deduplicate before applying the window.

    A single action can describe a preference. Repeating it cannot supply
    unlimited votes or displace a whole history.
    """
    recent = {}
    for e in reversed(_list(state.get("activity"))):
        if not isinstance(e, dict) or e.get("type") not in RECENT_TYPES:
            continue
        lid = e.get("lesson")
        if isinstance(lid, str) and lid in index:
            recent.setdefault(lid, 1.0 if e["type"] == "watch" else 0.55)
        if len(recent) == 10:
            break
    return recent


def _context(catalog, state):
    """Precompute common signals once. History is evidence of interest, not mastery."""
    by_id = {c["id"]: c for c in catalog if isinstance(c, dict) and isinstance(c.get("id"), str)}
    courses = list(by_id.values())
    index = _index(courses)
    skills = {k: set(_course_skills(c)) for k, c in by_id.items()}
    needs = {k: set(_external_requires(c)) for k, c in by_id.items()}
    enrolled = list(dict.fromkeys(_strs(state.get("enrolled"))))
    interests = set(_strs(state.get("interests")))
    candidates = [k for k, c in by_id.items() if k not in enrolled and _available(c)]
    ev = _evidence(state, index)
    # A prior enrolment is a weaker clue than doing an exercise. Give a
    # small share to skills taught alongside a skill the learner worked on.
    history = Counter(s for cid in enrolled for s in skills.get(cid, ()))
    signals = Counter()
    recent = _activity(state, index)
    for i, (lid, weight) in enumerate(recent.items()):
        signals[index[lid].get("skill")] += weight * .77**i
    assessed = {}
    for a in reversed(_list(state.get("attempts"))):
        if isinstance(a, dict) and a.get("skill"):
            assessed.setdefault(a["skill"], a.get("kind"))
        if len(assessed) == 10:
            break
    for i, (skill, kind) in enumerate(assessed.items()):
        signals[skill] += (.45 if kind == "diagnostic" else 1.4) * .80**i
    norm = sum(signals.values()) or 1.
    adjacent = Counter()
    for k in enrolled:
        group = skills.get(k, set())
        strength = sum(signals[s] for s in sorted(group)) / norm
        for s in group:
            adjacent[s] = max(adjacent[s], strength)
    # Only divert a learner to a prerequisite if no course can teach that
    # goal straight away. Otherwise a useful introductory course can be
    # outranked by several preparation steps for the same goal.
    direct = {s for k in candidates if not needs[k] - ev["met"] for s in skills[k]}
    bridges = Counter(r for cid in candidates if (interests - direct) & skills[cid]
                      for r in needs[cid] - ev["met"])
    unlocks = Counter(r for k in candidates for r in needs[k])
    vecs = _dict(state.get("skill_vectors"))
    parts = [(1., vecs.get(s)) for s in sorted(interests)]
    parts += [(.6 * w * .77**i, index[lid].get("vector")) for i, (lid, w) in enumerate(recent.items())]
    parts += [(.4, by_id[k].get("vector")) for k in enrolled if k in by_id]
    if not any(isinstance(v, list) for _, v in parts):
        parts += [(.5, vecs.get(s)) for s in sorted(ev["met"])]
    profile = _mean(parts)
    sims = {k: _cos(by_id[k].get("vector"), profile) for k in candidates}
    known = sorted(v for v in sims.values() if v is not None and math.isfinite(v))
    centre = known[len(known)//2] if known else 0.
    # A short session is a preference, not an exclusion. Look only at time
    # limits the learner actually set. Never infer time from skips or speed.
    limits = sorted(r["budget"] for r in _dict(state.get("routes")).values()
                    if isinstance(r, dict) and type(r.get("budget")) is int and r["budget"] > 0)
    typical = limits[len(limits)//2] if limits else None
    for k in candidates:
        c = by_id[k]
        taught, req = skills[k], needs[k]
        lessons = [l for l in _lessons(c) if _available(l) and _duration(l)>0]
        if not taught or not lessons or all(l.get("skill") in ev["shown"] for l in lessons):
            continue
        can_begin = any(l.get("skill") not in ev["shown"] and
                        (set(_strs(l.get("requires"))) - {l.get("skill")}) <= ev["met"]
                        for l in lessons)
        if not can_begin:
            # Keep a dependent course in Explore, and suggest its foundation here.
            continue
        hits = interests & taught
        # Prefer a focused introduction over a survey with one incidental hit.
        match = (.5 + .25*len(hits)/len(interests) + .25*len(hits)/len(taught)) if hits else 0.
        bridge = bool(bridges.keys() & taught)
        affinity = sum(history[s] for s in sorted(taught)) / max(1, len(enrolled))
        relevant = taught | req | {r for l in lessons for r in _strs(l.get("requires"))}
        touch = sum(signals[s] for s in sorted(relevant)) / norm
        near = sum(adjacent[s] for s in sorted(taught)) / len(taught)
        transfer = len(req & ev["met"]) / max(1,len(req))
        gap = bool(ev["gap"] & taught)
        progress = len(taught - ev["shown"] - ev["covered"]) / len(taught)
        ready = not (req - ev["met"])
        foundation = sum(unlocks[s] for s in taught) / max(1,len(candidates))
        sim = sims[k]
        sem = sim - centre if sim is not None and math.isfinite(sim) else 0.
        # A scheduled intake matters when prior enrolment is the only clue.
        # A stated goal or actual study carries more weight than freshness.
        launch = c.get("newly_available") is True
        freshness = (2.25 if not signals and not interests else .3) * launch
        strength = min(1., sum(signals.values()) / 3.)
        fit = 0.
        if typical:
            starting = [l for l in lessons if set(_strs(l.get("requires"))) <= ev["met"]
                        and l.get("skill") not in ev["shown"]]
            if any(_duration(l) <= typical for l in starting):
                fit = .45
                if sum(map(_duration, lessons)) <= typical:
                    fit += .25
        score = (
            (2.5 if len(interests)==1 else 1.75) * match + (1.-strength) * match
            + (1.25 if len(signals) >= 2 else 2.9) * bridge
            + 2.2 * min(1.5, affinity) + strength * (4.6*touch + 1.3*near)
            + .55 * ready + .55 * transfer + .25 * progress + .60 * gap
            + 1.65 * sem + .40 * foundation
            + freshness + fit
        )
        yield k, round(score, 9), round(foundation, 8)


def _score_all(catalog, state):
    scores = _context(_list(catalog), _dict(state))
    return [key for key, _, _ in sorted(scores, key=lambda z: (-z[1], -z[2]))]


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
        hit=p["interest_hits"][0]
        subject=n(hit)
        if hit not in names:
            subject=subject.lower()
        detail=" "+needs() if p["unmet_ext"] else ""
        return f"Matches your interest in {subject}.{detail}"
    if p["bridges"]:
        other, missing = p["bridges"][0]
        title = other.get("title") or "a course you are interested in"
        return f"Covers {n(missing[0])}, which you need for {title}."
    if p["gaps"]:
        return f"Practise {n(p['gaps'][0])} again with a different example."
    if p["met_ext"]:
        s = p["met_ext"][0]
        how = "you have shown you know" if s in ev["shown"] else "you have already covered"
        return f"Builds on {n(s)}, which {how}."
    enrolled = _strs(_dict(state).get("enrolled"))
    for prev in reversed(pool):
        if prev.get("id") in enrolled and set(_course_skills(prev)) & set(p["skills"]):
            return f"Follows on from {prev.get('title') or 'a course you started'}."
    vecs = _dict(_dict(state).get("skill_vectors"))
    best = None
    for s in p["interests"]:
        sim = _cos(course.get("vector"), vecs.get(s))
        if sim is not None and sim >= 0.5 and (best is None or sim > best[0]):
            best = (sim, s)
    if best:
        return f"Close to your interest in {n(best[1])}. {needs()}"
    if not p["ext"] and course.get("description"):
        return course["description"]
    if not p["ext"]:
        first = p["skills"][0] if p["skills"] else None
        return f"Start with {n(first)}." if first else "You can start here."
    return f"Teaches {n(p['skills'][0])}. {needs()}" if p["skills"] else needs()
