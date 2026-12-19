"""Load Canvas Network rows (streaming) and adapt courses to the product catalog contract."""
from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

from .protocol import PLACEHOLDER_LESSON_SECONDS, TIE_SALT

ID_PREFIX = "cn-"


def quarter_index(label: str) -> int:
    """'2015 Q1' -> 8061 (year*4 + quarter-1). Raises on malformed input."""
    m = re.fullmatch(r"\s*(\d{4})\s*Q([1-4])\s*", label or "")
    if not m:
        raise ValueError(f"bad quarter label: {label!r}")
    return int(m.group(1)) * 4 + int(m.group(2)) - 1


def quarter_label(idx: int) -> str:
    return f"{idx // 4} Q{idx % 4 + 1}"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("&", "and")).strip("-")


@dataclass(frozen=True)
class Course:
    id: str
    discipline: str
    start_q: int
    end_q: int
    course_reqs: int | None = None
    grade_reqs: int | None = None

    @property
    def skill(self) -> str:
        return slug(self.discipline)

    def is_open(self, q: int) -> bool:
        return self.start_q <= q <= self.end_q


@dataclass
class Dataset:
    courses: dict[str, Course]
    # user -> {course id -> event quarter}; earliest event kept on duplicates
    events: dict[str, dict[str, int]] = field(default_factory=dict)

    @property
    def n_rows(self) -> int:
        return sum(len(v) for v in self.events.values())


def _int_or_none(v: str):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def load(path: str | Path) -> Dataset:
    """Stream the CSV keeping only (user, course, event quarter) plus course metadata."""
    courses: dict[str, Course] = {}
    events: dict[str, dict[str, int]] = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cid = ID_PREFIX + row["course_id_DI"].strip()
            if cid not in courses:
                courses[cid] = Course(
                    id=cid,
                    discipline=row["discipline"].strip(),
                    start_q=quarter_index(row["course_start"]),
                    end_q=quarter_index(row["course_end"]),
                    course_reqs=_int_or_none(row.get("course_reqs")),
                    grade_reqs=_int_or_none(row.get("grade_reqs")),
                )
            st = (row.get("start_time_DI") or "").strip()
            # Proxy: first-interaction quarter when known, else the course's official start quarter.
            q = quarter_index(st) if st else courses[cid].start_q
            user = events.setdefault(row["userid_DI"].strip(), {})
            user[cid] = min(q, user.get(cid, q))
    return Dataset(courses=courses, events=events)


def tie_key(course_id: str) -> str:
    return hashlib.sha256((TIE_SALT + course_id).encode()).hexdigest()


def to_contract_course(c: Course) -> dict:
    """Course in the shared catalog shape. Only discipline and course flags are real data."""
    lesson_id = f"{c.id}-l1"
    secs = PLACEHOLDER_LESSON_SECONDS
    return {
        "id": c.id,
        "title": f"{c.discipline} open course",
        "description": f"An open online course in {c.discipline}.",
        "skills": [c.skill],
        "lessons": [{
            "id": lesson_id,
            "title": f"{c.discipline}: course overview",
            "duration": secs,
            "skill": c.skill,
            "requires": [],
            "summary": f"Overview of an open course in {c.discipline}.",
            "chapters": [{"start": 0, "end": secs, "title": "Overview",
                          "text": f"Introduction to {c.discipline}.", "visual": ""}],
        }],
        # extra fields (allowed by the contract)
        "discipline": c.discipline,
        "course_reqs": c.course_reqs,
        "grade_reqs": c.grade_reqs,
        "source": "canvas-network-person-course",
        "synthetic_structure": True,
    }
