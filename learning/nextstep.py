"""Order the dashboard's course cards by their next eligible lesson."""

import json
from functools import lru_cache
from pathlib import Path
from . import session
from .sequence import Sequence
from .pace import RANKERS, GroupPace


@lru_cache(maxsize=1)
def _trees():
    path = Path(__file__).resolve().parents[1] / "content" / "nextstep.json"
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None


@lru_cache(maxsize=1)
def _paced_model():
    path = Path(__file__).resolve().parents[1] / "content" / "pace.json"
    try:
        model = json.loads(path.read_bytes())
        return RANKERS[model["name"]], model["trees"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


@lru_cache(maxsize=1)
def _session_model():
    path = Path(__file__).resolve().parents[1] / "content" / "pace-session.json"
    try:
        model = json.loads(path.read_bytes())
        if model["columns"] != session.ALL_COLUMNS or model["width"] < 1:
            return None
        return model["width"], model["trees"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _second(factory, now, last):
    """The second-stage model, if it fits the first ranker and the clock can be trusted."""
    if factory is not GroupPace or type(now) not in (int, float) or not last <= now < float("inf"):
        return None
    return _session_model()


def _timed(history, times, ready, now=None, latest=None):
    """(order, "session" or "timing"), or None when the visits carry no usable clock.

    latest is the clock of the newest watch update. A long viewing is one visit that starts
    at times[-1], so the time away is counted from latest, not from that start.
    """
    # Historic records and the starter example have no clock. Never fabricate gaps.
    start = len(times)
    while start and type(times[start - 1]) is int:
        if start < len(times) and times[start - 1] > times[start]:
            break
        start -= 1
    visits = history[start:]
    if len(visits) < 3 or len(set(visits)) < 2 or not set(visits).intersection(ready):
        return None
    model = _paced_model()
    if not model:
        return None
    factory, trees = model
    recent = latest if type(latest) is int and latest >= times[-1] else times[-1]
    second = _second(factory, now, recent)
    stream = session.Session() if second else factory()
    seen, past = [], []
    for item, timestamp in zip(visits, times[start:]):
        stream.update(seen, past, item, timestamp)
        seen.append(item)
        past.append(timestamp)
    if second:
        width, later = second
        # The second look reads the time away as its clock minus the last visit's start.
        away = int(now) - recent
        return session.rank_visits(stream, seen, past, ready, trees, later, times[-1] + away, width), "session"
    return stream.rank_visits(seen, past, ready, trees), "timing"


def _timed_order(history, times, ready, now=None, latest=None):
    found = _timed(history, times, ready, now, latest)
    return found and found[0]


def shortlist(data, courses, now=None):
    """Up to three enrolled course ids, in the order ranked() gives."""
    return ranked(data, courses, now)[0]


def ranked(data, courses, now=None):
    """The order and what decided it.

    "session": gaps between visits plus how long since the last one, which needs `now`.
    "timing": gaps between visits. "sequence": their order alone.

    Keep the original order, ([], None), until there are two choices and some history.
    A single local profile supplies all transition counts. Repeated saves from a
    playing video are one visit. Player controls and answers never add visits.
    """
    if not data.get("signals"):
        return [], None
    # Library lectures have their own shelf, so they take no place in this order.
    joined = [c for c in courses
              if c["enrolled"] and c["id"] not in data.get("hidden", ()) and c.get("kind") != "lecture"]
    ready = {c["path"][0]: c["id"] for c in joined if c["path"]}
    if len(ready) < 2:
        return [], None
    allowed = {lesson["id"] for course in joined for lesson in course["lessons"]}
    history, times, latest = [], [], None
    for event in data.get("activity", ()):
        item = event.get("lesson")
        if event.get("type") != "watch" or item not in allowed:
            continue
        latest = event.get("seen") or event.get("when")
        if history[-1:] == [item]:
            continue
        history.append(item)
        times.append(event.get("when"))
    if len(set(history)) < 2 or not any(item in ready for item in history):
        return [], None
    timed = _timed(history, times, ready, now, latest)
    if timed and timed[0]:
        return [ready[item] for item in timed[0][:3]], timed[1]
    trees = _trees()
    if not trees:
        return [], None
    stream = Sequence()
    for index, item in enumerate(history):
        stream.observe(history[:index], item)
    order = stream.rank(history, ready, trees)
    return [ready[item] for item in order[:3]], "sequence" if order else None
