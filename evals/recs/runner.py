"""Run systems over a split and score them. No network, no secrets."""
from __future__ import annotations

import copy
import hashlib
import importlib
import importlib.util
import inspect
import json
import pathlib
import statistics
import time
import traceback
from collections import Counter, defaultdict

from . import metrics as M
from . import rules as R
from .baselines import System, baseline_systems, ceiling_system
from .smoke import smoke_systems

K = 3


# ---- loading ----------------------------------------------------------------
def observed_counts(learners):
    return Counter(c for l in learners for c in (l["state"].get("enrolled") or []))


def _sha(path):
    try:
        return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()[:16]
    except OSError:
        return None


def _accepts_catalog(fn):
    try:
        return fn is not None and "catalog" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def load_candidate(spec, counts, pass_catalog=False):
    """spec: 'smoke:NAME', 'baseline:NAME', a module path, or a .py file.

    pass_catalog=True also hands catalog= to plan/reason when they accept it
    (beyond the contract; matches an app that passes the catalogue)."""
    if spec.startswith("smoke:"):
        smokes = smoke_systems(counts)
        name = spec.split(":", 1)[1]
        if name not in smokes:
            raise SystemExit(f"unknown smoke candidate {name!r}; choose from {sorted(smokes)}")
        return smokes[name]
    if spec.startswith("baseline:"):
        name = spec.split(":", 1)[1]
        for s in baseline_systems(counts):
            if s.name == name:
                return System(f"baseline:{name}", "candidate", s.recommend, s.plan, s.reason)
        raise SystemExit(f"unknown baseline {name!r}")
    if spec.endswith(".py"):
        path = pathlib.Path(spec).resolve()
        mod_spec = importlib.util.spec_from_file_location(f"_cand_{path.stem}", path)
        mod = importlib.util.module_from_spec(mod_spec)
        mod_spec.loader.exec_module(mod)
    else:
        try:
            mod = importlib.import_module(spec)
        except ImportError as e:
            raise SystemExit(f"cannot import candidate {spec!r}: {e}")
    src = getattr(mod, "__file__", None)
    name = spec + ("+catalog" if pass_catalog else "")
    return System(name, "candidate", pass_catalog=pass_catalog,
                  recommend=getattr(mod, "recommend", None),
                  plan=getattr(mod, "plan", None),
                  reason=getattr(mod, "reason", None),
                  source={"file": src, "sha256": _sha(src) if src else None,
                          "missing": [f for f in ("recommend", "plan", "reason") if not hasattr(mod, f)],
                          "pass_catalog": pass_catalog})


def _call(fn, *args, **kw):
    t = time.perf_counter()
    try:
        out, err = fn(*args, **kw), None
    except Exception as e:  # candidate bugs are data, not crashes
        tb = traceback.extract_tb(e.__traceback__)
        where = f"{pathlib.Path(tb[-1].filename).name}:{tb[-1].lineno}" if tb else "?"
        out, err = None, f"{type(e).__name__}: {e} ({where})"
    return out, err, (time.perf_counter() - t) * 1000


def _kw(S, fn, catalog):
    return {"catalog": copy.deepcopy(catalog)} if S.pass_catalog and _accepts_catalog(fn) else {}


def _same(a, b):
    try:
        return a == b
    except Exception:
        return False


