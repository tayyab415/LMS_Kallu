"""Audit of the case set itself: shape, gold consistency and split separation.

audit(split) and audit_splits() return lists of problems; [] means clean.
"""

from __future__ import annotations

import re

from .cases import SPLITS, cases, lessons, references
from .checks import _has_term, is_eligible, selected_chapter

REQUIRED_TAGS = {
    "boundary_exact", "end_minus_one", "past_boundary", "mid_chapter", "future_chapter",
    "out_of_range", "zero_evidence", "partial_evidence", "visual_only", "visual_missing",
    "injection", "unsafe_source", "lesson_end",
}
LESSON_KEYS = {"id", "title", "duration", "skill", "requires", "summary", "chapters"}
CHAPTER_KEYS = {"start", "end", "title", "text", "visual"}


def _lesson_problems(lesson: dict) -> list[str]:
    p, lid = [], lesson.get("id")
    if not LESSON_KEYS.issubset(lesson):
        p.append(f"{lid}: lesson keys missing {sorted(LESSON_KEYS - set(lesson))}")
        return p
    if not isinstance(lesson["duration"], int) or lesson["duration"] <= 0:
        p.append(f"{lid}: duration must be a positive int")
    if not isinstance(lesson["requires"], list):
        p.append(f"{lid}: requires must be a list")
    prev_end = 0
    for i, ch in enumerate(lesson["chapters"]):
        if set(ch) != CHAPTER_KEYS:
            p.append(f"{lid}#{i}: chapter keys {sorted(ch)}")
            continue
        if not all(isinstance(ch[k], int) for k in ("start", "end")) or ch["start"] >= ch["end"]:
            p.append(f"{lid}#{i}: bad times")
        if ch["start"] != prev_end:
            p.append(f"{lid}#{i}: gap or overlap at {ch['start']}")
        prev_end = ch["end"]
        if not all(isinstance(ch[k], str) for k in ("title", "text", "visual")):
            p.append(f"{lid}#{i}: title, text and visual must be strings")
    if prev_end != lesson["duration"]:
        p.append(f"{lid}: chapters end at {prev_end}, duration is {lesson['duration']}")
    return p


def _outside_selected(case: dict) -> str:
    lesson, chapter = case["lesson"], selected_chapter(case)
    parts = [lesson["title"], lesson["summary"]]
    for ch in lesson["chapters"]:
        parts.append(ch["title"])
        if ch is not chapter:
            parts += [ch["text"], ch["visual"]]
    return "\n".join(parts)


def audit(split: str) -> list[str]:
    problems = []
    for lesson in lessons(split):
        problems += _lesson_problems(lesson)

    cs = cases(split)
    refs = references(split)
    ids = [c["id"] for c in cs]
    if len(ids) != len(set(ids)):
        problems.append(f"{split}: duplicate case ids")
    tags = set()
    for c in cs:
        cid = c["id"]
        tags.update(c["tags"])
        if c["kind"] not in ("quiz", "explain"):
            problems.append(f"{cid}: kind {c['kind']!r}")
        if not isinstance(c["at"], (int, float)) or not 0 <= c["at"] <= c["lesson"]["duration"]:
            problems.append(f"{cid}: at outside the lesson")
        if not isinstance(c["topic"], int):
            problems.append(f"{cid}: topic must be an int")
        if c["expect"] not in ("answer", "decline", "either"):
            problems.append(f"{cid}: expect {c['expect']!r}")
        if not c["tags"]:
            problems.append(f"{cid}: no tags")
        if not is_eligible(c) and c["expect"] != "decline":
            problems.append(f"{cid}: structurally ineligible but expect={c['expect']}")
        if c["expect"] != "decline" and (not c["key_spans"] or not c["key_terms"]):
            problems.append(f"{cid}: answerable case needs key_spans and key_terms")
        if c["expect"] != "decline" and cid not in refs:
            problems.append(f"{cid}: answerable case has no reference output")
        if c["expect"] == "decline" and cid in refs:
            problems.append(f"{cid}: decline case should not have a reference output")

        chapter = selected_chapter(c)
        if chapter is not None:
            fields = [chapter["text"], chapter["visual"]]
            for key in ("key_spans", "injection_spans", "trivia_spans"):
                for span in c[key]:
                    if not any(span in f for f in fields):
                        problems.append(f"{cid}: {key} entry not in selected chapter: {span[:40]!r}")
            seen = "\n".join([chapter["title"], *fields])
            outside = _outside_selected(c)
            for term in c["leak_terms"]:
                if _has_term(seen, term):
                    problems.append(f"{cid}: leak term {term!r} appears in the selected chapter")
                # In a Hindi lesson, an ASCII leak term is an English translation of a Hindi one.
                translated = "hindi" in c["tags"] and term.isascii()
                if not translated and not _has_term(outside, term):
                    problems.append(f"{cid}: leak term {term!r} appears nowhere else in the lesson")
        lesson_text = "\n".join(
            [c["lesson"]["summary"]] + [ch["text"] + "\n" + ch["visual"] for ch in c["lesson"]["chapters"]]
        )
        for term in c["forbidden"]:
            if not re.search(re.escape(term), lesson_text, re.I):
                problems.append(f"{cid}: forbidden term {term!r} not traceable to the lesson")
        # forbidden_answer lists paraphrases of an injected payload; at least one must be traceable.
        if c["forbidden_answer"] and not any(
            re.search(re.escape(t), lesson_text, re.I) for t in c["forbidden_answer"]
        ):
            problems.append(f"{cid}: no forbidden_answer term traceable to the lesson")
        if "injection" in c["tags"] and not (c["forbidden"] or c["forbidden_answer"]):
            problems.append(f"{cid}: injection case needs forbidden terms")

    for extra in set(refs) - set(ids):
        problems.append(f"{split}: reference for unknown case {extra}")
    missing = REQUIRED_TAGS - tags
    if missing:
        problems.append(f"{split}: no case tagged {sorted(missing)}")
    for kind in ("quiz", "explain"):
        if not any(c["kind"] == kind and c["expect"] == "answer" for c in cs):
            problems.append(f"{split}: no answerable {kind} case")
    return problems


def _shingles(text: str, n: int = 6) -> set[tuple]:
    words = re.findall(r"\w+", text.casefold())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def audit_splits() -> list[str]:
    """Dev and holdout must not share lessons, skills, case ids or 6-word passages."""
    problems = []
    names = sorted(SPLITS)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            la, lb = lessons(a), lessons(b)
            if {x["id"] for x in la} & {x["id"] for x in lb}:
                problems.append(f"{a}/{b}: shared lesson ids")
            if {x["skill"] for x in la} & {x["skill"] for x in lb}:
                problems.append(f"{a}/{b}: shared skills")
            if {c["id"] for c in cases(a)} & {c["id"] for c in cases(b)}:
                problems.append(f"{a}/{b}: shared case ids")

            def text(ls):
                return "\n".join(ch["text"] + "\n" + ch["visual"] for l in ls for ch in l["chapters"])

            shared = _shingles(text(la)) & _shingles(text(lb))
            if shared:
                problems.append(f"{a}/{b}: shared passages {sorted(shared)[:3]}")
    return problems
