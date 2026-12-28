"""Negative control: the same ranker with cohort signals attached to the wrong courses."""
from __future__ import annotations

import hashlib
import json
import random

from learning import cohort


def shuffled(catalog):
    """Permute the `signals` blocks across catalogue entries. Seeded by the catalogue itself."""
    seed = hashlib.sha256(json.dumps([c.get("id") for c in catalog]).encode()).hexdigest()
    blocks = [c.get("signals") for c in catalog]
    random.Random(seed).shuffle(blocks)
    return [dict(c, signals=b) for c, b in zip(catalog, blocks)]


def recommend(catalog, state, k=3):
    return cohort.recommend(shuffled(catalog), state, k)