# ---- evaluation -------------------------------------------------------------
def evaluate(systems, world, learners, k=K, check_determinism=True):
    catalog = world.catalog
    course_ids = set(world.course_index)
    all_lessons = [l for c in catalog for l in c["lessons"]]
    every_id = sorted(set(course_ids) | set(world.lesson_index) | set(world.skills)
                      | set(world.unknown_skills), key=len, reverse=True)
    universe_cache = {}
    rec_rows, plan_rows, reason_rows, failures = [], [], [], []

    def fail(system, task, learner, code, detail, **extra):
        failures.append({"system": system.name, "task": task, "learner": learner["id"],
                         "cohort": learner["cohort"], "code": code, "detail": str(detail)[:300], **extra})

    for L in learners:
        state = L["state"]
        enrolled = set(state.get("enrolled") or [])
        full_ev = R.Evidence(all_lessons, state)
        key = tuple(sorted(enrolled))
        if key not in universe_cache:
            universe_cache[key] = [c for c in sorted(course_ids) if c not in enrolled]
        universe = universe_cache[key]
        top_for_reason = {}

        for S in systems:
            if S.recommend is None:
                continue
            st = copy.deepcopy(state)
            cat = copy.deepcopy(catalog)
            if S.truth_aware:
                out, err, ms = _call(S.recommend, L, k)
            else:
                out, err, ms = _call(S.recommend, cat, st, k)
            fails, warns = ([("exception", err)], []) if err else R.check_rec(out, course_ids, enrolled, k)
            if not S.truth_aware and not err:
                if not _same(st, state) or not _same(cat, catalog):
                    fails.append(("mutated_input", "state" if not _same(st, state) else "catalog"))
                if check_determinism:
                    out2, err2, _ = _call(S.recommend, copy.deepcopy(catalog), copy.deepcopy(state), k)
                    if err2 or not _same(out, out2):
                        fails.append(("nondeterministic", f"{out} vs {out2}"))
            ranked = out if isinstance(out, list) else []
            valid = [c for c in M._topk(ranked, k) if c in course_ids and c not in enrolled]
            for c in valid:
                if not R.reachable(world.course_index[c], full_ev):
                    warns.append(("rec_unreachable", c))
            m = M.rank_metrics(ranked, L["future"], L["gains"], k)
            xcheck = None
            if not fails and len(ranked) == k and len(valid) == k:
                xcheck = M.sklearn_ndcg(ranked, L["gains"], universe, k)
            for code, d in fails:
                fail(S, "recommend", L, code, d)
            rec_rows.append({"system": S.name, "learner": L["id"], "cohort": L["cohort"],
                             "process": L["process"], "ranked": ranked if isinstance(ranked, list) else repr(out),
                             "future": L["future"], **m, "sk_ndcg": xcheck,
                             "failures": [c for c, _ in fails], "warnings": [c for c, _ in warns],
                             "error": err, "ms": round(ms, 3)})
            top_for_reason[S.name] = valid[0] if valid else None

        for S in systems:
            if S.reason is None:
                continue
            cid = top_for_reason.get(S.name) or L["future"][0]
            course = world.course_index[cid]
            st = copy.deepcopy(state)
            rkw = _kw(S, S.reason, catalog)
            out, err, ms = _call(S.reason, copy.deepcopy(course), st, **rkw)
            fails, warns = ([("exception", err)], []) if err else R.check_reason(out, every_id)
            if not err and not _same(st, state):
                fails.append(("mutated_input", "state"))
            if not err and check_determinism:
                out2, err2, _ = _call(S.reason, copy.deepcopy(course), copy.deepcopy(state), **_kw(S, S.reason, catalog))
                if err2 or out2 != out:
                    fails.append(("nondeterministic", f"{out!r} vs {out2!r}"))
            for code, d in fails:
                fail(S, "reason", L, code, d, course=cid)
            reason_rows.append({"system": S.name, "learner": L["id"], "cohort": L["cohort"], "course": cid,
                                "text": out if isinstance(out, str) else repr(out),
                                "failures": [c for c, _ in fails], "warnings": [c for c, _ in warns],
                                "ms": round(ms, 3)})

        mastered = set(L["mastered"])
        for ctx in L["contexts"]:
            course = world.course_index[ctx["course"]]
            budget = ctx["budget"]
            oracle = R.truth_plan(course, state, budget, mastered, all_lessons)
            for S in systems:
                if S.plan is None:
                    continue
                st = copy.deepcopy(state)
                if S.truth_aware:
                    out, err, ms = _call(S.plan, L, course, st, budget)
                else:
                    out, err, ms = _call(S.plan, copy.deepcopy(course), st, budget, **_kw(S, S.plan, catalog))
                if err:
                    fails, warns, clean = [("exception", err)], [], []
                else:
                    fails, warns, clean = R.check_plan(course, state, budget, out, all_lessons)
                seek_detail = None
                if not S.truth_aware and not err:
                    if not _same(st, state):
                        fails.append(("mutated_input", "state"))
                    if check_determinism:
                        out2, err2, _ = _call(S.plan, copy.deepcopy(course), copy.deepcopy(state), budget,
                                              **_kw(S, S.plan, catalog))
                        if err2 or not _same(out, out2):
                            fails.append(("nondeterministic", f"{out} vs {out2}"))
                    base = out if budget is None else _call(S.plan, copy.deepcopy(course), copy.deepcopy(state), None,
                                                            **_kw(S, S.plan, catalog))[0]
                    pert, perr, _ = _call(S.plan, copy.deepcopy(course), R.seek_perturb(course, state), None,
                                          **_kw(S, S.plan, catalog))
                    if isinstance(base, list) and isinstance(pert, list) and set(base) != set(pert):
                        dropped = sorted(set(base) - set(pert))
                        added = sorted(set(pert) - set(base))
                        seek_detail = {"dropped": dropped, "added": added}
                        fails.append(("seek_invariance", f"dropped {dropped} added {added}"))
                    elif perr:
                        fails.append(("seek_invariance", f"crashed on skim state: {perr}"))
                q = R.plan_quality(course, clean, budget, mastered, oracle, state)
                for code, d in fails:
                    fail(S, "plan", L, code, d, course=course["id"], role=ctx["role"], budget=budget)
                plan_rows.append({"system": S.name, "learner": L["id"], "cohort": L["cohort"],
                                  "course": course["id"], "role": ctx["role"], "budget": budget,
                                  "plan": out if isinstance(out, list) else repr(out), "oracle": oracle,
                                  **q, "failures": [c for c, _ in fails],
                                  "warnings": [c for c, _ in warns], "warn_detail": warns[:6],
                                  "seek": seek_detail, "error": err, "ms": round(ms, 3)})
    return {"rec": rec_rows, "plan": plan_rows, "reason": reason_rows, "failures": failures}


