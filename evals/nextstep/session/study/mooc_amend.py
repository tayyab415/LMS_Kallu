"""Amendment A1 of PROTOCOL-mooc.md: extra settings, merged selection, new freeze. No test row is read.

  PYTHONPATH=lib python3 code/mooc_amend.py
"""
import gc
import time

from common import *  # noqa: F401,F403
from wide import STRICT_COLUMNS, ALL_COLUMNS, shipped_rank, rerank
from mooc_fit import HALF, PARAMS

import lightgbm as lgb

EXTRA = (("early-validation", (100, 200, 300, 600)), ("train+early-validation", (100, 200)))


def main():
    if (OUT / "mooc_test.started").exists():
        raise SystemExit("the test run has started; no amendment is possible")
    saved = json.loads((OUT / "mooc_validation.json").read_text())
    results, base = saved["settings"], saved["shipped"]
    data = np.load(OUT / "mooc_fit_rows.npz")
    x, info, raw = data["x"], data["info"], data["raw"]
    n, truth = info[:, 0], info[:, 5]
    rows_for = {"early-validation": (n >= TRAIN) & (n < HALF), "train+early-validation": n < HALF}
    select = n >= HALF
    users = info[select, 1]
    base_rank = shipped_rank(raw[select].astype("f8"), truth[select])
    assert summary(base_rank) == base
    models = {}
    for arm, columns in (("strict", STRICT_COLUMNS), ("session", ALL_COLUMNS)):
        for width in (16, 24):
            v = np.ascontiguousarray(x[select][:, :width, :columns]).reshape(-1, columns)
            for name, rounds_list in EXTRA:
                start = time.time()
                keep = rows_for[name] & (truth < width)
                a = np.ascontiguousarray(x[keep][:, :width, :columns]).reshape(-1, columns)
                label = (truth[keep][:, None] == np.arange(width)).ravel().astype("i1")
                booster = lgb.train(PARAMS, lgb.Dataset(a, label, group=np.full(int(keep.sum()), width)),
                                    num_boost_round=max(rounds_list))
                del a
                gc.collect()
                for rounds in rounds_list:
                    rank = rerank(booster.predict(v, num_iteration=rounds).reshape(-1, width), truth[select], width)
                    key = f"{arm}|W{width}|{name}|{rounds}"
                    paired = learner_bootstrap(users, dict(mrr=1 / rank - 1 / base_rank,
                                                           recall10=(rank <= 10).astype(float) - (base_rank <= 10)))
                    results[key] = dict(arm=arm, width=width, fitted_on=name, rounds=rounds, amendment="A1",
                                        groups=int(keep.sum()), **summary(rank), paired_vs_shipped=paired)
                    print(key, round(results[key]["mrr"], 5), round(results[key]["recall10"], 5),
                          "d_mrr", round(paired["mrr"]["mean"], 5), flush=True)
                models[arm, width, name] = booster
                print("  fit+score", round(time.time() - start), "s", flush=True)
            del v
            gc.collect()
    picks = dict(saved["picks"])
    for arm in ("strict", "session"):
        ok = [r for r in results.values() if r["arm"] == arm and r["recall10"] >= base["recall10"]]
        best = max(ok, key=lambda r: r["mrr"]) if ok else None
        if best and best.get("amendment"):
            path = OUT / f"mooc_{arm}.txt"
            models[arm, best["width"], best["fitted_on"]].save_model(str(path), num_iteration=best["rounds"])
            picks[arm] = dict(width=best["width"], fitted_on=best["fitted_on"], rounds=best["rounds"],
                              columns=STRICT_COLUMNS if arm == "strict" else ALL_COLUMNS,
                              selection=dict(mrr=best["mrr"], recall10=best["recall10"]), model=path.name,
                              model_sha256=sha(path))
    saved.update(settings=results, picks=picks, settings_compared=len(results))
    dump(OUT / "mooc_validation.json", saved)
    here = Path(__file__).resolve().parent
    files = [here / f for f in ("common.py", "wide.py", "mooc_gen.py", "mooc_fit.py", "mooc_amend.py", "mooc_test.py")]
    files += [ROOT / "PROTOCOL-mooc.md", REPO / "content" / "pace.json", REPO / "learning" / "pace.py",
              REPO / "learning" / "sequence.py"]
    dump(OUT / "mooc_freeze.json", dict(frozen_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                        amendment="A1", picks=picks, files={p.name: sha(p) for p in files}))
    print(json.dumps(picks, indent=2))


if __name__ == "__main__":
    main()
