"""Retrieval over original timed captions. This module has no model or course dependencies."""
from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from math import ceil, isfinite

STRIDE=12
RADIUS=18
SEPARATION=30


def _number(value):
    return type(value) in (int,float) and isfinite(value)


@dataclass(frozen=True,slots=True)
class Segment:
    lesson: str
    start: float
    at: float
    end: float
    text: str

    def __post_init__(self):
        if not (isinstance(self.lesson,str) and self.lesson.strip() and
                all(_number(t) for t in (self.start,self.at,self.end)) and
                0<=self.start<=self.at<self.end and
                isinstance(self.text,str) and self.text.strip()):
            raise ValueError("Invalid segment or time interval")


def windows(lesson, duration, cues):
    """Build overlapping passages. Every cue stays whole, including cues over a grid boundary."""
    if not _number(duration) or duration<=0:
        raise ValueError("Expected a positive duration")
    cues=list(cues)
    for cue in cues:
        if not (isinstance(cue,dict) and isinstance(cue.get("text"),str) and cue["text"].strip()
                and _number(cue.get("start")) and _number(cue.get("end"))
                and 0<=cue["start"]<cue["end"]<=duration):
            raise ValueError("Malformed caption")
    cues.sort(key=lambda c:(c["start"],c["end"]))
    starts=[c["start"] for c in cues]
    result=[]
    seen=set()
    covered=set()
    for n in range(0,ceil(duration) if cues else 0,STRIDE):
        at=(n+min(duration,n+STRIDE))/2
        start,end=max(0.,at-RADIUS),min(duration,at+RADIUS)
        lo,hi=bisect_left(starts,start),bisect_left(starts,end)
        ids=tuple(i for i in range(lo,hi) if cues[i]["end"]<=end)
        if not ids or ids in seen:
            continue
        seen.add(ids)
        covered.update(ids)
        text=" ".join(cues[i]["text"].strip() for i in ids)
        result.append(Segment(lesson,start,at,end,text))
    # One unusually long sentence may straddle every grid window it touches.
    for i,c in enumerate(cues):
        if i not in covered:
            result.append(Segment(lesson,c["start"],(c["start"]+c["end"])/2,c["end"],c["text"].strip()))
    return sorted(result,key=lambda s:(s.at,s.start,s.end))


def scope(segments, lesson=None, until=None):
    """Apply the full evidence boundary before ranking or normalising scores."""
    if until is not None and (not _number(until) or until<0 or not lesson):
        raise ValueError("A pause requires a recording and a non-negative timestamp")
    return [i for i,s in enumerate(segments) if
            (lesson is None or s.lesson==lesson) and (until is None or s.end<=until)]


def distinct(segments, ordered_indices, k=3):
    """Suppress near duplicates in the same recording. Never pad with weak duplicates."""
    if type(k) is not int or k<=0:
        return []
    result=[]
    for value in ordered_indices:
        i=int(value)
        s=segments[i]
        if all(segments[j].lesson!=s.lesson or abs(segments[j].at-s.at)>=SEPARATION for j in result):
            result.append(i)
            if len(result)==k:
                break
    return result