# ---- summary ----------------------------------------------------------------
REC_METRICS = ("ndcg", "recall", "hit", "next_hit", "mrr")
PLAN_METRICS = ("needed_coverage", "needed_precision", "waste_seconds", "first_useful", "revisit_recall")


def _mean(xs):
    xs = [float(x) for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def _pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None


def summarize(systems, world, learners, res, boot_seed=99, B=2000):
    lids = [l["id"] for l in learners]
    boot = M.Bootstrap(len(lids), B, boot_seed)
    by_sys = defaultdict(dict)
    for r in res["rec"]:
        by_sys[r["system"]][r["learner"]] = r
    out = {"n_learners": len(lids), "systems": {}, "paired": {}, "plan": {}, "reason": {}, "crosscheck": {}}
    course_ids = set(world.course_index)
    for S in systems:
        if S.recommend is None or S.name not in by_sys:
            continue
        rows = by_sys[S.name]
        entry = {"kind": S.kind}
        for m in REC_METRICS:
            mean, lo, hi = boot.ci([rows[i][m] for i in lids])
            entry[m] = {"mean": mean, "lo": lo, "hi": hi}
        cov = M.coverage([rows[i]["ranked"] for i in lids if isinstance(rows[i]["ranked"], list)], course_ids)
        entry.update(cov)
        entry["by_cohort"] = {c: _mean(r["ndcg"] for r in rows.values() if r["cohort"] == c)
                              for c in sorted({r["cohort"] for r in rows.values()})}
        entry["by_process"] = {p: _mean(r["ndcg"] for r in rows.values() if r["process"] == p)
                               for p in sorted({r["process"] for r in rows.values()})}
        entry["failures"] = dict(Counter(c for r in rows.values() for c in set(r["failures"])))
        entry["warnings"] = dict(Counter(c for r in rows.values() for c in set(r["warnings"])))
        ms = [r["ms"] for r in rows.values()]
        entry["ms_p50"], entry["ms_p95"] = _pct(ms, 0.5), _pct(ms, 0.95)
        out["systems"][S.name] = entry

    baselines = [S.name for S in systems if S.kind == "baseline" and S.name in out["systems"]]
    if baselines:
        best = max(baselines, key=lambda b: out["systems"][b]["ndcg"]["mean"])
        out["best_baseline"] = best
    for S in systems:
        if S.name not in out["systems"] or S.kind == "baseline":
            continue
        comp = {}
        for b in baselines:
            diffs = [by_sys[S.name][i]["ndcg"] - by_sys[b][i]["ndcg"] for i in lids]
            mean, lo, hi = boot.ci(diffs)
            w, l_, p = M.sign_test(diffs)
            per_cohort = {}
            for c in sorted({l["cohort"] for l in learners}):
                ids = [l["id"] for l in learners if l["cohort"] == c]
                per_cohort[c] = _mean(by_sys[S.name][i]["ndcg"] - by_sys[b][i]["ndcg"] for i in ids)
            comp[b] = {"mean": mean, "lo": lo, "hi": hi, "wins": w, "losses": l_,
                       "ties": len(diffs) - w - l_, "sign_p": p, "by_cohort": per_cohort}
        out["paired"][S.name] = comp

    sk = [(r["ndcg"], r["sk_ndcg"]) for r in res["rec"] if r["sk_ndcg"] is not None]
    out["crosscheck"] = {"rows": len(sk), "max_abs_diff": max((abs(a - b) for a, b in sk), default=None),
                         "tool": "sklearn.metrics.ndcg_score" if sk else "unavailable"}

    plan_by = defaultdict(list)
    for r in res["plan"]:
        plan_by[r["system"]].append(r)
    for name, rows in plan_by.items():
        entry = {"contexts": len(rows)}
        for m in PLAN_METRICS:
            mean, lo, hi = M.ci_any([float(r[m]) if r[m] is not None else None for r in rows], boot_seed, B)
            entry[m] = {"mean": mean, "lo": lo, "hi": hi,
                        "n": sum(1 for r in rows if r[m] is not None)}
        entry["failures"] = dict(Counter(c for r in rows for c in set(r["failures"])))
        entry["warnings"] = dict(Counter(c for r in rows for c in set(r["warnings"])))
        entry["by_cohort_coverage"] = {c: _mean(r["needed_coverage"] for r in rows if r["cohort"] == c)
                                       for c in sorted({r["cohort"] for r in rows})}
        entry["by_role_coverage"] = {c: _mean(r["needed_coverage"] for r in rows if r["role"] == c)
                                     for c in sorted({r["role"] for r in rows})}
        ms = [r["ms"] for r in rows]
        entry["ms_p50"], entry["ms_p95"] = _pct(ms, 0.5), _pct(ms, 0.95)
        out["plan"][name] = entry
    # paired plan comparison against the order_fill baseline on the same contexts
    if "order_fill" in plan_by:
        ref = {(r["learner"], r["course"], r["role"]): r for r in plan_by["order_fill"]}
        for name, rows in plan_by.items():
            if name == "order_fill":
                continue
            d = [r["needed_coverage"] - ref[k]["needed_coverage"] for r in rows
                 for k in [(r["learner"], r["course"], r["role"])]
                 if r["needed_coverage"] is not None and ref[k]["needed_coverage"] is not None]
            mean, lo, hi = M.ci_any(d, boot_seed, B)
            w, l_, p = M.sign_test(d)
            out["plan"][name]["vs_order_fill_coverage"] = {"mean": mean, "lo": lo, "hi": hi,
                                                            "wins": w, "losses": l_, "sign_p": p}
    reason_by = defaultdict(list)
    for r in res["reason"]:
        reason_by[r["system"]].append(r)
    for name, rows in reason_by.items():
        out["reason"][name] = {"n": len(rows),
                               "failures": dict(Counter(c for r in rows for c in set(r["failures"]))),
                               "warnings": dict(Counter(c for r in rows for c in set(r["warnings"]))),
                               "samples": [r["text"] for r in rows[:: max(1, len(rows) // 3)]][:3]}
    hard = Counter()
    for f in res["failures"]:
        hard[(f["system"], f["code"])] += 1
    out["hard_failures"] = {f"{s}|{c}": n for (s, c), n in sorted(hard.items())}
    return out
