"""Load, verify, clean and split the ASSISTments 2009 skill-builder file.

Raw records never leave .local/knowledge/. Only aggregates are written to
the tree.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .receipts import ROOT, sha256_file

CONFIG = json.loads((Path(__file__).resolve().parent / "config.json").read_text())

# Columns a feature may read. Everything else is dropped right after cleaning,
# so identity, class, teacher, school and timing columns cannot reach a model.
KEEP = ["user", "order", "item", "skill", "correct", "help"]


def verify_raw(cfg=CONFIG):
    path = ROOT / cfg["dataset"]["path"]
    if not path.exists():
        raise FileNotFoundError(f"{path} missing; download from {cfg['dataset']['download']}")
    digest = sha256_file(path)
    if digest != cfg["dataset"]["sha256"]:
        raise RuntimeError(f"checksum mismatch: {digest}")
    return path


def clean(raw):
    """Apply the frozen cleaning rules to a raw ASSISTments frame."""
    d = raw[(raw["original"] == 1) & (raw["attempt_count"] > 0)].copy()
    skill = d["skill_id"].astype("string").fillna("none").str.replace(r"\.0$", "", regex=True)
    help_ = (d["hint_count"].fillna(0) > 0) | d["first_action"].isin([1, 2])
    out = pd.DataFrame({
        "user": d["user_id"].astype(np.int64).to_numpy(),
        "order": d["order_id"].astype(np.int64).to_numpy(),
        "item": d["problem_id"].astype(np.int64).to_numpy(),
        "skill": skill.astype(str).to_numpy(),
        "correct": d["correct"].astype(np.int8).to_numpy(),
        "help": help_.astype(np.int8).to_numpy(),
    })
    return out.sort_values(["user", "order"], kind="mergesort").reset_index(drop=True)


def load(cfg=CONFIG):
    raw = pd.read_csv(verify_raw(cfg), encoding="latin1", low_memory=False,
                      usecols=["user_id", "order_id", "problem_id", "skill_id", "original",
                               "attempt_count", "correct", "hint_count", "first_action"])
    return clean(raw)


def split_of(user, salt):
    b = int(hashlib.sha256(f"{salt}{user}".encode()).hexdigest(), 16) % 100
    return b


def assign_splits(users, cfg=CONFIG):
    s = cfg["split"]
    buckets = np.array([split_of(u, s["salt"]) for u in users])
    return np.where(buckets < s["train_below"], "train",
                    np.where(buckets < s["dev_below"], "dev", "final"))


def with_splits(df, cfg=CONFIG):
    users = df["user"].unique()
    m = dict(zip(users, assign_splits(users, cfg)))
    return df.assign(split=df["user"].map(m))


def temporal_cut(df, cfg=CONFIG):
    return float(np.quantile(df["order"].to_numpy(), cfg["temporal_cut_quantile"]))
