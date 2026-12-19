"""Recount prior results offline. No new model calls, training or generation of test cohorts."""
from __future__ import annotations
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

from evals.recs.metrics import Bootstrap
from evals.teachers.corpus import cases as teacher_cases
from evals.tutor.cases import cases
from evals.tutor.checks import check, is_eligible
from evals.tutor.run import evaluate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FILES = HERE / "results"
V1 = "evals.baselines.initial+catalog"
APP = "learning.recommend+catalog"


def read(path):
    return json.loads((FILES / path).read_bytes())


def rows(path):
    p = FILES / path
    with (gzip.open(p, "rt") if p.suffix == ".gz" else p.open()) as f:
        yield from map(json.loads, f)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freezes():
    inventory = read("sha256.json")
    for name, sha in inventory.items():
        assert digest(FILES / name) == sha, name
    for stage in ("tutor","ranking","correction"):
        for name, sha in read(HERE / f"freeze-{stage}.json")["sha256"].items():
            path = ROOT / name
            if stage == "ranking" and name == "evals/challenger/features.py":
                path = HERE / "features-before-prebooking.py.txt"
            assert digest(path) == sha, name
    assert read("challenger-dev.json")["metrics"] == read("challenger-dev-before-fix.json")["metrics"]
    print(f"Matched three source manifests, both challenger development results and {len(inventory)} result files.")


def synthetic(part, n, contexts):
    directory = "synthetic-" + part + "/"
    summary = read(directory+"summary.json")
    manifest = read(directory+"manifest.json")
    assert manifest["bootstrap_seed"] == 99 and manifest["bootstrap_resamples"] == 2000
    assert not list(rows(directory+"failures.jsonl.gz")) and not summary["hard_failures"]
    scores = defaultdict(dict)
    future = {}
    for row in rows(directory+"rec_rows.jsonl.gz"):
        key, system = row["learner"], row["system"]
        assert not row["failures"] and not row["error"] and key not in scores[system]
        assert future.setdefault(key, row["future"]) == row["future"]
        gains = dict(zip(row["future"], [3,2,1]))
        dcg = sum(gains.get(course,0) / math.log2(rank+2) for rank,course in enumerate(row["ranked"][:3]))
        score = dcg / (3 + 2/math.log2(3) + .5)
        assert math.isclose(score, row["ndcg"], abs_tol=1e-12)
        scores[system][key] = score
    assert len(future) == summary["n_learners"] == n
    for system, scores_by_id in scores.items():
        assert set(scores_by_id) == set(future)
        assert math.isclose(mean(scores_by_id.values()), summary["systems"][system]["ndcg"]["mean"])
    plans = [r for r in rows(directory+"plan_rows.jsonl.gz") if r["system"] == APP]
    assert len(plans) == contexts and all(not r["failures"] for r in plans)
    assert all(r["budget"] is None or r["plan_seconds"] <= r["budget"] for r in plans)
    observed = [r["needed_coverage"] for r in plans if r["needed_coverage"] is not None]
    assert math.isclose(mean(observed),summary["plan"][APP]["needed_coverage"]["mean"])
    print(f"{part}: {n} simulated learners, {contexts} plans. Coverage {mean(observed):.5f} on {len(observed)} defined cases.")
    bs = Bootstrap(n, B=2000, seed=99)
    for name in (V1,"hybrid"):
        diff = [v - scores[name][k] for k,v in scores[APP].items()]
        estimate, lo, hi = bs.ci(diff)
        print(f"  nDCG@3 change vs {name}: {estimate:+.5f} [{lo:+.5f}, {hi:+.5f}]")
        if name == "hybrid":
            for k,x in zip(("mean","lo","hi"), (estimate,lo,hi)):
                assert math.isclose(summary["paired"][APP][name][k], x,abs_tol=1e-12)


def replay():
    # Only publisher-safe aggregates are saved. There are no person rows to rescore here.
    for part,n,people in (("dev",6207,6207), ("final",11866,10712), ("observed",4569,4127)):
        data = read(f"replay-{part}.json")
        assert data["info"]["queries"] == n and data["info"]["distinct_users"] == people
        for method, hits in data["info"]["hits"].items():
            assert math.isclose(data["metrics"][method]["hit@3"]["mean"]*n,hits)
        history = data["paired_vs_product"]["product[history_only] - initial[history_only]"]["ndcg@3"]
        assert history["lo"] > 0
        print(f"{part}: {n} choices. Paired history-only nDCG@3 change {history['mean']:+.5f} [{history['lo']:+.5f}, {history['hi']:+.5f}]")
        if part=="observed":
            continue
        challenger = read(f"challenger-{part}.json")
        for k in ("data_sha256","protocol_sha256","split"):
            assert data["run"][k] == challenger["run"][k]
        assert data["run"]["official"] and challenger["run"]["official"]
        # The replay's digest includes each basename before its bytes.
        engine = ROOT / "learning/recommend.py"
        assert data["run"]["product_sha256"] == hashlib.sha256(engine.name.encode()+engine.read_bytes()).hexdigest()
        assert challenger["info"]["queries"] == n
        for name in ("random","history_discipline","history_discipline_new_runs"):
            assert math.isclose(data["metrics"][name]["ndcg@3"]["mean"],challenger["metrics"][name]["ndcg@3"]["mean"])
        for name in ("initial[history_only]","product[history_only]","product[schedule]",
                     "history_discipline_new_runs","lightfm[content_beta1]","lightfm[hybrid_beta1]"):
            m = (challenger if name.startswith("lightfm") else data)["metrics"][name]
            hits = m["hit@3"]["mean"]*n
            assert math.isclose(hits,round(hits))
            print(f"  {name}: {round(hits)}/{n}, nDCG@3 {m['ndcg@3']['mean']:.5f}")


