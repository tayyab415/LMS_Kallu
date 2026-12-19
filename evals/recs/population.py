"""Simulated learners with hidden preferences, noisy time-ordered traces and
held-out future enrolments. Independent of ``learning.*``.

Each learner dict has:
  id, cohort, process (dominant preference process), weights,
  state      -> the only thing a candidate ever sees (contract shape)
  future     -> held-out next courses, gains {course: 3/2/1}
  expected   -> noise-free future utility per open course (for the ceiling only)
  mastered   -> true mastered skills at evaluation time (hidden)
  contexts   -> plan contexts [{course, role, budget}]
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import asdict, dataclass

from .world import World

COHORTS = ("cold", "typical", "skip", "diagnostic", "contradictory",
           "returning", "short_time", "support", "seeker")
PROCESSES = ("affinity", "goal", "progression", "popularity", "recency", "short", "support")
# Dirichlet concentration over PROCESSES, per cohort.
ALPHA = {
    "cold":          (1.5, 1.5, 0.6, 2.0, 0.0, 0.8, 0.0),
    "typical":       (1.0, 1.2, 1.0, 0.8, 0.8, 0.4, 0.3),
    "skip":          (0.8, 0.8, 2.0, 0.4, 0.6, 0.3, 0.1),
    "diagnostic":    (1.0, 0.8, 1.5, 0.5, 0.6, 0.3, 0.4),
    "contradictory": (1.5, 1.5, 0.8, 0.5, 0.8, 0.3, 0.3),
    "returning":     (0.8, 0.6, 0.8, 0.4, 2.0, 0.3, 0.3),
    "short_time":    (0.8, 0.6, 0.6, 0.6, 0.6, 2.5, 0.2),
    "support":       (0.6, 0.6, 0.6, 0.4, 0.6, 0.4, 2.5),
    "seeker":        (1.0, 1.0, 1.0, 0.8, 0.8, 0.5, 0.2),
}
EXPERIENCE = {"skip": (0.65, 0.95), "support": (0.0, 0.2), "cold": (0.0, 0.6)}
HISTORY = {"cold": (0, 0), "returning": (3, 5), "skip": (1, 2)}
GAINS = (3, 2, 1)


@dataclass(frozen=True)
class PopulationConfig:
    seed: int
    n_per_cohort: int = 60
    n_future: int = 3
    signal_scale: float = 2.5
    noise_scale: float = 1.0
    learn_p: float = 0.7
    support_learn_p: float = 0.4


def _dirichlet(rng, alphas):
    xs = [rng.gammavariate(a, 1.0) if a > 0 else 0.0 for a in alphas]
    s = sum(xs) or 1.0
    return [x / s for x in xs]


def _gumbel(rng):
    u = min(max(rng.random(), 1e-12), 1 - 1e-12)
    return -math.log(-math.log(u))


def _z(values):
    n = len(values)
    if n < 2:
        return [0.0] * n
    m = sum(values) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / n)
    return [0.0] * n if sd < 1e-9 else [(v - m) / sd for v in values]


class _Sim:
    def __init__(self, world: World, cfg: PopulationConfig, idx: int, cohort: str):
        self.w, self.cfg, self.cohort = world, cfg, cohort
        self.rng = random.Random(f"learner:{cfg.seed}:{idx}")
        rng = self.rng
        self.id = f"u{idx:04d}-" + "".join(rng.choice("abcdefghjkmnpqrstuvwxyz") for _ in range(4))
        self.domains = sorted({m["domain"] for m in world.skills.values()})
        aff = _dirichlet(rng, [0.5] * len(self.domains))
        self.aff = dict(zip(self.domains, aff))
        self.weights = dict(zip(PROCESSES, _dirichlet(rng, ALPHA[cohort])))
        lo, hi = EXPERIENCE.get(cohort, (0.1, 0.6))
        self.exp = rng.uniform(lo, hi)
        self.mastered = set()
        top = max(self.aff.values())
        for s in sorted(world.skills, key=lambda s: world.skills[s]["depth"]):
            meta = world.skills[s]
            if all(p in self.mastered for p in meta["prereqs"]):
                p = self.exp * 1.4 - 0.22 * meta["depth"] + 0.25 * self.aff[meta["domain"]] / top
                if rng.random() < p:
                    self.mastered.add(s)
        # Hidden goals: skills the learner wants, mostly unmastered, in liked domains.
        doms = list(self.aff)
        goal_dom = rng.choices(doms, weights=[self.aff[d] ** 2 + 1e-9 for d in doms])[0]
        pool = [s for s in world.skills if world.skills[s]["domain"] == goal_dom and s in world.teaching]
        wanted = [s for s in pool if s not in self.mastered] or pool
        self.goals = set(rng.sample(wanted, min(len(wanted), rng.randint(1, 3))))
        if rng.random() < 0.3:
            self.goals.add(rng.choice([s for s in world.skills if s in world.teaching]))
        self.failed = set()
        self.last_course = None
        self.state = {"enrolled": [], "interests": [], "attempts": [], "activity": [], "progress": {}}

    # ---- utility -----------------------------------------------------------
    def components(self, cid):
        w, c = self.w, self.w.course_index[cid]
        meta = w.course_meta[cid]
        top = max(self.aff.values()) or 1.0
        aff = sum(self.aff[w.skill_domain(s)] for s in c["skills"]) / len(c["skills"]) / top
        n = len(c["lessons"])
        known = sum(1 for l in c["lessons"] if l["skill"] in self.mastered) / n
        taught = {l["skill"] for l in c["lessons"]}
        blocked = sum(1 for l in c["lessons"]
                      if any(r not in self.mastered and r not in taught for r in l["requires"])) / n
        ready = sum(1 for l in c["lessons"] if l["skill"] not in self.mastered
                    and all(r in self.mastered or r in taught for r in l["requires"])) / n
        prog = ready - 0.6 * known - 0.4 * blocked
        open_goals = self.goals - self.mastered
        goal = len(set(c["skills"]) & open_goals) / max(1, len(open_goals)) if open_goals else 0.0
        pop = math.log(meta["popularity"])
        rec = 0.0
        if self.last_course:
            last = w.course_index[self.last_course]
            ldom = w.course_meta[self.last_course]["domain"]
            lsk = set(last["skills"])
            rec = (sum(1 for s in c["skills"] if w.skill_domain(s) == ldom) / len(c["skills"])
                   + len((set(c["skills"]) | {r for l in c["lessons"] for r in l["requires"]}) & lsk)
                   / max(1, len(c["skills"])))
        short = -math.log(sum(l["duration"] for l in c["lessons"]))
        need = set(self.failed)
        for s in self.failed:
            need |= set(w.skills[s]["prereqs"])
        sup = len(set(c["skills"]) & need) / len(c["skills"]) if need else 0.0
        return [aff, goal, prog, pop, rec, short, sup]

    def utilities(self, open_ids):
        comps = [self.components(c) for c in open_ids]
        cols = [_z([row[j] for row in comps]) for j in range(len(PROCESSES))]
        ws = [self.weights[p] for p in PROCESSES]
        return {cid: self.cfg.signal_scale * sum(ws[j] * cols[j][i] for j in range(len(PROCESSES)))
                for i, cid in enumerate(open_ids)}

    def draw(self, n):
        """Plackett-Luce draw of n courses from the current utility."""
        open_ids = [c["id"] for c in self.w.catalog if c["id"] not in self.state["enrolled"]]
        u = self.utilities(open_ids)
        noisy = {c: u[c] + self.cfg.noise_scale * _gumbel(self.rng) for c in open_ids}
        return sorted(open_ids, key=lambda c: -noisy[c])[:n], u

    # ---- traces ------------------------------------------------------------
    def act(self, lesson, kind, value):
        self.state["activity"].append({"lesson": lesson, "type": kind, "value": value})

    def attempt(self, skill, correct, kind, lesson):
        self.state["attempts"].append({"skill": skill, "correct": bool(correct), "kind": kind, "lesson": lesson})
        if correct:
            self.failed.discard(skill)
        else:
            self.failed.add(skill)

    def diagnostics(self, n):
        rng, w = self.rng, self.w
        doms = sorted(self.aff, key=lambda d: -self.aff[d])[:2]
        pool = [s for s in w.skills if w.skills[s]["domain"] in doms and w.skills[s]["depth"] <= 2
                and s in w.teaching]
        for s in rng.sample(pool, min(n, len(pool))):
            ok = rng.random() < (0.92 if s in self.mastered else 0.1)
            self.attempt(s, ok, "diagnostic", rng.choice(w.teaching[s]))

    def study(self, cid, complete):
        rng, c = self.rng, self.w.course_index[cid]
        lessons = c["lessons"]
        stop = len(lessons) if complete else rng.randint(1, max(1, len(lessons) - 1))
        support = self.cohort == "support"
        for i, l in enumerate(lessons[:stop]):
            lid, dur, skill = l["id"], l["duration"], l["skill"]
            mastered = skill in self.mastered
            last_partial = (not complete) and i == stop - 1
            if self.cohort == "seeker" and rng.random() < 0.6:
                # Skim: jump to the end without watching. Must never read as mastery.
                self.act(lid, "watch", round(dur * rng.uniform(0.03, 0.12), 1))
                for frac in sorted(rng.uniform(0.2, 0.95) for _ in range(rng.randint(2, 4))):
                    self.act(lid, "seek", round(dur * frac, 1))
                self.act(lid, "speed", 2.0)
                self.act(lid, "seek", float(dur - rng.randint(0, 8)))
                self.state["progress"][lid] = {"seconds": round(dur * rng.uniform(0.05, 0.25), 1),
                                               "position": float(dur - rng.randint(0, 8))}
                continue
            if rng.random() < 0.08 and not last_partial:
                continue  # skipped this lesson entirely
            if last_partial:
                frac = rng.uniform(0.1, 0.7)
            elif rng.random() < 0.85:
                frac = rng.uniform(0.9, 1.0)
            else:
                frac = rng.uniform(0.4, 0.89)
            seconds = round(dur * frac, 1)
            parts = rng.randint(1, 3)
            for _ in range(parts):
                self.act(lid, "watch", round(seconds / parts, 1))
            if rng.random() < 0.05:
                self.act(lid, "watch", round(seconds / parts, 1))  # duplicate event noise
            if mastered and rng.random() < 0.5:
                self.act(lid, "speed", rng.choice((1.25, 1.5, 2.0)))
            if rng.random() < 0.4:
                self.act(lid, "pause", round(seconds * rng.random(), 1))
            if not mastered and rng.random() < 0.35:
                self.act(lid, "replay", round(rng.uniform(10, 60), 1))
            if rng.random() < (0.3 if mastered else 0.5):
                self.act(lid, "seek", round(dur * rng.random(), 1))
            help_p = (0.6 if support else 0.15) * (1.0 if not mastered else 0.4)
            for kind in ("transcript", "explain", "help"):
                if rng.random() < help_p:
                    self.act(lid, kind, 1)
            if rng.random() < 0.03:
                other = rng.choice(lessons)["id"]
                self.act(other, rng.choice(("help", "seek")), 1)
            self.state["progress"][lid] = {"seconds": seconds,
                                           "position": float(dur) if frac >= 0.97 else seconds}
            ready = all(r in self.mastered for r in l["requires"])
            if not mastered and ready:
                p = self.cfg.support_learn_p if support else self.cfg.learn_p
                if rng.random() < (p if frac >= 0.9 else p * frac * 0.5):
                    self.mastered.add(skill)
                    mastered = True
            if rng.random() < (0.75 if support else 0.55):
                self.attempt(skill, rng.random() < (0.85 if mastered else 0.35), "practice", lid)
            if rng.random() < 0.25:
                self.attempt(skill, rng.random() < (0.9 if mastered else 0.15), "independent", lid)

    def interests(self, contradictory):
        """Stated interests: a noisy copy of hidden goals. Contradictory learners
        state interests in their least-liked domain, unrelated to their goals."""
        rng, w = self.rng, self.w
        if contradictory:
            dom = min(self.aff, key=lambda d: self.aff[d])
            pool = [s for s in w.skills if w.skills[s]["domain"] == dom and s in w.teaching]
            return rng.sample(pool, min(len(pool), rng.randint(1, 3)))
        goals = sorted(self.goals)
        picks = [g for g in goals if rng.random() < 0.75] or goals[:1]
        if rng.random() < 0.25:
            picks.append(rng.choice([s for s in w.skills if s in w.teaching]))
        return list(dict.fromkeys(picks))


def simulate_learner(world: World, cfg: PopulationConfig, idx: int, cohort: str) -> dict:
    sim = _Sim(world, cfg, idx, cohort)
    rng = sim.rng
    contradictory = cohort == "contradictory"
    has_interests = rng.random() < (0.5 if cohort == "cold" else 0.75) or contradictory
    if has_interests:
        sim.state["interests"] = sim.interests(contradictory)
    if cohort in ("skip", "diagnostic"):
        sim.diagnostics(rng.randint(3, 8))
    lo, hi = HISTORY.get(cohort, (1, 3))
    n_hist = rng.randint(lo, hi)
    for t in range(n_hist):
        (cid,), _ = sim.draw(1)
        sim.state["enrolled"].append(cid)
        last = t == n_hist - 1
        complete = (rng.random() < 0.3) if last else (rng.random() < 0.75)
        sim.study(cid, complete)
        sim.last_course = cid
        dom = world.course_meta[cid]["domain"]
        drift = 0.15 + 0.5 * sim.weights["recency"]
        for d in sim.aff:
            sim.aff[d] = (1 - drift) * sim.aff[d] + (drift if d == dom else 0.0)
    if contradictory:
        watched = [lid for lid, p in sim.state["progress"].items()
                   if p["seconds"] >= 0.9 * world.lesson_index[lid][1]["duration"]]
        for lid in rng.sample(watched, min(2, len(watched))):
            skill = world.lesson_index[lid][1]["skill"]
            if rng.random() < 0.5:
                sim.attempt(skill, True, "practice", lid)
            sim.attempt(skill, False, rng.choice(("independent", "practice")), lid)
            if rng.random() < 0.7:
                sim.mastered.discard(skill)
    future, expected = sim.draw(cfg.n_future)
    state = sim.state
    if cohort == "cold" and not has_interests:
        state = {}
    elif rng.random() < 0.15:
        state = {k: v for k, v in state.items() if v}  # optional fields may be missing
    contexts = []
    budgets = (300, 600, 900, 1200) if cohort == "short_time" else (None, None, 900, 1800, 3600)
    if sim.state["enrolled"]:
        contexts.append({"course": sim.state["enrolled"][-1], "role": "current", "budget": rng.choice(budgets)})
    contexts.append({"course": future[0], "role": "next", "budget": rng.choice(budgets)})
    if rng.random() < 0.4:
        enrolled = set(sim.state["enrolled"]) | {future[0]}
        taught_ok = lambda c: any(r not in sim.mastered and r not in {l["skill"] for l in c["lessons"]}
                                  for l in c["lessons"] for r in l["requires"])
        pool = [c["id"] for c in world.catalog if c["id"] not in enrolled and taught_ok(c)]
        if pool:
            contexts.append({"course": rng.choice(pool), "role": "blocked", "budget": rng.choice(budgets)})
    top_w = max(sim.weights, key=lambda p: sim.weights[p])
    return {
        "id": sim.id, "cohort": cohort, "process": top_w,
        "weights": {k: round(v, 4) for k, v in sim.weights.items()},
        "state": state,
        "future": future, "gains": {c: GAINS[i] for i, c in enumerate(future)},
        "expected": expected, "mastered": sorted(sim.mastered), "goals": sorted(sim.goals),
        "contexts": contexts,
    }


def build_population(world: World, cfg: PopulationConfig, cohorts=COHORTS) -> list:
    learners, idx = [], 0
    for cohort in cohorts:
        for _ in range(cfg.n_per_cohort):
            learners.append(simulate_learner(world, cfg, idx, cohort))
            idx += 1
    return learners


def population_fingerprint(learners):
    blob = json.dumps([{k: l[k] for k in ("id", "state", "future", "mastered", "contexts")}
                       for l in learners], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def config_dict(cfg: PopulationConfig):
    return asdict(cfg)
