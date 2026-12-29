# ======================= kernel body: the model the app can run =======================
# One model, one configuration, fixed before any score is read. No item or skill identity, no
# hour or weekday, no columns built from attempt counts, bottom hints, first action or overlap,
# and no hint columns: in this data an answer after a hint is marked wrong by rule, which is not
# what a hint means in the app. Fitted on every fit learner twice: once with population tables,
# once with none (cold start). A second model that keeps the hint columns is fitted only to say
# what leaving them out costs; the first is the one shipped, whatever the scores.
import glob, json, math, time
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import roc_auc_score

T0 = time.time()
OUT = "/kaggle/working"
DROP = {0, 1, 51, 52, 67, 68, 69, 70, 71, 72, 76, 78, 82, 85, 86, 87}
HINT_COLS = {64, 65, 66, 77, 81, 84}
PH = [i for i in range(NF) if i not in DROP]                 # reference arm: hints kept
P = [i for i in PH if i not in HINT_COLS]                    # shipped arm
KEEP = [PH.index(i) for i in P]
PNAMES = [NAMES[i] for i in P]
print("shipped columns", len(P), "reference columns", len(PH), flush=True)


def per_row(T, item, skill):
    return {"ite": T["item_te"][item], "in": T["item_n"][item], "ste": T["skill_te"][skill],
            "sn": T["skill_n"][skill], "irt": T["item_rt"][item], "ihint": T["item_hint"][item]}


def cold_rows(n, p0):
    z = np.zeros(n)
    return {"ite": np.full(n, p0), "in": z, "ste": np.full(n, p0), "sn": z,
            "irt": np.full(n, np.nan), "ihint": np.full(n, np.nan)}


class Data:
    def __init__(self, rows):
        self.user = rows["user_id"].astype(np.int64); self.item = rows["item_id"].astype(np.int64)
        self.skill = rows["skill_id"].astype(np.int64); self.correct = rows["correct"].astype(np.int64)
        self.ts = rows["timestamp"].astype(np.int64)
        self.start = rows["start_s"].astype(np.float64); self.end = rows["end_s"].astype(np.float64)
        n = len(self.user)
        nanv = np.full(n, np.nan); z = np.zeros(n)
        # attempts, bottom hint, first action and overlap feed dropped columns only: not read
        self.logrt, self.hint, self.bottom, self.fa, self.att, self.logov, self.logdur = clean(
            rows["ms_first_response"], rows["hint_count"], z, nanv, z, nanv, self.start, self.end)
        self.n_items = int(self.item.max()) + 1; self.n_skills = int(self.skill.max()) + 1
        self.z = z

    def population(self, mask):
        return population(self.item, self.skill, self.correct, self.logrt, self.hint, self.att, self.bottom,
                          mask, self.n_items, self.n_skills)

    def features(self, r, p0):
        X = build(self.user, self.item, self.skill, self.correct, self.ts, self.start, self.end, self.logrt,
                  self.hint, self.bottom, self.fa, self.att, self.logov, self.logdur, self.z, self.z,
                  r["ite"], r["in"], r["ste"], r["sn"], r["irt"], r["ihint"], self.z, self.z,
                  self.n_items, self.n_skills, p0)
        return X[:, PH]


def export(dump):
    """node = [feature, threshold, left, right, value, when_missing]; a leaf has left == right == its index."""
    trees = []
    for tree in dump["tree_info"]:
        nodes = []

        def walk(node):
            k = len(nodes)
            nodes.append(None)
            if "leaf_value" in node or "split_feature" not in node:
                nodes[k] = [0, 0.0, k, k, node.get("leaf_value", 0.0), 0]
                return k
            assert node["decision_type"] == "<="
            mode = (1 if node["default_left"] else 0) if node["missing_type"] == "NaN" else 2
            left = walk(node["left_child"]); right = walk(node["right_child"])
            nodes[k] = [node["split_feature"], node["threshold"], left, right, 0.0, mode]
            return k

        walk(tree["tree_structure"])
        trees.append(nodes)
    return trees