def tutor():
    primary = read(HERE/"primary-review.json")
    other = read(HERE/"second-review.json")
    expected = set()
    blind = read(ROOT/"evals/teachers/blind-review.json")
    key = read("teacher-blind-key.json")
    assert len(blind) == 36 and set(blind) == set(key)
    for trial in (1,2):
        grades = Counter()
        for row in rows(f"tutor/teachers-dev{trial}/rows.jsonl"):
            k = row["id"]
            if k.endswith(".early"):
                continue
            side = key[k] if trial==1 else ("B" if key[k]=="A" else "A")
            grade = blind[k][side]["grade"]
            assert (grade=="missing") == (row["output"] is None)
            grades[grade] += 1
        print(f"Blind pilot {trial}: {dict(grades)}")
    dev = ("dev1","dev2","dev3","dev4","dev5","targeted")
    assert [sum(bool(r["input"]) for r in rows(f"tutor/{p}/rows.jsonl")) for p in dev] == [25]*4+[16,4]
    for tag,case_list in (("final",cases("holdout")), ("teachers-final",list(teacher_cases("final")))):
        result = {r["id"]:r for r in rows(f"tutor/{tag}/rows.jsonl")}
        assert len(result)==len(case_list)
        outputs = {}
        for case in case_list:
            k = case["id"]
            row = result[k]
            assert row["at"]==case["at"]
            assert bool(row["input"]) == is_eligible(case)
            if row["input"]:
                chapter = case["lesson"]["chapters"][case["topic"]]
                assert row["input"]["chapter"] == {s:(chapter.get(s) or "").strip() for s in ("text","title","visual")}
                assert row["receipt"]["model"]=="gpt-6-luna"
            else:
                assert row["output"] is None and row["receipt"]["status"]=="ineligible"
            if tag=="teachers-final":
                assert check(case,row["output"]) == row["codes"]
            if not k.endswith(".early"):
                outputs[k] = row["output"]
        expected.update(outputs)
        if tag=="final":
            stats = evaluate("holdout",outputs)
            summary = read("tutor/final/summary.json")
            for k in ("n","passed","answered","answered_clean","warnings","failures"):
                assert stats[k]==summary[k], k
        else:
            assert sum(k.endswith(".early") for k in result)==36
            for group,summary in read("tutor/teachers-final/summary.json").items():
                selection = [result[k] for k in outputs if k.startswith(group+".")]
                assert len(selection)==summary["requests"]==12
                assert sum(bool(r["output"]) for r in selection)==summary["answered"]
                assert sum(not any(c.startswith("fail.") for c in r["codes"]) for r in selection)==summary["structural_pass"]
                assert sum(bool(r["output"]) and not r["codes"] for r in selection)==summary["clean_answer"]
        passes = [sum(grades[k]["grade"]=="pass" for k in outputs) for grades in (primary,other)]
        both = sum(primary[k]["grade"]==other[k]["grade"]=="pass" for k in outputs)
        print(f"{tag}: {sum(bool(x) for x in outputs.values())}/{len(outputs)} answers. Reviewer passes {passes}, overlap {both}.")
    assert set(primary)==set(other)==expected


def teachers():
    routes = read("teacher-routes.json")
    for arm,misses in (("initial",22),("product",0)):
        c = Counter()
        for group in routes[arm].values():
            c.update(group["counts"])
            if arm=="product":
                assert not group["issues"]
        assert (c["scenarios"],c["interests"],c["possible_reviews"],c["missed_review"]) == (810,36,108,misses)
    files=read("teacher-sources.json")
    assert sum(group["lectures"] for group in files.values()) == 12
    assert sum(group["seconds_selected"] for group in files.values()) == 5404
    assert sum(group["samples"] for group in files.values()) == 123
    assert len(read("teacher-clips.json")) == 18
    for d in (read("teacher-index-dev.json"), read("teacher-index-final.json"), read("teacher-raw.json")["final"]):
        assert len(d["rows"])==18
        for weight, m in d["metrics"]["all"].items():
            for k in (1,3):
                assert sum(r["ranks"][weight]["rank"]<=k for r in d["rows"]) == m[f"top{k}"]
    print("Teacher records: 12 lectures, 41 windows, 123 sampled images. Recounted all three retrieval tables.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    freezes()
    synthetic("dev",540,1218)
    synthetic("final",720,1663)
    replay()
    tutor()
    teachers()
