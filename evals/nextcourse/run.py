"""Next-item replay on OULAD (protocol nextcourse-v1). Developer-only.

  python -m evals.nextcourse.run --split dev
  python -m evals.nextcourse.run --split dev --candidate my.module   # repeatable
  python -m evals.nextcourse.run --split dev --tune                  # dev-only grid for peer_next
  python -m evals.nextcourse.run --freeze
  python -m evals.nextcourse.run --split final --confirm-holdout [--candidate ...]

Aggregate scores only. No per-learner rows are written.
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse  # noqa: E402
import hashlib  # noqa: E402
import importlib  # noqa: E402
import itertools  # noqa: E402
import json  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from collections import defaultdict  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

from . import data as D  # noqa: E402
from .methods import CONTROLS, LEAKY  # noqa: E402
from .metrics import Bootstrap, random_expectation, score_ranking  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results"
FREEZE = HERE / "FREEZE.json"
FINAL_LOG = ROOT / ".local" / "nextcourse" / "final-runs.log"
PRODUCT = "learning.recommend"
CANDIDATE = "evals.nextcourse.candidates.peer_next"
FROZEN_FILES = ["PROTOCOL.md", "data.py", "methods.py", "metrics.py", "run.py", "prepare.py",
                "fetch.py", "candidates/peer_next.py", "candidates/peer_next.json"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def module_sha(name: str) -> str:
    mod = importlib.import_module(name)
    return sha(Path(mod.__file__))


def load_ranker(name: str):
    mod = importlib.import_module(name)
    fn = getattr(mod, "recommend", None)
    if not callable(fn):
        raise SystemExit(f"{name} has no callable recommend(catalog, state, k=3)")
    return fn


def _call(fn, catalog_json, state, k=3):
    """Fresh copies per call so no ranker can leak state across cases."""
    try:
        out = fn(json.loads(catalog_json), json.loads(json.dumps(state)), k)
        return (list(out) if isinstance(out, (list, tuple)) else []), None
    except Exception as e:  # counted, scored as an empty list
        return [], f"{type(e).__name__}: {e}"[:200]


def evaluate(split, rankers, *, confirm=False, negative=False, limit_runs=None, cutoffs=D.CUTOFFS,
             per_group=D.PER_GROUP, resamples=1000, log=print):
    data = D.load_split(split, confirm_holdout=confirm)
    names = list(CONTROLS) + list(rankers) + list(LEAKY)
    if negative:
        names += ["peer_next_signals_shuffled", "peer_next_other_learner"]
    per = defaultdict(lambda: defaultdict(list))
    shown = defaultdict(set)
    universe = set()
    students, runs, n_cands, n_tg = [], [], [], []
    errors = defaultdict(list)
    rnd = defaultdict(list)
    t0 = time.time()
    peer = importlib.import_module(CANDIDATE) if negative else None
    for g in D.iter_groups(data, cutoffs=cutoffs, per_group=per_group, runs=limit_runs):
        cat_json = json.dumps(g.catalog, sort_keys=True)
        cat_hash = hashlib.sha256(cat_json.encode()).hexdigest()
        if negative:
            shuf = json.loads(cat_json)
            blocks = [c["signals"] for c in shuf]
            random.Random(f"{g.run}:{g.cutoff}").shuffle(blocks)
            for c, b in zip(shuf, blocks):
                c["signals"] = b
            shuf_json = json.dumps(shuf)
        for ci, case in enumerate(g.cases):
            students.append(case.student)
            runs.append(g.module)
            n_cands.append(len(case.candidates))
            n_tg.append(len(case.targets))
            universe.update((g.run, i) for i in case.candidates)
            r = random_expectation(len(case.candidates), len(case.targets))
            for m, v in r.items():
                rnd[m].append(v)
            outs = {}
            for name, fn in CONTROLS.items():
                outs[name] = fn(g, case)
            for name, fn in LEAKY.items():
                outs[name] = fn(g, case)
            for name, fn in rankers.items():
                outs[name], err = _call(fn, cat_json, case.state)
                if err:
                    errors[name].append(err)
            if negative:
                outs["peer_next_signals_shuffled"], _ = _call(peer.recommend, shuf_json, case.state)
                # Keep this learner's opened set (so candidates match) and swap
                # only the activity sequence for another sampled learner's.
                other = dict(case.state, activity=g.cases[(ci + 1) % len(g.cases)].state["activity"])
                outs["peer_next_other_learner"], _ = _call(peer.recommend, cat_json, other)
            for name in names:
                s = score_ranking(outs[name], case.targets, case.candidates)
                for m, v in s.items():
                    per[name][m].append(v)
                shown[name].update((g.run, i) for i in outs[name][:3] if i in case.candidates)
        if hashlib.sha256(json.dumps(g.catalog, sort_keys=True).encode()).hexdigest() != cat_hash:
            raise SystemExit(f"catalogue mutated in {g.run} c={g.cutoff}")
        log(f"  {g.run} c={g.cutoff}: {len(g.cases)} cases ({time.time()-t0:.0f}s)")
    if not students:
        raise SystemExit("no cases")
    bs = Bootstrap(students, resamples=resamples)
    out = {"protocol": D.PROTOCOL_ID, "split": split, "cases": len(students),
           "learners": len(set(students)), "mean_candidates": float(np.mean(n_cands)),
           "mean_targets": float(np.mean(n_tg)), "candidate_universe": len(universe),
           "seconds": round(time.time() - t0, 1), "methods": {}, "paired": {}, "by_module": {}}
    out["methods"]["random_expected"] = {m: bs.summary(v) for m, v in rnd.items() if m != "invalid"}
    for name in names:
        res = {m: bs.summary(per[name][m]) for m in ("ndcg@3", "hit@3", "recall@3")}
        res["hits"] = int(sum(per[name]["hit@3"]))
        res["invalid_slots"] = int(sum(per[name]["invalid"]))
        res["coverage"] = len(shown[name]) / len(universe)
        res["exceptions"] = len(errors.get(name, []))
        if errors.get(name):
            res["first_exception"] = errors[name][0]
        out["methods"][name] = res
    nd = {n: per[n]["ndcg@3"] for n in names}
    nd["random_expected"] = rnd["ndcg@3"]
    controls = list(CONTROLS)
    best = max(controls, key=lambda n: np.mean(nd[n]))
    frozen_best = None
    if FREEZE.exists():
        frozen_best = json.loads(FREEZE.read_text()).get("best_dev_control")
    out["best_control_this_split"] = best
    refs = {"product": "product" if "product" in nd else None, "best_control": frozen_best or best,
            "random": "random_expected"}
    for rname, ref in refs.items():
        if not ref:
            continue
        for n in names:
            if n != ref and "LEAKY" not in n:
                out["paired"][f"{n} - {ref}"] = bs.paired(nd[n], nd[ref])
    mods = defaultdict(list)
    for i, m in enumerate(runs):
        mods[m].append(i)
    for m, ix in sorted(mods.items()):
        out["by_module"][m] = {"cases": len(ix), **{n: float(np.mean(np.asarray(nd[n])[ix]))
                                                    for n in ["random_expected"] + names}}
    return out


# ---------------------------------------------------------------- tuning

def tune(limit_runs=None, log=print):
    """Stage 1: the pre-declared GRID over all dev. Stage 2 (amendment A2): GRID2,
    selected on 2013 dev runs only, with 2014B dev runs reported as an inner check."""
    from .candidates import peer_next as P
    data = D.load_split("dev")
    feats = []
    for g in D.iter_groups(data, runs=limit_runs):
        for case in g.cases:
            ids, rows = P.features(json.loads(json.dumps(g.catalog)), case.state)
            feats.append((g.run, ids, np.asarray(rows, float), case.targets, case.candidates))
        log(f"  features {g.run} c={g.cutoff}")

    def score(w, keep):
        v = [score_ranking(P.rank(ids, rows, w), tg, cd)["ndcg@3"]
             for run, ids, rows, tg, cd in feats if keep(run)]
        return float(np.mean(v)) if v else float("nan")

    every = lambda run: True  # noqa: E731
    inner_fit = lambda run: run.endswith("2013B") or run.endswith("2013J")  # noqa: E731
    inner_check = lambda run: run.endswith("2014B")  # noqa: E731

    def grid(g):
        keys = list(g)
        return [dict(zip(keys, v)) for v in itertools.product(*(g[k] for k in keys))]

    stage1 = sorted(((score({**P.DEFAULT_WEIGHTS, **c}, every), c) for c in grid(P.GRID)),
                    key=lambda t: (-t[0], json.dumps(t[1], sort_keys=True)))
    default = score(dict(P.DEFAULT_WEIGHTS), every)
    stage2 = sorted(((score({**P.DEFAULT_WEIGHTS, **c}, inner_fit), c) for c in grid(P.GRID2)),
                    key=lambda t: (-t[0], json.dumps(t[1], sort_keys=True)))
    best = {**P.DEFAULT_WEIGHTS, **stage2[0][1]}
    s1w = {**P.DEFAULT_WEIGHTS, **stage1[0][1]}
    report = {
        "cases": len(feats),
        "default_weights": P.DEFAULT_WEIGHTS,
        "default_dev_ndcg@3": default,
        "stage1": {"selected": stage1[0][1], "dev_ndcg@3": stage1[0][0], "grid_size": len(stage1),
                   "inner_check_2014B": score(s1w, inner_check)},
        "stage2": {"selected": stage2[0][1], "fit_2013_ndcg@3": stage2[0][0], "grid_size": len(stage2),
                   "inner_check_2014B": score(best, inner_check), "dev_ndcg@3": score(best, every),
                   "default_inner_check_2014B": score(dict(P.DEFAULT_WEIGHTS), inner_check),
                   "top5_fit_2013": [{"ndcg@3": s, **c} for s, c in stage2[:5]]},
    }
    P.CONFIG.write_text(json.dumps({"weights": best, "selected_on": "dev 2013 runs (A2 stage 2)",
                                    "protocol": D.PROTOCOL_ID, "tuning": report}, indent=2) + "\n")
    log(f"default {default:.5f}; stage1 {stage1[0][0]:.5f}; stage2 fit {stage2[0][0]:.5f} -> {best}")
    return report


# ---------------------------------------------------------------- freeze

def freeze(best_control: str, product_sha: str):
    manifest = {"protocol": D.PROTOCOL_ID, "frozen_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "files": {f: sha(HERE / f) for f in FROZEN_FILES},
                "product_learning_recommend_sha256": product_sha,
                "best_dev_control": best_control,
                "archive_sha256": json.loads((D.CACHE / "source.json").read_text())["archive_sha256"],
                "final_cache_sha256": sha(D.CACHE / "final.npz")}
    FREEZE.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def check_freeze():
    if not FREEZE.exists():
        raise SystemExit("no FREEZE.json; the final split requires a frozen harness")
    m = json.loads(FREEZE.read_text())
    bad = [f for f, h in m["files"].items() if sha(HERE / f) != h]
    if sha(D.CACHE / "final.npz") != m["final_cache_sha256"]:
        bad.append(".local/nextcourse/cache/final.npz")
    if bad:
        raise SystemExit(f"frozen files changed since freeze: {bad}")
    return m


def main(argv=None):
    ap = argparse.ArgumentParser(description="OULAD next-item replay (nextcourse-v1)")
    ap.add_argument("--split", choices=("dev", "final"), default="dev")
    ap.add_argument("--confirm-holdout", action="store_true")
    ap.add_argument("--candidate", action="append", default=[],
                    help="dotted module exposing recommend(catalog, state, k=3); repeatable")
    ap.add_argument("--no-product", action="store_true")
    ap.add_argument("--negative-controls", action="store_true", help="dev only")
    ap.add_argument("--runs", nargs="*", help="dev debugging: limit to runs like BBB-2013B")
    ap.add_argument("--resamples", type=int, default=1000)
    ap.add_argument("--tune", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--label", default=None)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    log = (lambda *_: None) if a.quiet else (lambda *x: print(*x, file=sys.stderr))

    if a.tune:
        if a.split != "dev":
            raise SystemExit("tuning is dev-only")
        print(json.dumps(tune(a.runs, log), indent=2))
        return
    if a.freeze:
        dev = RESULTS / "dev.json"
        if not dev.exists():
            raise SystemExit("run the full dev split first")
        res = json.loads(dev.read_text())
        print(json.dumps(freeze(res["best_control_this_split"], module_sha(PRODUCT)), indent=2))
        return

    rankers = {}
    if not a.no_product:
        rankers["product"] = load_ranker(PRODUCT)
    for name in [CANDIDATE] + a.candidate:
        key = "peer_next" if name == CANDIDATE else name
        rankers[key] = load_ranker(name)
    meta = {"product_sha256": module_sha(PRODUCT),
            "candidates": {n: module_sha(n) for n in [CANDIDATE] + a.candidate},
            "peer_next_config_sha256": sha(HERE / "candidates" / "peer_next.json")}
    if a.split == "final":
        if not a.confirm_holdout:
            raise SystemExit("final split is sealed; pass --confirm-holdout")
        if a.runs or a.negative_controls:
            raise SystemExit("final runs use every 2014J run and no extra controls")
        m = check_freeze()
        meta["freeze"] = m
        if meta["product_sha256"] != m["product_learning_recommend_sha256"]:
            log("note: learning/recommend.py differs from the frozen product hash")
        FINAL_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(FINAL_LOG, "a") as fh:
            fh.write(json.dumps({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                 "argv": sys.argv[1:], **{k: meta[k] for k in ("product_sha256", "candidates")}}) + "\n")
    elif a.confirm_holdout:
        raise SystemExit("--confirm-holdout only applies to --split final")

    out = evaluate(a.split, rankers, confirm=a.confirm_holdout, negative=a.negative_controls,
                   limit_runs=a.runs, resamples=a.resamples, log=log)
    out.update(meta)
    RESULTS.mkdir(exist_ok=True)
    label = a.label or (a.split if not a.runs else f"{a.split}-subset")
    path = RESULTS / f"{label}.json"
    path.write_text(json.dumps(out, indent=2, default=list) + "\n")
    rows = sorted(out["methods"].items(), key=lambda kv: -kv[1]["ndcg@3"]["mean"])
    print(f"{out['split']}: {out['cases']} cases, {out['learners']} learners, "
          f"{out['mean_candidates']:.1f} candidates, {out['mean_targets']:.2f} targets")
    print(f"{'method':34} {'nDCG@3':>8} {'95% CI':>19} {'hit@3':>7} {'cover':>6} {'exc':>4}")
    for n, r in rows:
        nd = r["ndcg@3"]
        print(f"{n:34} {nd['mean']:8.4f} [{nd['lo']:.4f}, {nd['hi']:.4f}] {r['hit@3']['mean']:7.3f} "
              f"{r.get('coverage', float('nan')):6.3f} {r.get('exceptions', 0):4d}")
    print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
