"""Partition a recording on time alone. Keep the exact source of every indexed fragment."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil, isfinite
from typing import Sequence


def _positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def stride_for(durations, *, maximum=372):
    """Smallest permitted stride that stays within the preparation budget."""
    durations = tuple(durations)
    if (not durations or not all(map(_positive, durations)) or
            type(maximum) is not int or maximum < len(durations)):
        raise ValueError("Need room for at least one passage per recording")
    # Binary search over multiples of six. Rounding each recording separately matters.
    lo, hi = 6, max(6, ceil(max(durations) / 6))
    while lo < hi:
        mid = (lo + hi) // 2
        if sum(ceil(d / (6 * mid)) for d in durations) > maximum:
            lo = mid + 1
        else:
            hi = mid
    return 6 * lo


@dataclass(frozen=True, slots=True)
class Interval:
    lesson: str
    start: float
    at: float
    end: float

    def __post_init__(self):
        if not (isinstance(self.lesson, str) and self.lesson.strip() and
                all(type(n) in (float, int) and isfinite(n) for n in (self.start, self.at, self.end))
                and 0 <= self.start <= self.at < self.end):
            raise ValueError("Invalid recording interval")


@dataclass(frozen=True, slots=True)
class Evidence:
    interval: Interval
    cues: tuple[int, ...]
    text: str
    slots: tuple[int, ...]
    excerpt_cues: tuple[int, ...]
    excerpt: str


def _fragment(cues, indices, at):
    """A single run of neighbouring cues, with the cue nearest to the centre first in priority."""
    def distance(i):
        return abs((cues[i]["start"] + cues[i]["end"]) / 2 - at)

    if not indices:
        return (), ""
    pivot = min(indices, key=distance)
    selected = [pivot]
    allowed = set(indices)
    text = " ".join(cues[pivot]["text"].split())
    if len(text) > 300 or len(text.split()) > 28:
        # A long sentence is inside the evidence interval. Keep only its opening words.
        text = " ".join(text.split()[:28])
        if len(text) > 300:
            text = text[:301].rsplit(" ", 1)[0][:300]
        return tuple(selected), text.strip()
    while True:
        sides = [i for i in (selected[0] - 1, selected[-1] + 1) if i in allowed]
        if not sides:
            return tuple(selected), text
        i = min(sides, key=distance)
        addition = " ".join(cues[i]["text"].split())
        expand = (addition + " " + text if i < pivot else text + " " + addition)
        if len(expand) > 300 or len(expand.split()) > 28:
            allowed.remove(i)
            continue
        text = expand
        selected.insert(0 if i < pivot else len(selected), i)


def grid(lesson: str, duration: float, cues: Sequence[dict], slot: float, stride=36):
    """Return all cells including silent cells. A cue or preview must fit in its entirety."""
    if (not _positive(duration) or not _positive(slot) or type(stride) is not int
            or stride < 36 or stride % 6):
        raise ValueError("Invalid recording duration, slot or stride")
    last = 0.
    for cue in cues:
        if not (isinstance(cue, dict) and isinstance(cue.get("text"), str) and cue["text"].strip()
                and type(cue.get("start")) in (int, float) and _positive(cue.get("end"))
                and last <= cue["start"] < cue["end"] <= duration):
            raise ValueError("Timed captions must be ordered and inside the recording")
        last = cue["start"]
    result = []
    first = 0
    for left in range(0, ceil(duration), stride):
        right = min(left + stride, duration)
        start, end = max(0, left - 6), min(duration, right + 6)
        interval = Interval(lesson, start, (left + right) / 2, end)
        while first < len(cues) and cues[first]["start"] < start:
            first += 1
        ids = []
        for i in range(first, len(cues)):
            if cues[i]["start"] >= end:
                break
            if cues[i]["end"] <= end:
                ids.append(i)
        text = " ".join(cues[i]["text"].strip() for i in ids)
        excerpt_ids, excerpt = _fragment(cues, ids, interval.at)
        candidates = {i: (i * slot + min(duration, (i + 1) * slot)) / 2
                      for i in range(ceil(start / slot), ceil(end / slot))
                      if start <= i * slot and min(duration, (i + 1) * slot) <= end}
        selected = set()
        if candidates:
            for fraction in (.25, .75):
                target = left + fraction * (right - left)
                selected.add(min(candidates, key=lambda i: abs(candidates[i] - target)))
        result.append(Evidence(interval, tuple(ids), text, tuple(sorted(selected)), excerpt_ids, excerpt))
    return result
