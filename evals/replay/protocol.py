"""Frozen protocol constants. Mirror of PROTOCOL.md; change both or neither."""
from __future__ import annotations

import hashlib
from pathlib import Path

PROTOCOL_VERSION = "replay-v1.2"  # A2 drops observed duration and adds paired references
PROTOCOL_FILE = Path(__file__).with_name("PROTOCOL.md")

K = 3
MIN_PREFIX = 1
DEV_QUARTERS = ("2015 Q1",)
HOLDOUT_QUARTERS = ("2015 Q2", "2015 Q3")
SPLITS = {"dev": DEV_QUARTERS, "holdout": HOLDOUT_QUARTERS}
BOOTSTRAP_RESAMPLES = 1000
BOOTSTRAP_SEED = 20261218
TIE_SALT = "replay-v1-ties"
PLACEHOLDER_LESSON_SECONDS = 3600
PRIMARY_METRIC = "ndcg@3"
PRIMARY_CONDITION = "history_only"
CONDITIONS = ("history_only", "interests")
LEAKY_METHODS = ("oracle_quarter_popularity",)


def protocol_sha256() -> str:
    return hashlib.sha256(PROTOCOL_FILE.read_bytes()).hexdigest()
