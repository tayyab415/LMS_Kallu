"""CLI: python3 -m evals.recs {describe,run,smoke} ...

Guards:
- dev/test: refuses to overwrite an existing run folder unless --force.
- holdout: needs --confirm-holdout, never accepts --force or a custom size,
  never overwrites, and appends every run to runs/holdout/LEDGER.jsonl.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import platform
import re
import shutil
import sys
import time
from collections import Counter

from . import splits
from .baselines import baseline_systems, ceiling_system
from .population import config_dict as pop_dict, population_fingerprint
from .report import examples_md, report_md
from .runner import K, evaluate, load_candidate, observed_counts, summarize
from .smoke import EXPECTED, smoke_systems
from .world import config_dict as world_dict

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parent / "runs"
HARD = {"exception", "nondeterministic", "mutated_input", "seek_invariance"}


class GuardError(SystemExit):
    pass


def _slug(text):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text).strip("-")[:60] or "run"


def resolve_out(root, split, name, force, confirm_holdout, n_per_cohort=None):
    """All guard checks happen here, before any holdout data is built."""
    root = pathlib.Path(root)
    out = root / split / _slug(name)
    if split == "holdout":
        if not confirm_holdout:
            raise GuardError("holdout is locked: pass --confirm-holdout (parent agent's final run only)")
        if force:
            raise GuardError("--force is never allowed on holdout")
        if n_per_cohort is not None:
            raise GuardError("holdout size is fixed; drop --n-per-cohort")
        if out.exists():
            raise GuardError(f"holdout run {out} exists; holdout results are never overwritten")
    elif confirm_holdout:
        raise GuardError("--confirm-holdout only applies to --split holdout")
    elif out.exists() and not force:
        raise GuardError(f"{out} exists; pick another --name or pass --force to overwrite a {split} run")
    return out


def _versions():
    v = {"python": platform.python_version()}
    for mod in ("numpy", "sklearn"):
        try:
            v[mod] = __import__(mod).__version__
        except Exception:
            v[mod] = None
    return v


def _write(out, split, name, spec, world, learners, pop_cfg, systems, res, summary, args, wall, focus):
    tmp = out.with_name(out.name + ".partial")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    manifest = {
        "split": split, "name": name, "k": K, "bootstrap_seed": 99, "bootstrap_resamples": 2000,
        "world_config": world_dict(spec.world), "population_config": pop_dict(pop_cfg),
        "world_fingerprint": world.fingerprint(), "population_fingerprint": population_fingerprint(learners),
        "n_learners": len(learners), "cohorts": dict(Counter(l["cohort"] for l in learners)),
        "systems": [{"name": s.name, "kind": s.kind, **s.source} for s in systems],
        "versions": _versions(), "argv": sys.argv, "wall_seconds": round(wall, 2),
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "protocol": "evals/recs/PROTOCOL.md",
    }
    (tmp / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (tmp / "summary.json").write_text(json.dumps(summary, indent=2))
    for key, fname in (("rec", "rec_rows.jsonl"), ("plan", "plan_rows.jsonl"),
                       ("reason", "reason_rows.jsonl"), ("failures", "failures.jsonl")):
        with open(tmp / fname, "w") as fh:
            for r in res[key]:
                fh.write(json.dumps(r) + "\n")
    (tmp / "report.md").write_text(report_md(summary, manifest))
    (tmp / "examples.md").write_text(examples_md(world, learners, res, summary, focus))
    if out.exists():
        shutil.rmtree(out)  # only reachable for dev/test with --force
    tmp.rename(out)
    return manifest


def _systems(learners, world, extra):
    counts = observed_counts(learners)
    return baseline_systems(counts) + [ceiling_system(world)] + extra, counts


def cmd_describe(args):
    if args.split == "holdout":
        raise GuardError("describe is not available for holdout")
    spec, world, learners, pop_cfg = splits.load_split(args.split, n_per_cohort=args.n_per_cohort)
    print(json.dumps({
        "split": args.split, "world_fingerprint": world.fingerprint(),
        "population_fingerprint": population_fingerprint(learners),
        "courses": len(world.catalog), "lessons": sum(len(c["lessons"]) for c in world.catalog),
        "skills": len(world.skills), "levels": dict(Counter(m["level"] for m in world.course_meta.values())),
        "learners": len(learners), "cohorts": dict(Counter(l["cohort"] for l in learners)),
        "dominant_process": dict(Counter(l["process"] for l in learners)),
        "plan_contexts": dict(Counter(c["role"] for l in learners for c in l["contexts"])),
    }, indent=2))


def cmd_run(args):
    name = args.name or "+".join(args.candidate or ["baselines"])
    out = resolve_out(args.runs_root, args.split, name, args.force, args.confirm_holdout, args.n_per_cohort)
    key = splits._HOLDOUT_KEY if args.split == "holdout" else None
    t0 = time.time()
    spec, world, learners, pop_cfg = splits.load_split(args.split, holdout_key=key, n_per_cohort=args.n_per_cohort)
    counts = observed_counts(learners)
    cands = [load_candidate(c, counts, pass_catalog=args.plan_catalog) for c in (args.candidate or [])]
    for c in cands:
        if c.source.get("missing"):
            print(f"warning: {c.name} lacks {c.source['missing']}", file=sys.stderr)
    systems, _ = _systems(learners, world, cands)
    res = evaluate(systems, world, learners, check_determinism=not args.no_determinism)
    summary = summarize(systems, world, learners, res)
    focus = [c.name for c in cands]
    manifest = _write(out, args.split, name, spec, world, learners, pop_cfg, systems, res, summary,
                      args, time.time() - t0, focus)
    if args.split == "holdout":
        ledger = pathlib.Path(args.runs_root) / "holdout" / "LEDGER.jsonl"
        with open(ledger, "a") as fh:
            fh.write(json.dumps({"name": name, "created_utc": manifest["created_utc"],
                                 "systems": manifest["systems"]}) + "\n")
    print(f"wrote {out}")
    _print_brief(summary, focus)
    if args.fail_on_guardrail:
        bad = [k for k in summary["hard_failures"] if k.split("|")[0] in focus]
        if bad:
            print("hard guardrail failures: " + ", ".join(bad), file=sys.stderr)
            return 1
    return 0


def _print_brief(summary, focus):
    best = summary.get("best_baseline")
    for n, e in summary["systems"].items():
        if n in focus or n == best or n == "ceiling":
            print(f"  {n:28s} NDCG@3 {e['ndcg']['mean']:.3f} [{e['ndcg']['lo']:.3f}, {e['ndcg']['hi']:.3f}]"
                  f"  failures {sum(e['failures'].values())}")
    for n in focus:
        if n in summary["plan"]:
            p = summary["plan"][n]
            print(f"  {n:28s} plan coverage {p['needed_coverage']['mean']:.3f}  plan failures {p['failures'] or 0}")


def cmd_smoke(args):
    if args.split == "holdout":
        raise GuardError("smoke never runs on holdout")
    out = resolve_out(args.runs_root, args.split, args.name, args.force, False, args.n_per_cohort)
    t0 = time.time()
    spec, world, learners, pop_cfg = splits.load_split(args.split, n_per_cohort=args.n_per_cohort)
    counts = observed_counts(learners)
    smokes = list(smoke_systems(counts).values())
    systems, _ = _systems(learners, world, smokes)
    res = evaluate(systems, world, learners)
    summary = summarize(systems, world, learners, res)
    verdict = smoke_verdict(res)
    summary["smoke_verdict"] = verdict
    _write(out, args.split, args.name, spec, world, learners, pop_cfg, systems, res, summary, args,
           time.time() - t0, [s.name for s in smokes])
    print(f"wrote {out}")
    ok = True
    for name, v in verdict.items():
        flag = "ok " if v["ok"] else "MISS"
        ok &= v["ok"]
        print(f"  {flag} {name:24s} expected {sorted(v['expected']) or 'clean'}; got {sorted(v['got']) or 'clean'}")
    return 0 if ok else 1


def smoke_verdict(res):
    got = {}
    for f in res["failures"]:
        got.setdefault(f["system"], set()).add(f["code"])
    verdict = {}
    for short, exp in EXPECTED.items():
        name = f"smoke:{short}"
        g = got.get(name, set())
        verdict[name] = {"expected": sorted(exp), "got": sorted(g),
                         "ok": (exp <= g) if exp else not g}
    return verdict


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m evals.recs", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--split", default="dev", choices=sorted(splits.SPLITS))
        sp.add_argument("--runs-root", default=str(DEFAULT_ROOT))
        sp.add_argument("--n-per-cohort", type=int, default=None, help="dev/test only")

    d = sub.add_parser("describe", help="print split statistics (no candidate)")
    common(d)
    r = sub.add_parser("run", help="evaluate candidates against baselines")
    common(r)
    r.add_argument("--candidate", action="append",
                   help="learning.recommend | path/to/file.py | smoke:NAME | baseline:NAME (repeatable)")
    r.add_argument("--name", default=None)
    r.add_argument("--force", action="store_true", help="overwrite an existing dev/test run")
    r.add_argument("--confirm-holdout", action="store_true", help="required for the single holdout run")
    r.add_argument("--plan-catalog", action="store_true",
                   help="also pass catalog= to plan/reason if they accept it (beyond the contract)")
    r.add_argument("--no-determinism", action="store_true", help="skip repeat calls (faster)")
    r.add_argument("--fail-on-guardrail", action="store_true", help="exit 1 if a candidate breaks a hard rule")
    s = sub.add_parser("smoke", help="check every broken smoke candidate is caught")
    common(s)
    s.add_argument("--name", default="smoke")
    s.add_argument("--force", action="store_true")
    args = p.parse_args(argv)
    try:
        return {"describe": cmd_describe, "run": cmd_run, "smoke": cmd_smoke}[args.cmd](args) or 0
    except GuardError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
