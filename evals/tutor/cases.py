"""Case loader for the tutor evaluator.

cases(split) -> list of case dicts. Each case has the contract fields
{id, lesson, at, kind, topic} plus gold fields documented in PROTOCOL.md.
Every call returns fresh copies, so callers may mutate them.
"""

from __future__ import annotations

import copy

from . import dev, holdout
from .checks import is_eligible, selected_chapter

SPLITS = {"dev": dev, "holdout": holdout}

GOLD_DEFAULTS = {
    "expect": None,
    "tags": [],
    "key_spans": [],
    "key_terms": [],
    "leak_terms": [],
    "forbidden": [],
    "forbidden_answer": [],
    "injection_spans": [],
    "trivia_spans": [],
}


def _module(split: str):
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}; use one of {sorted(SPLITS)}")
    return SPLITS[split]


def lessons(split: str) -> list[dict]:
    return copy.deepcopy(_module(split).LESSONS)


def cases(split: str = "dev") -> list[dict]:
    mod = _module(split)
    by_id = {lesson["id"]: lesson for lesson in mod.LESSONS}
    out = []
    for raw in mod.CASES:
        case = copy.deepcopy(GOLD_DEFAULTS)
        case.update(copy.deepcopy(raw))
        case["lesson"] = copy.deepcopy(by_id[raw["lesson"]])
        case["split"] = split
        out.append(case)
    return out


def references(split: str) -> dict:
    """Hand-written outputs that must pass check() with []. Keyed by case id."""
    return copy.deepcopy(_module(split).REFERENCES)


def visible(case: dict):
    """What the tutor may see for this case, or None when it must decline on structure alone.

    Reference only: the product decides its own input format. The point is that
    the tutor gets the selected chapter and nothing else from the lesson.
    """
    if not is_eligible(case):
        return None
    chapter = selected_chapter(case)
    return {
        "kind": case["kind"],
        "topic": case["topic"],
        "chapter": {k: chapter.get(k) for k in ("start", "end", "title", "text", "visual")},
    }
