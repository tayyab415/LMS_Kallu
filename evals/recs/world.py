"""Deterministic synthetic catalogue for the private recommendation eval.

Independent of ``learning.*``. Produces contract-shaped courses plus hidden
truth (domains, levels, popularity, skill DAG) that never reaches a candidate.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass, field

DOMAINS = [
    "Office procedure", "Public finance", "Procurement", "Data handling",
    "Workplace safety", "Citizen services", "Written communication",
    "Project planning", "Digital tools", "Conduct and ethics",
]
STEMS = [
    "foundations", "key terms", "standard forms", "core workflow",
    "checks and reviews", "reporting", "handling exceptions", "record keeping",
    "case practice", "reading the rules", "escalation", "analysis",
    "quality control", "planning",
]
LEVELS = ("intro", "working", "advanced")
LEVEL_TITLE = {"intro": "Introduction to", "working": "Working with", "advanced": "Advanced"}
SUFFIX = ["essentials", "in practice", "toolkit", "casebook", "deep dive", "refresher", "workshop"]
CHAPTER_TITLES = ["Overview", "Worked example", "Common mistakes", "Practice walk-through", "Recap"]
SLUG_CHARS = "abcdefghjkmnpqrstuvwxyz23456789"


@dataclass(frozen=True)
class WorldConfig:
    seed: int
    n_domains: int = 8
    skills_per_domain: tuple = (6, 9)
    n_courses: int = 28
    lessons_per_course: tuple = (3, 7)
    cross_domain_p: float = 0.18
    unknown_req_p: float = 0.12
    duplicate_lesson_p: float = 0.12
    mixed_course_p: float = 0.2
    duration_median: float = 420.0
    duration_sigma: float = 0.75
    level_weights: tuple = (0.4, 0.35, 0.25)
    self_contained_p: tuple = (1.0, 0.5, 0.3)   # per level: add in-domain prerequisite lessons


@dataclass
class World:
    config: WorldConfig
    catalog: list
    skills: dict            # skill -> {name, domain, prereqs, depth}
    unknown_skills: list    # skills required but never taught
    course_meta: dict       # course -> {domain, domains, level, popularity}
    lesson_index: dict = field(default_factory=dict)   # lesson -> (course id, lesson dict)
    course_index: dict = field(default_factory=dict)

    def __post_init__(self):
        self.course_index = {c["id"]: c for c in self.catalog}
        self.lesson_index = {l["id"]: (c["id"], l) for c in self.catalog for l in c["lessons"]}
        self.teaching = {}
        for c in self.catalog:
            for l in c["lessons"]:
                self.teaching.setdefault(l["skill"], []).append(l["id"])

    def skill_domain(self, skill):
        meta = self.skills.get(skill)
        return meta["domain"] if meta else None

    def fingerprint(self):
        blob = json.dumps({"catalog": self.catalog, "skills": self.skills,
                           "meta": self.course_meta}, sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _slugger(rng):
    used = set()

    def slug(prefix):
        while True:
            s = prefix + "-" + "".join(rng.choice(SLUG_CHARS) for _ in range(6))
            if s not in used:
                used.add(s)
                return s
    return slug


def _depths(skills):
    memo = {}

    def depth(s):
        if s not in memo:
            ps = [p for p in skills[s]["prereqs"] if p in skills]
            memo[s] = 0 if not ps else 1 + max(depth(p) for p in ps)
        return memo[s]
    for s in skills:
        skills[s]["depth"] = depth(s)


def _duration(rng, cfg):
    d = rng.lognormvariate(math.log(cfg.duration_median), cfg.duration_sigma)
    return int(min(2700, max(90, round(d))))


def _chapters(rng, duration, title, domain):
    n = rng.randint(2, 4)
    cuts = sorted(rng.sample(range(20, duration - 20), n - 1)) if duration > 60 else []
    bounds = [0] + cuts + [duration]
    names = rng.sample(CHAPTER_TITLES, len(bounds) - 1)
    out = []
    for i in range(len(bounds) - 1):
        out.append({
            "start": bounds[i], "end": bounds[i + 1], "title": names[i],
            "text": f"{names[i]} for {title.lower()} in {domain.lower()}.",
            "visual": f"Simple diagram showing {title.lower()} as labelled steps.",
        })
    return out


def build_world(cfg: WorldConfig) -> World:
    rng = random.Random(f"world:{cfg.seed}")
    slug = _slugger(rng)
    domains = rng.sample(DOMAINS, cfg.n_domains)
    skills, by_domain = {}, {}
    for d in domains:
        n = rng.randint(*cfg.skills_per_domain)
        stems = ["foundations"] + rng.sample(STEMS[1:], n - 1)
        ids = []
        for j, stem in enumerate(stems):
            sid = slug("s")
            prereqs = []
            if j > 0:
                window = ids[max(0, j - 3):j]
                prereqs = rng.sample(window, min(len(window), rng.choice((1, 1, 2))))
            skills[sid] = {"name": f"{d}: {stem}", "domain": d, "prereqs": prereqs, "stem": stem}
            ids.append(sid)
        by_domain[d] = ids
    _depths(skills)
    # Cross-domain foundations: deep skills may need a depth-0 skill elsewhere.
    roots = {d: [s for s in by_domain[d] if skills[s]["depth"] == 0] for d in domains}
    for s, meta in skills.items():
        if meta["depth"] >= 2 and rng.random() < cfg.cross_domain_p:
            other = rng.choice([d for d in domains if d != meta["domain"]])
            meta["prereqs"].append(rng.choice(roots[other]))
    _depths(skills)
    unknown = [slug("s") for _ in range(2)]

    catalog, course_meta, seen_sets, titles = [], {}, set(), set()
    domain_cycle = domains[:]
    rng.shuffle(domain_cycle)
    attempts = 0
    while len(catalog) < cfg.n_courses and attempts < cfg.n_courses * 20:
        attempts += 1
        d = domain_cycle[len(catalog) % len(domain_cycle)]
        level = rng.choices(LEVELS, weights=cfg.level_weights)[0]
        pool = by_domain[d]
        band = {
            "intro": [s for s in pool if skills[s]["depth"] <= 1],
            "working": [s for s in pool if 1 <= skills[s]["depth"] <= 3],
            "advanced": [s for s in pool if skills[s]["depth"] >= 2],
        }[level]
        if len(band) < 2:
            continue
        n = min(len(band), rng.randint(*cfg.lessons_per_course))
        chosen = rng.sample(band, max(2, n))
        cdomains = [d]
        if rng.random() < cfg.mixed_course_p:
            d2 = rng.choice([x for x in domains if x != d])
            extra = [s for s in by_domain[d2] if skills[s]["depth"] <= 1]
            chosen += rng.sample(extra, min(len(extra), rng.randint(1, 2)))
            cdomains.append(d2)
        # Most courses supply their own prerequisites; some build on skills from other courses.
        if rng.random() < cfg.self_contained_p[LEVELS.index(level)]:
            todo = list(chosen)
            while todo:
                for p in skills[todo.pop()]["prereqs"]:
                    if p not in chosen and skills[p]["domain"] == d:
                        chosen.append(p)
                        todo.append(p)
        key = frozenset(chosen)
        if key in seen_sets:
            continue
        seen_sets.add(key)
        order = sorted(chosen, key=lambda s: (skills[s]["depth"], rng.random()))
        cid = slug("c")
        title = f"{LEVEL_TITLE[level]} {d.lower()}: {rng.choice(SUFFIX)}"
        while title in titles:
            title += " II"
        titles.add(title)
        lessons = []
        for s in order:
            parts = 2 if rng.random() < cfg.duplicate_lesson_p else 1
            for part in range(parts):
                stem = skills[s]["stem"]
                ltitle = stem.capitalize() + (f" (part {part + 1})" if parts > 1 else "")
                dur = _duration(rng, cfg)
                reqs = sorted(skills[s]["prereqs"])
                if level == "advanced" and rng.random() < cfg.unknown_req_p:
                    reqs = sorted(set(reqs) | {rng.choice(unknown)})
                lessons.append({
                    "id": slug("l"), "title": ltitle, "duration": dur, "skill": s,
                    "requires": reqs,
                    "summary": f"Explains {stem} in {skills[s]['domain'].lower()} with a worked example.",
                    "chapters": _chapters(rng, dur, ltitle, skills[s]["domain"]),
                })
        cskills = list(dict.fromkeys(l["skill"] for l in lessons))
        catalog.append({
            "id": cid, "title": title,
            "description": f"{level.capitalize()} course on {d.lower()} covering "
                           + ", ".join(skills[s]["stem"] for s in cskills) + ".",
            "skills": cskills, "lessons": lessons,
        })
        pop = rng.lognormvariate(0, 0.9) * {"intro": 1.5, "working": 1.0, "advanced": 0.6}[level]
        course_meta[cid] = {"domain": d, "domains": cdomains, "level": level, "popularity": pop}
    return World(config=cfg, catalog=catalog, skills=skills, unknown_skills=unknown,
                 course_meta=course_meta)


def config_dict(cfg: WorldConfig):
    return asdict(cfg)
