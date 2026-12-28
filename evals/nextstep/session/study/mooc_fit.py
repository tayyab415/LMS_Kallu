"""Fit the grid in PROTOCOL-mooc.md, score it on the second half of validation, pick and freeze.

  PYTHONPATH=lib python3 code/mooc_fit.py
"""
import gc
import time

from common import *  # noqa: F401,F403
from wide import STRICT_COLUMNS, ALL_COLUMNS, shipped_rank, rerank

import lightgbm as lgb

HALF = TRAIN + (TEST - TRAIN) // 2  # 349,987: first row of the selection half
ROUNDS = (300, 600, 900)
PARAMS = dict(objective="lambdarank", num_leaves=63, learning_rate=.05, min_data_in_leaf=100,
              feature_fraction=.7, seed=17, num_threads=3, verbose=-1)


def main():
    if (OUT / "mooc_freeze.json").exists():
        raise SystemExit("already frozen")
    data = np.load(OUT / "mooc_fit_rows.npz")
    x, info, raw = data["x"], data["info"], data["raw"]
    n, truth = info[:, 0], info[:, 5]
    fit_a = n < TRAIN
    fit_b = n < HALF
    select = n >= HALF
    users = info[select, 1]
    base_rank = shipped_rank(raw[select].astype("f8"), truth[select])
    base = summary(base_rank)
    print("shipped on selection half", base, flush=True)
    results, models = {}, {}
    for arm, columns in (("strict", STRICT_COLUMNS), ("session", ALL_COLUMNS)):
        for width in (16, 24):
            for name, rows in (("train", fit_a), ("train+early-validation", fit_b)):
                start = time.time()
                keep = rows & (truth < width)
                a = np.ascontiguousarray(x[keep][:, :width, :columns]).reshape(-1, columns)
                label = (truth[keep][:, None] == np.arange(width)).ravel().astype("i1")
                booster = lgb.train(PARAMS, lgb.Dataset(a, label, group=np.full(int(keep.sum()), width)),
                                    num_boost_round=max(ROUNDS))
                del a
                gc.collect()
                v = np.ascontiguousarray(x[select][:, :width, :columns]).reshape(-1, columns)
                for rounds in ROUNDS:
                    score = booster.predict(v, num_iteration=rounds).reshape(-1, width)
                    rank = rerank(score, truth[select], width)
                    key = f"{arm}|W{width}|{name}|{rounds}"
                    paired = learner_bootstrap(users, dict(mrr=1 / rank - 1 / base_rank,
                                                           recall10=(rank <= 10).astype(float) - (base_rank <= 10)))
                    results[key] = dict(arm=arm, width=width, fitted_on=name, rounds=rounds,
                                        groups=int(keep.sum()), **summary(rank), paired_vs_shipped=paired)
                    print(key, round(results[key]["mrr"], 5), round(results[key]["recall10"], 5),
                          "d_mrr", round(paired["mrr"]["mean"], 5), flush=True)
                models[arm, width, name] = booster
                del v
                gc.collect()
                print("  fit+score", round(time.time() - start), "s", flush=True)
    picks = {}
    for arm in ("strict", "session"):
        ok = [r for r in results.values() if r["arm"] == arm and r["recall10"] >= base["recall10"]]
        if not ok:
            continue
        best = max(ok, key=lambda r: r["mrr"])
        path = OUT / f"mooc_{arm}.txt"
        models[arm, best["width"], best["fitted_on"]].save_model(str(path), num_iteration=best["rounds"])
        picks[arm] = dict(width=best["width"], fitted_on=best["fitted_on"], rounds=best["rounds"],
                          columns=STRICT_COLUMNS if arm == "strict" else ALL_COLUMNS,
                          selection=dict(mrr=best["mrr"], recall10=best["recall10"]), model=path.name,
                          model_sha256=sha(path))
    dump(OUT / "mooc_validation.json", dict(selection_rows=[int(HALF), int(TEST - 1)], learners=int(len(set(users))),
                                            shipped=base, settings=results, picks=picks))
    here = Path(__file__).resolve().parent
    files = [here / f for f in ("common.py", "wide.py", "mooc_gen.py", "mooc_fit.py", "mooc_test.py")]
    files += [ROOT / "PROTOCOL-mooc.md", REPO / "content" / "pace.json", REPO / "learning" / "pace.py",
              REPO / "learning" / "sequence.py"]
    dump(OUT / "mooc_freeze.json", dict(frozen_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                        picks=picks, files={p.name: sha(p) for p in files}))
    print(json.dumps(picks, indent=2))


if __name__ == "__main__":
    main()
