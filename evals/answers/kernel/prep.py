"""Data preparation only. No model is fitted here.

Rebuilds the published preprocessing of the 2012-13 problem logs from the raw file, checks it
against the preprocessed file and learner split shipped in the public baseline repository, and
attaches the per-answer behaviour columns of the same raw rows.
"""
import glob, hashlib, json, os, subprocess, sys, time
import numpy as np
import pandas as pd

T0 = time.time()
OUT = "/kaggle/working"
REPO = "https://github.com/theophilegervet/learner-performance-prediction.git"
subprocess.run(["git", "clone", "--depth", "1", REPO, OUT + "/lpp"], check=True)
commit = subprocess.run(["git", "-C", OUT + "/lpp", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
print("baseline repo commit", commit)

raw_path = glob.glob("/kaggle/input/**/2012-2013-data-with-predictions-4-final.csv", recursive=True)[0]
print("raw file", raw_path, os.path.getsize(raw_path))
h = hashlib.sha256()
with open(raw_path, "rb") as f:
    for block in iter(lambda: f.read(1 << 24), b""):
        h.update(block)
raw_sha = h.hexdigest()
print("raw sha256", raw_sha, round(time.time() - T0), "s")

header = pd.read_csv(raw_path, nrows=5, encoding="ISO-8859-1")
print("columns", list(header.columns))
WANT = ["problem_log_id", "skill", "problem_id", "user_id", "assignment_id", "assistment_id", "start_time",
        "end_time", "problem_type", "original", "correct", "bottom_hint", "hint_count", "actions",
        "attempt_count", "ms_first_response", "tutor_mode", "sequence_id", "student_class_id", "position",
        "type", "base_sequence_id", "skill_id", "teacher_id", "school_id", "overlap_time", "template_id",
        "first_action"]
use = [c for c in WANT if c in header.columns]
print("missing wanted columns", [c for c in WANT if c not in header.columns])
df = pd.read_csv(raw_path, usecols=use, encoding="ISO-8859-1", low_memory=False)
print("raw rows", len(df), round(time.time() - T0), "s")
df["raw_row"] = np.arange(len(df))

# --- the published preprocessing (prepare_data.py, assistments12 branch, --remove_nan_skills, min 10) ---
df = df.rename(columns={"problem_id": "item_id"})
try:
    start = pd.to_datetime(df["start_time"], format="mixed")
except Exception as e:  # older pandas
    print("to_datetime fallback", repr(e)[:200])
    start = pd.to_datetime(df["start_time"])
try:
    end = pd.to_datetime(df["end_time"], format="mixed", errors="coerce")
except Exception:
    end = pd.to_datetime(df["end_time"], errors="coerce")
df["timestamp"] = (start - start.min()).dt.total_seconds().astype(np.int64)
epoch = pd.Timestamp("1970-01-01")
df["start_s"] = (start - epoch).dt.total_seconds()
df["end_s"] = (end - epoch).dt.total_seconds()
df["hour"] = start.dt.hour.astype(np.int16)
df["weekday"] = start.dt.weekday.astype(np.int16)
raw_user, raw_item, raw_skill = df["user_id"].copy(), df["item_id"].copy(), df["skill_id"].copy()
df = df[df["correct"].isin([0, 1])]
df["correct"] = df["correct"].astype(np.int32)
df = df[~df["skill_id"].isnull()]
counts = df.groupby("user_id")["user_id"].transform("size")
df = df[counts >= 10].copy()
df["raw_user_id"], df["raw_item_id"], df["raw_skill_id"] = df["user_id"], df["item_id"], df["skill_id"]
df["user_id"] = np.unique(df["user_id"], return_inverse=True)[1]
df["item_id"] = np.unique(df["item_id"], return_inverse=True)[1]
df["skill_id"] = np.unique(df["skill_id"], return_inverse=True)[1]
n_items, n_skills = df["item_id"].nunique(), df["skill_id"].nunique()
Q = np.zeros((n_items, n_skills))
Q[df["item_id"].values, df["skill_id"].values] = 1
combo = np.unique(Q, axis=0, return_inverse=True)[1].ravel()
df["skill_id"] = combo[df["item_id"].values]
print("rebuilt rows", len(df), "users", df["user_id"].nunique(), "items", n_items, "skill tags", n_skills,
      "skill combos", len(np.unique(combo)), round(time.time() - T0), "s")

# --- compare with the shipped preprocessed file and take its row order and learner split ---
D = OUT + "/lpp/data/assistments12/"
ship = pd.read_csv(D + "preprocessed_data.csv", sep="\t")
train_users = pd.read_csv(D + "preprocessed_data_train.csv", sep="\t", usecols=["user_id"])["user_id"].unique()
test_users = pd.read_csv(D + "preprocessed_data_test.csv", sep="\t", usecols=["user_id"])["user_id"].unique()
sha = {}
for name in ("preprocessed_data.csv", "preprocessed_data_train.csv", "preprocessed_data_test.csv"):
    sha[name] = hashlib.sha256(open(D + name, "rb").read()).hexdigest()
print("shipped rows", len(ship), "users", ship["user_id"].nunique(), "train users", len(train_users),
      "test users", len(test_users), "overlap", len(set(train_users) & set(test_users)))
report = dict(baseline_repo=REPO, baseline_commit=commit, raw_file=os.path.basename(raw_path),
              raw_bytes=os.path.getsize(raw_path), raw_sha256=raw_sha, shipped_sha256=sha,
              raw_rows=int(len(raw_user)), rebuilt_rows=int(len(df)), shipped_rows=int(len(ship)),
              users=int(ship["user_id"].nunique()), train_users=int(len(train_users)), test_users=int(len(test_users)))
keys = ["user_id", "timestamp", "item_id", "correct"]
match = len(df) == len(ship)
if match:
    a = np.lexsort([df[k].values for k in reversed(keys)])
    b = np.lexsort([ship[k].values for k in reversed(keys)])
    same = {k: bool(np.array_equal(df[k].values[a], ship[k].values[b])) for k in keys + ["skill_id"]}
    print("columns equal after sorting on the key", same)
    match = all(same.values())
    report["columns_equal"] = same
    key_frame = ship[keys]
    report["rows_with_duplicated_key"] = int(key_frame.duplicated(keep=False).sum())
    print("rows whose key is not unique", report["rows_with_duplicated_key"])
report["row_identity"] = bool(match)
if not match:
    print("MISMATCH: diagnostics")
    print(df[keys + ["skill_id"]].describe().T)
    print(ship.describe().T)
    json.dump(report, open(OUT + "/prep_report.json", "w"), indent=1)
    subprocess.run(["rm", "-rf", OUT + "/lpp"])
    sys.exit(0)
order = np.empty(len(ship), dtype=np.int64)
order[b] = a                      # shipped row i is rebuilt row order[i]
rows = df.iloc[order].reset_index(drop=True)
assert np.array_equal(rows["user_id"].values, ship["user_id"].values)
assert np.array_equal(rows["item_id"].values, ship["item_id"].values)
assert np.array_equal(rows["timestamp"].values, ship["timestamp"].values)
assert np.array_equal(rows["correct"].values, ship["correct"].values)
assert np.array_equal(rows["skill_id"].values, ship["skill_id"].values)
is_test = np.isin(rows["user_id"].values, test_users)
is_train = np.isin(rows["user_id"].values, train_users)
assert (is_test ^ is_train).all()
# validation learners: a fixed fifth of the published training learners
split = np.where(is_test, 2, np.where(rows["user_id"].values % 5 == 0, 1, 0)).astype(np.int8)
rows["split"] = split
for c in ("problem_type", "tutor_mode", "type", "first_action"):
    if c in rows.columns and rows[c].dtype == object:
        codes, names = pd.factorize(rows[c])
        report["codes_" + c] = {str(n): int(i) for i, n in enumerate(names)}
        rows[c] = codes.astype(np.int16)
rows = rows.drop(columns=[c for c in ("start_time", "end_time", "skill") if c in rows.columns])
for s, name in enumerate(("fit", "validation", "test")):
    m = split == s
    report[name] = dict(rows=int(m.sum()), learners=int(rows["user_id"][m].nunique()),
                        correct_rate=float(rows["correct"][m].mean()))
print(json.dumps({k: report[k] for k in ("fit", "validation", "test")}))

# --- descriptive only, training learners only: what the behaviour columns look like ---
tr = rows[split < 2]
desc = {}
for c in ("ms_first_response", "hint_count", "attempt_count", "bottom_hint", "first_action", "overlap_time", "original"):
    if c in tr.columns:
        v = pd.to_numeric(tr[c], errors="coerce")
        desc[c] = dict(null=float(v.isnull().mean()), q=[float(x) for x in v.quantile([0, .01, .1, .25, .5, .75, .9, .99, 1]).values])
desc["duration_s"] = [float(x) for x in (tr["end_s"] - tr["start_s"]).quantile([0, .01, .1, .5, .9, .99, 1]).values]
lag = tr.groupby("user_id")["start_s"].diff()
desc["lag_s"] = [float(x) for x in lag.quantile([0, .01, .1, .5, .9, .99, 1]).values]
desc["lag_negative_share"] = float((lag < 0).mean())
# why same-row behaviour is never a feature: the label is defined from it
if "hint_count" in tr.columns:
    desc["correct_rate_when_hint_this_row"] = float(tr["correct"][tr["hint_count"] > 0].mean())
    desc["correct_rate_when_no_hint_this_row"] = float(tr["correct"][tr["hint_count"] == 0].mean())
if "attempt_count" in tr.columns:
    desc["correct_rate_by_attempts_this_row"] = {str(k): float(v) for k, v in tr.groupby(tr["attempt_count"].clip(0, 4))["correct"].mean().items()}
if "first_action" in tr.columns:
    desc["correct_rate_by_first_action_this_row"] = {str(k): float(v) for k, v in tr.groupby("first_action")["correct"].mean().items()}
report["training_learners_description"] = desc
print(json.dumps(desc, indent=1))
rows.to_parquet(OUT + "/rows.parquet", index=False)
report["rows_parquet_sha256"] = hashlib.sha256(open(OUT + "/rows.parquet", "rb").read()).hexdigest()
report["columns"] = list(rows.columns)
json.dump(report, open(OUT + "/prep_report.json", "w"), indent=1)
subprocess.run(["rm", "-rf", OUT + "/lpp"])
print("done", round(time.time() - T0), "s")
