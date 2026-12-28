"""Score the two frozen picks and the width-only ablation (A2) on the reused test period, once.

  PYTHONPATH=lib python3 code/mooc_test.py            # refuses to run twice
  PYTHONPATH=lib python3 code/mooc_test.py --recount  # recompute the summary from saved ranks
"""
import sys as _sys
import time

from common import *  # noqa: F401,F403
from wide import Rows, stream, shipped_rank, rerank

import lightgbm as lgb

RESULT, RANKS, RECEIPT = OUT / "mooc_test.json", OUT / "mooc_test_ranks.npz", OUT / "mooc_test.started"


def report(info, ranks, freeze):
    users, first = info[:, 1], info[:, 3] == 0
    base = ranks["shipped"]
    out = dict(rows=int(len(info)), learners=int(len(set(users))), note="reused test period, third measurement",
               picks=freeze["picks"], methods={}, paired_vs_shipped={}, by_visit={})
    for name, rank in ranks.items():
        ci = learner_bootstrap(users, dict(mrr=1 / rank, recall10=(rank <= 10).astype(float),
                                           top3=(rank <= 3).astype(float)))
        out["methods"][name] = dict(**summary(rank), interval=ci)
        out["by_visit"][name] = dict(first=summary(rank[first]), repeat=summary(rank[~first]))
        if name != "shipped":
            out["paired_vs_shipped"][name] = learner_bootstrap(users, dict(
                mrr=1 / rank - 1 / base, recall10=(rank <= 10).astype(float) - (base <= 10),
                top3=(rank <= 3).astype(float) - (base <= 3)))
            out["paired_vs_shipped"][name]["top3_extra_hits"] = int(np.sum(rank <= 3) - np.sum(base <= 3))
    return out


def main():
    freeze = json.loads((OUT / "mooc_freeze.json").read_text())
    if "--recount" in _sys.argv:
        saved = np.load(RANKS)
        out = report(saved["info"], {k: saved[k] for k in saved.files if k != "info"}, freeze)
        print(json.dumps(out, indent=2))
        return
    here = Path(__file__).resolve().parent
    for name, digest in freeze["files"].items():
        path = next(p for p in (here / name, ROOT / name, REPO / "content" / name, REPO / "learning" / name) if p.exists())
        if sha(path) != digest:
            raise SystemExit(f"{name} changed since the freeze")
    picks = freeze["picks"]
    models = {}
    for arm, pick in picks.items():
        if sha(OUT / pick["model"]) != pick["model_sha256"]:
            raise SystemExit("model file changed since the freeze")
        models[arm] = lgb.Booster(model_file=str(OUT / pick["model"]))
    with RECEIPT.open("x") as fh:  # one run only
        fh.write(sha(OUT / "mooc_freeze.json"))
    width = max(24, *(p["width"] for p in picks.values()))
    trees = json.loads((REPO / "content" / "pace.json").read_bytes())["trees"]
    infos, ranks = [], {name: [] for name in ("shipped", "shipped_first_24", *picks)}
    start = time.time()

    def sink(info, x, raw):
        truth = info[:, 5]
        infos.append(info)
        ranks["shipped"].append(shipped_rank(raw, truth))
        ranks["shipped_first_24"].append(rerank(raw, truth, 24))  # amendment A2: same trees, wider shortlist
        for arm, pick in picks.items():
            w, c = pick["width"], pick["columns"]
            score = models[arm].predict(np.ascontiguousarray(x[:, :w, :c]).reshape(-1, c)).reshape(-1, w)
            ranks[arm].append(rerank(score, truth, w))
        print(sum(map(len, infos)), round(time.time() - start), "s", flush=True)

    rows = Rows(trees, width, sink)
    for event in stream(S.read(END), lambda n: n >= TEST):
        rows.add(*event)
    rows.flush()
    info = np.concatenate(infos)
    ranks = {k: np.concatenate(v) for k, v in ranks.items()}
    assert len(info) == END - TEST
    saved = np.load(OUT / "mooc_baseline.npz")
    assert np.array_equal(ranks["shipped"], saved["rank"][saved["meta"][:, 0] >= TEST]), "shipped ranks differ"
    np.savez_compressed(RANKS, info=info, **ranks)
    out = report(info, ranks, freeze)
    dump(RESULT, out)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