path = glob.glob("/kaggle/input/**/rows.parquet", recursive=True)[0]
COLS = ["user_id", "item_id", "skill_id", "correct", "timestamp", "split", "start_s", "end_s",
        "ms_first_response", "hint_count"]
df = pd.read_parquet(path, columns=COLS)
rows = {c: df[c].values for c in COLS}
D = Data(rows)
n = len(df)
y = rows["correct"].astype(np.int32)
split = rows["split"].astype(np.int64)
fit, val, test = split == 0, split == 1, split == 2
fold = (D.user // 5) % 5
print("rows", n, "fit", int(fit.sum()), "val", int(val.sum()), "test", int(test.sum()), "lightgbm", lgb.__version__, flush=True)

full = D.population(fit)
P0 = float(full["p0"])
folds = [D.population(fit & (fold != f)) for f in range(5)]
r_full = {k: np.empty(n, np.float64) for k in ("ite", "in", "ste", "sn", "irt", "ihint")}
def fill(mask, T):
    pr = per_row(T, D.item[mask], D.skill[mask])
    for k in r_full:
        r_full[k][mask] = pr[k]
fill(split != 0, full)
for f in range(5):
    fill(fit & (fold == f), folds[f])
Xf = D.features(r_full, P0)
Xc = D.features(cold_rows(n, P0), P0)
print("features", Xf.shape, round(time.time() - T0), "s", flush=True)

params = dict(objective="binary", learning_rate=0.1, num_leaves=63, min_data_in_leaf=100,
              feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, seed=17, verbose=-1, num_threads=4)
ROUNDS = 300
Xtr = np.concatenate([Xf[fit], Xc[fit]]); ytr = np.concatenate([y[fit], y[fit]])
model = lgb.train(params, lgb.Dataset(Xtr[:, KEEP], ytr, feature_name=PNAMES), ROUNDS)
print("fitted", round(time.time() - T0), "s", flush=True)
model_h = lgb.train(params, lgb.Dataset(Xtr, ytr, feature_name=[NAMES[i] for i in PH]), ROUNDS)
print("fitted reference", round(time.time() - T0), "s", flush=True)
del Xtr
score = lambda X: model.predict(X[:, KEEP], raw_score=True)
out = {"p0": P0, "columns": P, "names": PNAMES, "rounds": ROUNDS, "params": params,
       "rows": {"fit": int(fit.sum()), "val": int(val.sum()), "test": int(test.sum())}, "val": {}, "test": {}}
preds = {}
for name, X in (("full", Xf), ("cold", Xc)):
    out["val"][name] = float(roc_auc_score(y[val], score(X[val])))
    preds[name] = score(X[test]).astype(np.float32)
    out["val"][name + "_hints"] = float(roc_auc_score(y[val], model_h.predict(X[val], raw_score=True)))
    preds[name + "_hints"] = model_h.predict(X[test], raw_score=True).astype(np.float32)
# what a running average gives with no population: the learner's own rate, and their rate on the skill
preds["cold_rate"] = Xc[test][:, PH.index(7)].astype(np.float32)
preds["cold_skill_rate"] = Xc[test][:, PH.index(21)].astype(np.float32)
del Xf

# tables from a class-sized sample of fit learners, applied to the test learners
rng = np.random.default_rng(20261229)
fit_learners = np.unique(D.user[fit])
for size, draws in ((30, 3), (300, 3), (3000, 1)):
    for d in range(draws):
        chosen = rng.choice(fit_learners, size, replace=False)
        T = D.population(np.isin(D.user, chosen))
        X = D.features(per_row(T, D.item, D.skill), float(T["p0"]))
        preds[f"class{size}_{d}"] = score(X[test]).astype(np.float32)
        del X
        print("class", size, d, round(time.time() - T0), "s", flush=True)
for k, v in preds.items():
    out["test"][k] = float(roc_auc_score(y[test], v))
print(json.dumps({"val": out["val"], "test": out["test"]}, indent=1), flush=True)
np.savez_compressed(f"{OUT}/portable_preds.npz", y_test=y[test].astype(np.int8),
                    u_test=D.user[test].astype(np.int32), **preds)
gain = model.feature_importance("gain")
out["top_gain"] = [[PNAMES[i], float(gain[i] / gain.sum())] for i in np.argsort(-gain)[:30]]
json.dump(out, open(f"{OUT}/portable_log.json", "w"), indent=1)
model.save_model(f"{OUT}/portable.txt")
json.dump({"p0": P0, "prior_weight": 5.0, "sitting_seconds": SIT, "names": PNAMES, "trees": export(model.dump_model())},
          open(f"{OUT}/answers-model.json", "w"), separators=(",", ":"))

# ---- made-up learners for the app's parity test: no benchmark row leaves this kernel ----
def synth(seed=7, learners=60, n_items=40, n_skills=8):
    g = np.random.default_rng(seed)
    item_skill = g.integers(0, n_skills, n_items)
    hard = g.normal(0, 1, n_items)
    cols = {k: [] for k in ("user_id", "item_id", "skill_id", "correct", "timestamp", "start_s", "end_s",
                            "ms_first_response", "hint_count")}
    for u in range(learners):
        ability = g.normal(0.3, 1.0)
        t = 1_700_000_000.0 + float(g.integers(0, 10 ** 6))
        for _ in range(int(g.integers(3, 51))):
            kind = g.choice(4, p=[0.6, 0.2, 0.1, 0.1])
            t += float(g.uniform(*[(1, 60), (60, 1700), (1900, 20000), (86400, 864000)][kind]))
            it = int(g.integers(0, n_items))
            took = float(np.exp(g.normal(2.5, 1.0)))
            timed = g.random() > 0.15
            hint = int(g.random() < 0.2)
            c = int(g.random() < 1 / (1 + math.exp(-(ability - hard[it] - 0.8 * hint))))
            start = round(t, 3)
            end = round(start + took, 3)
            for k, v in zip(cols, (u, it, int(item_skill[it]), c, int(start), start, end if timed else np.nan,
                                   float(round(took * 1000)) if timed else np.nan, hint)):
                cols[k].append(v)
            t = end
    return {k: np.asarray(v) for k, v in cols.items()}

S = synth()
SD = Data(S)
su = SD.user
klass = su < 30
T = SD.population(klass)
Xk = SD.features(per_row(T, SD.item, SD.skill), float(T["p0"]))
Xz = SD.features(cold_rows(len(su), P0), P0)
sk, sz = score(Xk), score(Xz)
num = lambda v: None if v != v else float(v)
row = lambda i: [int(SD.item[i]), int(SD.skill[i]), int(SD.correct[i]), int(SD.ts[i]), float(SD.start[i]),
                 num(SD.end[i]), num(S["ms_first_response"][i])]
fx = {"about": "Made-up learners scored by the fitted model in its own library. Row: item, skill, right, whole "
               "second shown, second shown, second answered, milliseconds taken. null means not recorded.",
      "class": [], "learners": []}
for u in range(60):
    idx = np.flatnonzero(su == u)
    if u < 30:
        fx["class"].append([row(i) for i in idx])
    else:
        with_class = u < 45
        s = sk if with_class else sz
        X = Xk if with_class else Xz
        L = {"tables": "class" if with_class else "none", "rows": [row(i) for i in idx],
             "scores": [float(s[i]) for i in idx]}
        if u in (30, 45):
            L["features"] = [[num(v) for v in X[i][KEEP]] for i in idx]
        fx["learners"].append(L)
fx["class_p0"] = float(T["p0"])
json.dump(fx, open(f"{OUT}/answers-fixture.json", "w"), separators=(",", ":"))
print("fixture learners", len(fx["learners"]), "rows", sum(len(l["rows"]) for l in fx["learners"]))
print("done", round(time.time() - T0), "s")
