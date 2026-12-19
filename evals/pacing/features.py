"""Build OULAD next-resource features using only the public pre-cutoff contract."""
from __future__ import annotations

import numpy as np

TYPES = ("oucontent", "quiz", "resource", "url", "forumng", "homepage", "subpage")
BASE = ("recent", "all", "recent_fraction", "recent_share", "ever_share", "log_recent",
        "log_ever", "log_odds_recent", "trend_rank", "scheduled", "release_age",
        "just_released", "nb_recent", "nb_ever", "nb_fraction", "nb_difference",
        "nb_week", "nb_due", "same_type_neighbours", "week", *TYPES)
PERSONAL = ("near_last", "near_week", "near_ever", "near_before", "top_related_age",
            "best_related_age", "top_five_seen", "near_new", "affinity_type", "recent_type",
            "opened_fraction", "last_age", "num_active_days", "last_trend",
            "trend_distance", "week_vs_last", "weighted_type", "missed_newer")
ALL = BASE + PERSONAL


class Snapshot:
    """One purely public catalogue, rebuilt from catalogue values. No student IDs."""
    def __init__(self, catalog, week):
        self.keys = [c["id"] for c in catalog]
        self.index = {k:i for i,k in enumerate(self.keys)}
        self.lesson_index = {l["id"]:i for i,c in enumerate(catalog) for l in c["lessons"]}
        self.n = n = len(self.keys)
        self.week = week
        self.available = np.array([c.get("available",True) for c in catalog], bool)
        self.types = np.asarray([c["skills"][0] for c in catalog])
        sig = [c["signals"] for c in catalog]
        ever = np.array([x["learners"] for x in sig],float)
        recent = np.array([x["recent_learners"] for x in sig],float)
        self.age = week - np.array([week+1 if x["planned_week"] is None else x["planned_week"] for x in sig])
        self.fraction = (recent+1)/(ever+4)
        # Neighbour order is supplied by the retrospective co-open estimator.
        # Pad with a sentinel index to avoid treating the first item as its own evidence.
        self.nb = np.full((n,20), n, dtype=np.int32)
        for i,x in enumerate(sig):
            related = [self.index[k] for k in x["related"] if k in self.index][:20]
            self.nb[i,:len(related)] = related
        self.valid = self.nb < n
        self.count = self.valid.sum(1).clip(1)
        self.recent = recent
        sorted_recent = np.sort(recent[self.available])
        ranks = len(sorted_recent) - np.searchsorted(sorted_recent, recent, side="right")
        def mean(v):
            return np.append(v,0)[self.nb].sum(1)/self.count
        match = (np.append(self.types, "")[self.nb] == self.types[:,None]).sum(1)/self.count
        nearby = mean(self.fraction)
        self.common = np.column_stack((
            recent, ever, self.fraction, recent/max(recent.max(),1), ever/max(ever.max(),1),
            np.log1p(recent), np.log1p(ever), np.log((recent+1)/(ever-recent+3)), np.log1p(ranks),
            self.age != -1, np.clip(self.age,-1,8), self.age == 0,
            np.log1p(mean(recent)), np.log1p(mean(ever)), nearby, self.fraction-nearby,
            mean(self.age!=-1), mean(self.age==0), match, np.full(n,week),
            *[self.types == t for t in TYPES],
        )).astype(np.float32)
        assert self.common.shape == (n,len(BASE))

    def eligible(self, state):
        mask = self.available.copy()
        mask[[self.index[x] for x in state["enrolled"] if x in self.index]]=False
        return np.flatnonzero(mask)

    def personal(self, state, pick):
        n = self.n
        context = state["context"]
        # Membership comes only from activity in this block. That lets the
        # history-swap control preserve exclusions yet replace ALL these values.
        rec = [(self.lesson_index[a["lesson"]], context["day"]-a["day"]) for a in state["activity"]
               if a["lesson"] in self.lesson_index and a["day"]<context["day"]]
        age = np.full(n+1,365)
        first = np.zeros(n+1,int)
        for i,a in rec:
            age[i] = min(age[i],a)
            first[i] = max(first[i],a)
        nb = self.nb[pick]
        recent = age[nb]
        freq = age[:-1] < 365
        same = self.types[pick]
        scale = self.count[pick]
        latest = [i for i,a in rec if a<=7]
        if not latest:
            latest = [i for i,a in rec[-5:]]
        curve = float(np.mean(self.fraction[latest])) if latest else 0.
        sched = [i for i in latest if self.age[i] >= 0]
        stage = float(np.mean(self.age[sched])) if sched else -1.
        # Distinct resources dominate. Reviewing one resource cannot count 200 times.
        from collections import Counter
        all_types = Counter(self.types[freq])
        week_types = Counter(self.types[age[:-1]<=7])
        factor = np.exp2(-age[:-1]/7)*freq
        weights = Counter()
        for kind, weight in zip(self.types, factor):
            weights[kind] += weight
        def affinity(c):
            total = max(1,c.total())
            return np.array([c[t]/total for t in same])
        def const(a):
            return np.full(len(pick), a)
        result = np.column_stack((
            np.exp2(-recent/5).sum(1)/scale, (recent<=7).sum(1)/scale,
            (recent<365).sum(1)/scale, ((recent>7)&(recent<365)).sum(1)/scale,
            np.log1p(recent[:,0]), np.log1p(recent.min(1)), (recent[:,:5]<365).sum(1),
            ((first[nb]<=7) & (recent<=7)).sum(1)/scale,
            affinity(all_types), affinity(week_types), const(freq.mean()), const(np.log1p(age.min())),
            const(len({a for _,a in rec if a<=14})), const(curve), self.fraction[pick]-curve,
            np.where((stage>=0)&(self.age[pick]>=0), self.age[pick]-stage,0),
            affinity(weights), ((recent<=7) & (self.fraction[pick,None] <
                                  np.append(self.fraction,0)[nb])).sum(1)/scale,
        )).astype(np.float32)
        assert result.shape == (len(pick), len(PERSONAL))
        return result

    def matrix(self, state, pick, personal=True):
        base = self.common[pick]
        return np.column_stack([base,self.personal(state,pick)]) if personal else base
