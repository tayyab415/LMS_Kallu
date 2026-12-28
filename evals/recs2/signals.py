"""Cohort signals for one simulated learner, from the OTHER learners' observed histories.

Only `state["enrolled"]` of other learners is read. No `future`, no hidden field.
The target learner's own history is left out of every count (leave one out).
"""
from __future__ import annotations

import copy
import math
from collections import Counter

RELATED_N = 20


class Cohort:
    """Counts over every learner's observed history in one catalogue."""

    def __init__(self, catalog, learners):
        self.ids = [c["id"] for c in catalog]
        self.histories = [list(dict.fromkeys((l["state"].get("enrolled") or []))) for l in learners]
        self.ever, self.latest, self.pairs = Counter(), Counter(), Counter()
        for h in self.histories:
            self.ever.update(h)
            if h:
                self.latest[h[-1]] += 1
            for a in h:
                for b in h:
                    if a != b:
                        self.pairs[a, b] += 1

    def signals(self, i):
        """{course id: signals} with learner i removed."""
        own = self.histories[i]
        mine = set(own)
        ever = {c: self.ever[c] - (c in mine) for c in self.ids}
        latest = {c: self.latest[c] - (bool(own) and own[-1] == c) for c in self.ids}
        out = {}
        for c in self.ids:
            scored = []
            for pos, d in enumerate(self.ids):
                if d == c:
                    continue
                both = self.pairs[c, d] - (c in mine and d in mine)
                if both > 0:
                    scored.append((-both / math.sqrt(ever[c] * ever[d]), pos, d))
            out[c] = {"learners": ever[c], "recent_learners": latest[c], "planned_week": None,
                      "related": [d for _, _, d in sorted(scored)[:RELATED_N]]}
        return out

    def attach(self, catalog, i):
        """A deep copy of the catalogue with learner i's leave-one-out signals."""
        cat = copy.deepcopy(catalog)
        sig = self.signals(i)
        for c in cat:
            c["signals"] = sig[c["id"]]
        return cat
