"""CLI: the LightFM hybrid challenger on the frozen Canvas replay queries (internal only).

  python3 evals/challenger/setup_lightfm.py                       # once: local pinned build
  python3 -m evals.challenger.run --split dev                     # iterate here
  python3 -m evals.challenger.run --split holdout --confirm-holdout   # parent only, after a dev run of the same frozen code

Queries, candidates, baselines, metrics and bootstrap come from evals/replay unchanged, so every
method is scored on identical queries. Prints and writes aggregates only: no learner IDs, no rows.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import resource
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from evals.replay import metrics
from evals.replay.data import Dataset, load, quarter_index, tie_key
from evals.replay.methods import BASELINES, build_catalog, build_state, load_product, make_oracle
from evals.replay.protocol import (BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED, K, PROTOCOL_VERSION, SPLITS,
                                   protocol_sha256)
from evals.replay.run import METRIC_NAMES, _subsample, _verify_default_data
from evals.replay.split import build_queries, fit, future_counts

from .model import CONFIG_PATH, SITE, Challenger, lightfm_available, load_config, strip, tie_expected

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / ".local" / "challenger" / "results"
HOLDOUT_LOG = ROOT / ".local" / "challenger" / "holdout_runs.log"
LEAKY = "oracle_quarter_popularity"


def _sha_files(paths) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def fingerprints() -> dict:
    here = Path(__file__).resolve().parent
    build = SITE / "BUILD.json"
    return {
        "challenger_code_sha256": _sha_files(list(here.glob("*.py")) + [CONFIG_PATH]),
        "config_sha256": hashlib.sha256(CONFIG_PATH.read_bytes()).hexdigest(),
        "replay_code_sha256": _sha_files((ROOT / "evals" / "replay").glob("*.py")),
        "protocol": PROTOCOL_VERSION, "protocol_sha256": protocol_sha256(),
        "lightfm_build": json.loads(build.read_text()) if build.exists() else None,
    }


def launch_discipline_counts(ds: Dataset, q: int) -> Counter:
    """Registrations before q on runs in their launch quarter, by discipline. Prior-only."""
    out = Counter()
    for evs in ds.events.values():
        for cid, eq in evs.items():
            c = ds.courses[cid]
            if eq < q and eq == c.start_q:
                out[c.discipline] += 1
    return out


def rule_soft_history_discpop(qq, ds: Dataset, launch_counts: Counter, k: int) -> list[str]:
    """Bar-raiser added with the challenger after the v2 dev runs (not in the frozen replay protocol).
    The same soft form as hybrid_beta1 with LightFM replaced by pooled subject popularity: launches at q
    first, then z(log(1 + registrations on that discipline's launches before q)) + 1.0 * the learner's
    share of earlier courses in that discipline, then the replay's hash tie key."""
    hist = Counter(ds.courses[c].discipline for c in qq.prefix)
    n = len(qq.prefix)
    pop = {c: math.log1p(launch_counts[ds.courses[c].discipline]) for c in qq.candidates}
    v = np.fromiter(pop.values(), dtype=np.float64)
    mu, sd = v.mean(), v.std() or 1.0
    def key(c):
        co = ds.courses[c]
        return (-int(co.start_q == qq.quarter), -((pop[c] - mu) / sd + hist[co.discipline] / n), tie_key(c))
    return sorted(qq.candidates, key=key)[:k]


EXTRA_BASELINES = ("rule_soft_history_discpop",)


def _segments(qq, ds: Dataset) -> dict:
    hist = {ds.courses[c].discipline for c in qq.prefix}
    return {
        "target_discipline_in_history": "yes" if any(ds.courses[t].discipline in hist for t in qq.targets) else "no",
        "prefix_size": "1" if len(qq.prefix) == 1 else "2+",
        "any_target_launched_before_q": "yes" if any(ds.courses[t].start_q < qq.quarter for t in qq.targets) else "no",
    }


def evaluate(ds: Dataset, quarters, cfg: dict, variants=None, max_queries=None, with_product=False) -> dict:
    variants = list(variants or cfg["variants"])
    for v in variants:
        if v not in cfg["variants"]:
            raise SystemExit(f"unknown variant {v!r}; known: {sorted(cfg['variants'])}")
    primary_v = cfg["primary_variant"] if cfg["primary_variant"] in variants else variants[0]
    primary = f"lightfm[{primary_v}]"
    per: dict = defaultdict(lambda: {m: [] for m in METRIC_NAMES.values()})
    users: list[str] = []
    seg_labels: list[dict] = []
    comp: dict = defaultdict(lambda: {"slots": 0, "launch_at_q": 0, "history_discipline": 0})
    ties = Counter()
    info: dict = {"quarters": {}, "challenger": {}, "product": {}}
    product_fn = None
    if with_product:
        product_fn, why = load_product()
        if product_fn is None:
            info["product"]["unavailable"] = why
    catalog_cache: dict = {}

    for ql in quarters:
        q = quarter_index(ql)
        queries, st = build_queries(ds, q)
        queries = _subsample(queries, max_queries)
        f = fit(ds, q)
        oracle = make_oracle(future_counts(ds, q))
        launch_counts = launch_discipline_counts(ds, q)
        tops: dict[str, list] = {}
        tie_groups: dict[str, list] = {}
        for v in variants:
            ch = Challenger(v, cfg)
            fit_info = ch.fit(ds, q)
            pqs = [strip(qq, ch.view) for qq in queries]  # targets never reach the challenger
            t1 = time.time()
            tops[v], tie_groups[v] = ch.rank(pqs)
            secs = time.time() - t1
            fit_info.update({"rank_seconds": round(secs, 2),
                             "queries_per_second": round(len(pqs) / secs, 1) if secs else None,
                             "unseen_tokens_dropped_at_q": ch.dropped_at_test()})
            info["challenger"].setdefault(ql, {})[v] = fit_info
            del ch
        info["quarters"][ql] = {"eligible": st.eligible, "evaluated": len(queries),
                                "open_courses": sum(1 for c in ds.courses.values() if c.is_open(q))}

        for i, qq in enumerate(queries):
            users.append(qq.user)
            seg_labels.append(_segments(qq, ds))
            cset = set(qq.candidates)
            hist = {ds.courses[c].discipline for c in qq.prefix}

            def record(name, ranked=None, scores=None):
                s = scores if scores is not None else metrics.score_ranking(ranked, qq.targets, cset, K)
                for kname, mname in METRIC_NAMES.items():
                    per[name][mname].append(s[kname])
                if ranked is not None:
                    c = comp[name]
                    for cid in ranked[:K]:
                        c["slots"] += 1
                        c["launch_at_q"] += ds.courses[cid].start_q == q
                        c["history_discipline"] += ds.courses[cid].discipline in hist

            for name, fn in BASELINES.items():
                record(name, fn(qq, ds, f, K))
            record("rule_soft_history_discpop", rule_soft_history_discpop(qq, ds, launch_counts, K))
            record("random", scores=metrics.random_expectation(len(cset), len(qq.targets), K))
            record(LEAKY, oracle(qq, ds, f, K))
            for v in variants:
                record(f"lightfm[{v}]", tops[v][i])
                gs = tie_groups[v][i]
                record(f"lightfm[{v}] tie-expected", scores=tie_expected(gs, qq.targets, K))
                pos = 0
                for g in gs:
                    if pos < K < pos + len(g):
                        ties[f"{v}:queries_with_tie_across_top{K}_boundary"] += 1
                        ties[f"{v}:boundary_group_size_sum"] += len(g)
                    pos += len(g)
            if product_fn:
                try:
                    out = list(product_fn(build_catalog(qq, ds, catalog_cache), build_state(qq, ds, "history_only"), k=K))
                except Exception:  # noqa: BLE001
                    info["product"]["exceptions"] = info["product"].get("exceptions", 0) + 1
                    out = []
                record("product[history_only]", out)

    n = len(users)
    summary = {m: metrics.bootstrap(v, users, BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED) for m, v in per.items()}
    nonleaky = list(BASELINES) + list(EXTRA_BASELINES) + ["random"]
    best = max(nonleaky, key=lambda b: summary[b]["ndcg@3"]["mean"]) if n else None
    paired = {}
    for other in [m for m in per if m not in (primary, LEAKY)]:
        diffs = {mn: [a - b for a, b in zip(per[primary][mn], per[other][mn])] for mn in ("hit@3", "ndcg@3")}
        paired[f"{primary} - {other}"] = metrics.bootstrap(diffs, users, BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED)
    segments = {}
    for key in (seg_labels[0] if seg_labels else {}):
        for val in sorted({s[key] for s in seg_labels}):
            idx = [i for i, s in enumerate(seg_labels) if s[key] == val]
            segments[f"{key}={val}"] = {"queries": len(idx), **{
                m: {mn: float(np.mean([per[m][mn][i] for i in idx])) for mn in ("hit@3", "ndcg@3")} for m in per}}
    for v in variants:
        hits = ties.get(f"{v}:queries_with_tie_across_top{K}_boundary", 0)
        info["challenger"][f"ties_{v}"] = {
            "share_queries_tie_across_top3_boundary": hits / n if n else 0.0,
            "mean_boundary_group_size": ties.get(f"{v}:boundary_group_size_sum", 0) / hits if hits else 0.0}
    decision = None
    if best:
        d = paired[f"{primary} - {best}"]["ndcg@3"]
        decision = {"best_nonleaky_baseline": best, "paired_ndcg@3": d,
                    "challenger_better": bool(d["lo"] > 0), "challenger_worse": bool(d["hi"] < 0)}
    info.update({"queries": n, "distinct_users": len(set(users)), "k": K, "primary": primary})
    return {"info": info, "metrics": summary, "paired_vs_primary": paired, "decision": decision,
            "segments": segments,
            "top3_composition": {m: {"share_launch_at_q": c["launch_at_q"] / c["slots"],
                                     "share_history_discipline": c["history_discipline"] / c["slots"]}
                                 for m, c in comp.items() if c["slots"]}}


def _print(result: dict) -> None:
    info = result["info"]
    print(f"queries={info['queries']} users={info['distinct_users']} quarters={info['quarters']}")
    for ql, d in info["challenger"].items():
        if not ql.startswith("ties_"):
            for v, s in d.items():
                print(f"  {ql} {v}: epochs={s['epochs']} curve={s['inner_curve_ndcg@3']} rows={s['train_rows']} "
                      f"fit={s['fit_seconds']}s rank={s['queries_per_second']} q/s dropped={s['unseen_tokens_dropped_at_q']}")
        else:
            print(f"  {ql}: {d}")
    print(f"\n{'method':34s} {'hit@3':>20s} {'ndcg@3':>20s}")
    for m, s in sorted(result["metrics"].items(), key=lambda kv: -kv[1]["ndcg@3"]["mean"]):
        tag = "  (LEAKY reference)" if m == LEAKY else ""
        cells = " ".join(f"{s[x]['mean']:.4f} [{s[x]['lo']:.3f},{s[x]['hi']:.3f}]" for x in ("hit@3", "ndcg@3"))
        print(f"{m:34s} {cells}{tag}")
    print("\npaired difference (primary - other), mean [95% CI]")
    for m, s in result["paired_vs_primary"].items():
        print(f"  {m:58s} " + " ".join(f"{x} {s[x]['mean']:+.4f} [{s[x]['lo']:+.4f},{s[x]['hi']:+.4f}]"
                                         for x in ("hit@3", "ndcg@3")))
    print(f"\ndecision: {json.dumps(result['decision'])}")


def _dev_run_exists(fp: dict) -> bool:
    for p in OUT_DIR.glob("dev-*.json"):
        try:
            r = json.loads(p.read_text())["run"]
        except Exception:  # noqa: BLE001
            continue
        if r.get("official") and all(r.get(k) == fp[k] for k in ("challenger_code_sha256", "config_sha256",
                                                                  "replay_code_sha256", "lightfm_build")):
            return True
    return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=sorted(SPLITS), required=True)
    ap.add_argument("--confirm-holdout", action="store_true", help="required for --split holdout")
    ap.add_argument("--variants", nargs="+", default=None, help="default: all variants in config.json")
    ap.add_argument("--with-product", action="store_true", help="also score learning.recommend (history only)")
    ap.add_argument("--seeds", type=int, nargs="+", default=None,
                    help="dev stability check only: replace config seeds; the run is marked non-official")
    ap.add_argument("--max-queries", type=int, default=None, help="dev smoke only; not an official number")
    ap.add_argument("--data", type=Path, default=None, help="alternate CSV (tests); skips checksum, not official")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.split == "holdout":
        if not a.confirm_holdout:
            print("refusing holdout without --confirm-holdout (parent runs it once per frozen config)", file=sys.stderr)
            return 2
        if a.max_queries or a.seeds:
            print("refusing a holdout smoke or seed-override run: any holdout look counts as the run", file=sys.stderr)
            return 2
    ok, why = lightfm_available()
    if not ok:
        print(f"lightfm unavailable: {why}", file=sys.stderr)
        return 3
    cfg = load_config()
    if a.seeds:
        cfg["seeds"] = a.seeds
    fp = fingerprints()
    official = a.data is None and not a.max_queries and not a.seeds
    if a.split == "holdout" and official and not _dev_run_exists(fp):
        print("refusing holdout: no official dev run with this exact challenger code, config, replay code and build",
              file=sys.stderr)
        return 2
    path = a.data or _verify_default_data()
    t0 = time.time()
    ds = load(path)
    result = evaluate(ds, SPLITS[a.split], cfg, variants=a.variants, max_queries=a.max_queries,
                      with_product=a.with_product)
    result["run"] = {
        "split": a.split, **fp, "data_sha256": None if a.data else hashlib.sha256(path.read_bytes()).hexdigest(),
        "official": official, "variants": a.variants or list(cfg["variants"]), "seeds": cfg["seeds"], "with_product": a.with_product,
        "product_sha256": (_sha_files([ROOT / "learning" / "recommend.py"])
                           if a.with_product and (ROOT / "learning" / "recommend.py").exists() else None),
        "seconds": round(time.time() - t0, 1),
        "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 1),  # macOS: bytes
        "utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    _print(result)
    print(f"\nseconds={result['run']['seconds']} peak_rss_mb={result['run']['peak_rss_mb']}")
    out = a.out or OUT_DIR / f"{a.split}-{result['run']['utc'].replace(':', '')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    print(f"wrote {out}")
    if a.split == "holdout" and official:
        with open(HOLDOUT_LOG, "a") as fh:
            fh.write(json.dumps({k: result["run"][k] for k in ("utc", "challenger_code_sha256", "config_sha256",
                                                               "replay_code_sha256", "protocol_sha256")}) + "\n")
        print(f"holdout run logged in {HOLDOUT_LOG}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
