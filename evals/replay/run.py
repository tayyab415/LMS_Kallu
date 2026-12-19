"""CLI: replay real Canvas Network course choices against the recommender and baselines.

  python3 evals/replay/fetch.py                      # once; data stays in .local/replay/
  python3 -m evals.replay.run --split dev            # iterate here
  python3 -m evals.replay.run --split holdout --confirm-holdout   # parent only, once per frozen engine

Prints aggregate metrics only and writes them to .local/replay/results/. No per-user output.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

from . import fetch, metrics
from .data import Dataset, load, quarter_index, quarter_label
from .methods import BASELINES, build_catalog, build_state, load_product, make_oracle
from .protocol import (BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, CONDITIONS, K, LEAKY_METHODS,
                       PRIMARY_CONDITION, PRIMARY_METRIC, PROTOCOL_VERSION, SPLITS, protocol_sha256)
from .split import build_queries, fit, future_counts

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / ".local" / "replay" / "results"
HOLDOUT_LOG = ROOT / ".local" / "replay" / "holdout_runs.log"
METRIC_NAMES = {"hit@k": "hit@3", "recall@k": "recall@3", "ndcg@k": "ndcg@3"}


def _sha_files(paths) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def _verify_default_data() -> Path:
    path = fetch.RAW_DIR / fetch.CSV_NAME
    if not path.exists():
        raise SystemExit("data missing: run `python3 evals/replay/fetch.py` first")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if sha != fetch.PINNED_SHA256[fetch.CSV_NAME]:
        raise SystemExit(f"data checksum mismatch: {sha}")
    return path


def _subsample(queries, max_queries):
    if not max_queries or len(queries) <= max_queries:
        return queries
    key = lambda qq: hashlib.sha256(f"sub|{qq.user}|{qq.quarter}".encode()).hexdigest()
    return sorted(sorted(queries, key=key)[:max_queries], key=lambda qq: (qq.quarter, qq.user))


def evaluate(ds: Dataset, quarters, use_product=True, max_queries=None, product_fn=None, compare=False) -> dict:
    per = {}          # method -> metric -> list
    users: list[str] = []
    info = {"quarters": {}, "product": {}}
    if use_product and product_fn is None:
        product_fn, why = load_product()
        if product_fn is None:
            info["product"]["unavailable"] = why
    methods = list(BASELINES) + ["random"] + list(LEAKY_METHODS)
    arms = {f"product[{c}]": (product_fn,c,False) for c in CONDITIONS} if product_fn else {}
    if compare and product_fn:
        from evals.baselines.initial import recommend as original
        arms["initial[history_only]"] = (original,"history_only",False)
        arms["product[schedule]"] = (product_fn,"history_only",True)
    methods += list(arms)
    ranking_cache = {}
    for m in methods:
        per[m] = {name: [] for name in METRIC_NAMES.values()}
    errors = dict.fromkeys(arms,0)
    invalid = dict.fromkeys(arms,0)
    calls = dict.fromkeys(arms,0)
    catalog_cache: dict = {}
    n_cands, n_targets, disc_overlap = [], [], 0
    for ql in quarters:
        q = quarter_index(ql)
        queries, st = build_queries(ds, q)
        queries = _subsample(queries, max_queries)
        f = fit(ds, q)
        oracle = make_oracle(future_counts(ds, q))
        info["quarters"][ql] = {"users_with_event_at_q": st.users_with_event_at_q,
                                "with_prefix": st.with_prefix, "eligible": st.eligible,
                                "evaluated": len(queries),
                                "dropped_targets_not_open": st.dropped_targets_not_open,
                                "open_courses": sum(1 for c in ds.courses.values() if c.is_open(q)),
                                "fit_events": sum(f.course_count.values())}
        for qq in queries:
            users.append(qq.user)
            cset = set(qq.candidates)
            n_cands.append(len(cset))
            n_targets.append(len(qq.targets))
            hist_d = {ds.courses[c].discipline for c in qq.prefix}
            disc_overlap += any(ds.courses[t].discipline in hist_d for t in qq.targets)

            def record(name, s):
                for kname, mname in METRIC_NAMES.items():
                    per[name][mname].append(s[kname])
            for name, fn in BASELINES.items():
                record(name, metrics.score_ranking(fn(qq, ds, f, K), qq.targets, cset, K))
            record("random", metrics.random_expectation(len(cset), len(qq.targets), K))
            record("oracle_quarter_popularity",
                   metrics.score_ranking(oracle(qq, ds, f, K), qq.targets, cset, K))
            for name,(fn,cond,schedule) in arms.items():
                calls[name] += 1
                cache_key = (name,q,qq.prefix,qq.candidates)
                try:
                    if compare and cache_key in ranking_cache:
                        out=ranking_cache[cache_key]
                    else:
                        catalog=build_catalog(qq, ds, catalog_cache)
                        if schedule:
                            for c in catalog:
                                c["newly_available"] = ds.courses[c["id"]].start_q == q
                        out=list(fn(catalog, build_state(qq, ds, cond), k=K))
                        if compare:
                            ranking_cache[cache_key]=out
                except Exception:
                    errors[name] += 1
                    out = []
                if (len(out) > K or len(set(out)) != len(out) or any(c not in cset for c in out)):
                    invalid[name] += 1
                record(name, metrics.score_ranking(out, qq.targets, cset, K))
    if product_fn:
        info["product"] = {name.removeprefix("product[").removesuffix("]") if name.startswith("product[") else name:
                           {"calls": calls[name], "exceptions": errors[name],
                            "invalid_outputs": invalid[name]} for name in arms}
    info["hits"]={k: int(sum(v["hit@3"])) for k,v in per.items() if k!="random"}
    n = len(users)
    summary = {m: metrics.bootstrap(v, users, BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED) for m, v in per.items()}
    paired = {}
    for pm in arms:
        if not pm.startswith("product["):
            continue
        refs=list(BASELINES)+["random"]
        if compare:
            refs.append("initial[history_only]")
            if pm=="product[schedule]":
                refs.append("product[history_only]")
        for b in refs:
            diffs = {mn: [a - c for a, c in zip(per[pm][mn], per[b][mn])] for mn in METRIC_NAMES.values()}
            paired[f"{pm} - {b}"] = metrics.bootstrap(diffs, users, BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED)
    info.update({
        "queries": n, "distinct_users": len(set(users)),
        "mean_candidates": sum(n_cands) / n if n else 0, "min_candidates": min(n_cands, default=0),
        "mean_targets": sum(n_targets) / n if n else 0,
        "share_queries_target_discipline_in_history": disc_overlap / n if n else 0,
    })
    return {"info": info, "metrics": summary, "paired_vs_product": paired}


def _print(result: dict) -> None:
    info = result["info"]
    print(f"queries={info['queries']} users={info['distinct_users']} "
          f"mean_candidates={info['mean_candidates']:.1f} mean_targets={info['mean_targets']:.2f} "
          f"target_discipline_in_history={info['share_queries_target_discipline_in_history']:.1%}")
    for ql, s in info["quarters"].items():
        print(f"  {ql}: {s}")
    print(f"  product: {info['product']}")
    print(f"\n{'method':34s} {'hit@3':>20s} {'recall@3':>20s} {'ndcg@3':>20s}")
    for m, s in result["metrics"].items():
        tag = "  (LEAKY reference)" if m in LEAKY_METHODS else ""
        cells = " ".join(f"{s[x]['mean']:.3f} [{s[x]['lo']:.3f},{s[x]['hi']:.3f}]" for x in ("hit@3", "recall@3", "ndcg@3"))
        print(f"{m:34s} {cells}{tag}")
    if result["paired_vs_product"]:
        print(f"\npaired difference (product - baseline), mean [95% CI]")
        for m, s in result["paired_vs_product"].items():
            cells = " ".join(f"{x} {s[x]['mean']:+.3f} [{s[x]['lo']:+.3f},{s[x]['hi']:+.3f}]" for x in ("hit@3", "ndcg@3"))
            print(f"  {m:48s} {cells}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=sorted(SPLITS), default="dev")
    ap.add_argument("--confirm-holdout", action="store_true", help="required for --split holdout")
    ap.add_argument("--compare", action="store_true", help="Pair the original ranker and a schedule-aware secondary arm")
    ap.add_argument("--no-product", action="store_true", help="baselines only")
    ap.add_argument("--max-queries", type=int, default=None, help="smoke runs only; not an official number")
    ap.add_argument("--data", type=Path, default=None, help="alternate CSV (tests); skips checksum")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.split == "holdout" and not a.confirm_holdout:
        print("refusing holdout without --confirm-holdout (parent runs it once per frozen engine)", file=sys.stderr)
        return 2
    if a.split=="holdout" and (a.max_queries or a.data or a.no_product):
        ap.error("Holdout requires the complete verified dataset and product")
    if a.out and a.out.exists():
        ap.error("Choose a new report filename")
    path = a.data or _verify_default_data()
    t0 = time.time()
    ds = load(path)
    result = evaluate(ds, SPLITS[a.split], use_product=not a.no_product, max_queries=a.max_queries, compare=a.compare)
    here = Path(__file__).resolve().parent
    product_file = ROOT / "learning" / "recommend.py"
    result["run"] = {
        "split": a.split, "protocol": PROTOCOL_VERSION, "protocol_sha256": protocol_sha256(),
        "compare": a.compare,
        "original_sha256": _sha_files([ROOT / "evals/baselines/initial.py"]) if a.compare else None,
        "eval_code_sha256": _sha_files(here.glob("*.py")),
        "product_sha256": _sha_files([product_file]) if product_file.exists() else None,
        "data_sha256": None if a.data else fetch.PINNED_SHA256[fetch.CSV_NAME],
        "official": a.data is None and not a.max_queries,
        "primary": f"{PRIMARY_METRIC} under {PRIMARY_CONDITION}",
        "seconds": round(time.time() - t0, 1),
        "utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    _print(result)
    out = a.out or OUT_DIR / f"{a.split}-{result['run']['utc'].replace(':', '')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    print(f"\nwrote {out}")
    if a.split == "holdout" and result["run"]["official"]:
        HOLDOUT_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(HOLDOUT_LOG, "a") as fh:
            fh.write(json.dumps({k: result["run"][k] for k in ("utc", "protocol_sha256", "eval_code_sha256", "product_sha256")}) + "\n")
        print(f"holdout run logged ({len(HOLDOUT_LOG.read_text().splitlines())} total) in {HOLDOUT_LOG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
