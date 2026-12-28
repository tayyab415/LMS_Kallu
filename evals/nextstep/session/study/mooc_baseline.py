"""Reproduce Orbit's shipped next-activity ranker on validation and on the reused test period.

Uses the repository's GroupPace features and the exported trees in content/pace.json.
No CatBoost needed: the exported trees are evaluated with numpy at float32, as the repo's
own test does. Saves per-row ranks, the reranked prefix and raw scores for later pairing.

  python3 code/mooc_baseline.py
"""
import time

from common import *  # noqa: F401,F403
from learning.pace import RANKERS
from evals.nextstep.challenge.fit import stream


def main():
    model = json.loads((REPO / "content" / "pace.json").read_bytes())
    trees, factory = model["trees"], RANKERS[model["name"]]
    meta, orders, pending, scores = [], [], [], []

    def flush():
        if pending:
            x = np.asarray(pending, dtype="f").reshape(-1, len(pending[0][0]))
            scores.append(oblivious(trees, x).reshape(-1, WIDTH))
            pending.clear()

    start = time.time()
    for n, u, item, ranker, h, t in stream(S.read(END), TRAIN, factory=factory):
        order, rows = ranker.timed_features(h, t, ITEMS)
        pending.append(rows)
        orders.append(order)
        meta.append((n, u, item, int(item in h), len(h)))
        if len(pending) == 4096:
            flush()
            print(len(meta), round(time.time() - start), "s", flush=True)
    flush()
    meta = np.asarray(meta)
    orders = np.asarray(orders, dtype="uint8")
    raw = np.concatenate(scores)
    idx = np.argsort(-raw, axis=1, kind="stable")
    ranked = orders.copy()
    ranked[:, :WIDTH] = np.take_along_axis(orders[:, :WIDTH], idx, axis=1)
    rank = np.argmax(ranked == meta[:, 2:3], axis=1) + 1
    backoff = np.argmax(orders == meta[:, 2:3], axis=1) + 1
    np.savez_compressed(OUT / "mooc_baseline.npz", meta=meta, orders=orders, raw=raw.astype("f8"),
                        rank=rank, backoff=backoff)
    val, test = meta[:, 0] < TEST, meta[:, 0] >= TEST
    result = dict(model=model["name"], trees=len(trees), pace_json_sha256=sha(REPO / "content" / "pace.json"),
                  validation=summary(rank[val]), test=summary(rank[test]),
                  backoff_validation=summary(backoff[val]), backoff_test=summary(backoff[test]),
                  truth_outside_prefix=dict(validation=float(np.mean(backoff[val] > WIDTH)),
                                            test=float(np.mean(backoff[test] > WIDTH))),
                  seconds=round(time.time() - start))
    dump(OUT / "mooc_baseline.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
