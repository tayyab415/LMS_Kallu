"""Export a frozen second-stage model to plain JSON and check a standard-library scorer against LightGBM.

  PYTHONPATH=lib python3 code/mooc_portable.py session     # or: strict

Writes out/mooc_<arm>_portable.json: [[feature, threshold, left, right, value], ...] per tree,
the layout evals/pacing/score.py already uses. Reads validation rows only.
"""
import sys as _sys
from array import array

from common import *  # noqa: F401,F403

import lightgbm as lgb


def flatten(node, out):
    me = len(out)
    out.append(None)
    if "leaf_value" in node:
        out[me] = [0, 0., me, me, node["leaf_value"]]
    else:
        assert node["decision_type"] == "<=" and node.get("default_left", True) in (True, False)
        left = flatten(node["left_child"], out)
        right = flatten(node["right_child"], out)
        out[me] = [node["split_feature"], node["threshold"], left, right, 0.]
    return me


def walk(row, trees):
    """Standard library only. Features are compared at float32, as they were stored for fitting."""
    features = array("f", row)
    total = 0.
    for tree in trees:
        node = tree[0]
        while node[2] != node[3]:
            node = tree[node[2] if features[node[0]] <= node[1] else node[3]]
        total += node[4]
    return total


def main():
    arm = _sys.argv[1]
    pick = json.loads((OUT / "mooc_freeze.json").read_text())["picks"][arm]
    booster = lgb.Booster(model_file=str(OUT / pick["model"]))
    trees = []
    for info in booster.dump_model()["tree_info"]:
        nodes = []
        flatten(info["tree_structure"], nodes)
        trees.append(nodes)
    path = OUT / f"mooc_{arm}_portable.json"
    path.write_text(json.dumps(dict(arm=arm, width=pick["width"], columns=pick["columns"], trees=trees),
                               separators=(",", ":")))
    data = np.load(OUT / "mooc_fit_rows.npz")
    info = data["info"]
    rows = np.flatnonzero(info[:, 0] >= TRAIN)[:: max(1, int((info[:, 0] >= TRAIN).sum()) // 400)][:400]
    x = data["x"][rows][:, :pick["width"], :pick["columns"]].reshape(-1, pick["columns"])
    native = booster.predict(x)
    portable = np.array([walk(r.tolist(), trees) for r in x])
    same_order = int(np.sum(np.all(
        np.argsort(-native.reshape(len(rows), -1), axis=1, kind="stable")
        == np.argsort(-portable.reshape(len(rows), -1), axis=1, kind="stable"), axis=1)))
    out = dict(arm=arm, trees=len(trees), nodes=sum(map(len, trees)), bytes=path.stat().st_size, lists=len(rows),
               scores=len(x), max_abs_difference=float(np.max(np.abs(native - portable))),
               lists_with_identical_order=same_order)
    dump(OUT / f"mooc_{arm}_portable_check.json", out)
    print(out)


if __name__ == "__main__":
    main()
