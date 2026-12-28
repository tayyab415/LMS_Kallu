"""Candidate next-activity features on top of the repository's GroupPace. Standard library only.

Past-only columns never read the query time. The session-aware columns read one coarse fact:
how long since this learner's last action, in five buckets, the first of which is "under ten
minutes".
"""
import itertools
from collections import Counter, defaultdict, deque

from common import *  # noqa: F401,F403  (puts the repository on sys.path)
from learning.pace import GroupPace

RETURN_EDGES = (600, 3600, 8 * 3600, 3 * 86400)
SITTING = 1800
# The 20 shipped columns the exported trees split on most often (counted from content/pace.json).
KEEP = [0, 111, 42, 46, 47, 41, 29, 95, 26, 101, 17, 44, 87, 43, 23, 48, 62, 103, 110, 35]
PER_ITEM, SHARED, SESSION = 26, 9, 10
STRICT_COLUMNS = 1 + len(KEEP) + PER_ITEM + SHARED
ALL_COLUMNS = STRICT_COLUMNS + SESSION


def return_bucket(gap):
    return sum(gap >= edge for edge in RETURN_EDGES)


class Wide(GroupPace):
    def __init__(self):
        super().__init__()
        self.windows = [(deque(), Counter(), Counter(), 500), (deque(), Counter(), Counter(), 10000)]
        self.first_rank = {}
        self.disc = defaultdict(Counter)
        self.disc2 = defaultdict(Counter)
        self.disc_n = Counter()
        self.disc_pos = Counter()
        self.disc_recent = Counter()
        self.disc_window = deque()
        self.sitting_start = defaultdict(Counter)
        self.sitting_next = defaultdict(Counter)
        self.ret = defaultdict(Counter)
        self.disc_ret = defaultdict(Counter)
        self.ret_total = Counter()
        self.ret_resume = Counter()
        self.ret_new = Counter()

    def update(self, h, times, item, timestamp):
        super().update(h, times, item, timestamp)
        last = h[-1] if h else None
        for window, count, pairs, size in self.windows:
            window.append((last, item))
            count[item] += 1
            pairs[last, item] += 1
            if len(window) > size:
                old = window.popleft()
                count[old[1]] -= 1
                pairs[old] -= 1
        self.first_rank.setdefault(item, len(self.first_rank))
        new = item not in h
        found = list(dict.fromkeys(h)) if new else None
        if new:
            self.disc[found[-1] if found else None][item] += 1
            if len(found) > 1:
                self.disc2[found[-2], found[-1]][item] += 1
            self.disc_n[item] += 1
            self.disc_pos[item] += len(found)
            self.disc_window.append(item)
            self.disc_recent[item] += 1
            if len(self.disc_window) > 1000:
                self.disc_recent[self.disc_window.popleft()] -= 1
        if h:
            gap = timestamp - times[-1]
            (self.sitting_start if gap > SITTING else self.sitting_next)[last][item] += 1
            rb = return_bucket(gap)
            self.ret[last, rb][item] += 1
            self.ret_total[rb] += 1
            self.ret_resume[rb] += item == last
            self.ret_new[rb] += new
            if new:
                self.disc_ret[found[-1], rb][item] += 1

    def _place(self, item):
        return self.disc_pos[item] / self.disc_n[item] if self.disc_n[item] else -1.

    def extra(self, h, t, order, width, clock):
        """New columns for order[:width]: PER_ITEM + SHARED past-only, then SESSION."""
        items = order[:width]
        n = len(h)
        last = h[-1] if h else None
        visits = Counter(h)
        found = list(visits)
        newest = found[-1] if found else None
        before = found[-2] if len(found) > 1 else None
        first = {}
        for j, x in enumerate(h):
            first.setdefault(x, j)
        start = max(0, n - 1)
        while start > 0 and t[start] - t[start - 1] <= SITTING:
            start -= 1
        sitting = h[start:]
        here = Counter(sitting)
        returns = [j for j in range(1, n) if t[j] - t[j - 1] > SITTING]
        prev_end = h[start - 1] if start > 0 else None
        burst = sum(1 for x in reversed(t) if x == t[-1]) if n else 0
        succ = [h[j + 1] for j in range(n - 1) if h[j] == last]
        decay, follow = defaultdict(float), defaultdict(float)
        for age, x in enumerate(reversed(h[-40:])):
            decay[x] += .85 ** age
        for age, x in enumerate(reversed(succ[-10:])):
            follow[x] += .7 ** age
        frontier = max((self.first_rank.get(x, -1) for x in found), default=-1)
        rank_last = self.first_rank.get(last, -1)
        d1 = self.disc.get(newest, {})
        d2 = self.disc2.get((before, newest), {}) if before is not None else {}
        d1_total, d2_total = sum(d1.values()), sum(d2.values())
        unvisited = sorted((i for i in items if i not in visits), key=lambda i: -d1.get(i, 0))
        disc_rank = {i: r for r, i in enumerate(unvisited)}
        opens = self.sitting_start.get(last, {})
        stays = self.sitting_next.get(last, {})
        opens_total, stays_total = sum(opens.values()), sum(stays.values())
        place_newest = self._place(newest) if newest is not None else -1.
        (_, small, small_pairs, _), (_, big, big_pairs, _) = self.windows
        shared = [n - start, (t[-1] - t[start]) if n else -1, len(returns) + bool(n), burst, len(found),
                  frontier, sum(h[j] == h[j - 1] for j in returns) / max(1, len(returns)), len(returns),
                  sum(first[h[j]] == j for j in range(max(0, n - 10), n))]
        rb = return_bucket(clock - t[-1]) if n else -1
        back = self.ret.get((last, rb), {})
        back_new = self.disc_ret.get((newest, rb), {})
        back_total, back_new_total = sum(back.values()), sum(back_new.values())
        mine = [j for j in range(1, n) if return_bucket(t[j] - t[j - 1]) == rb]
        session = [rb, self.ret_resume[rb] / max(1, self.ret_total[rb]),
                   self.ret_new[rb] / max(1, self.ret_total[rb]),
                   sum(h[j] == h[j - 1] for j in mine) / max(1, len(mine)),
                   sum(first[h[j]] == j for j in mine) / max(1, len(mine)), len(mine)]
        rows = []
        for p, i in enumerate(items):
            r = self.first_rank.get(i, -1)
            place = self._place(i)
            rows.append([
                p, small[i], big[i], small_pairs[last, i], big_pairs[last, i],
                d1.get(i, 0), d1.get(i, 0) / max(1, d1_total), d2.get(i, 0), d2.get(i, 0) / max(1, d2_total),
                self.disc_recent[i], self.disc_n[i],
                place - len(found) if place >= 0 else -99.,
                place - place_newest if place >= 0 and place_newest >= 0 else -99.,
                decay.get(i, 0.), follow.get(i, 0.),
                int(bool(succ) and i == succ[-1]), int(len(succ) > 1 and i == succ[-2]),
                here[i], int(bool(sitting) and i == sitting[0]), int(i == prev_end),
                opens.get(i, 0) / max(1, opens_total), stays.get(i, 0) / max(1, stays_total), opens_total,
                r - rank_last if r >= 0 and rank_last >= 0 else -99, r - frontier if r >= 0 else -99,
                disc_rank.get(i, -1),
                *shared, *session,
                back.get(i, 0), back.get(i, 0) / max(1, back_total), back_total,
                back_new.get(i, 0) / max(1, back_new_total)])
        return rows


def stream(events, wanted, factory=Wide):
    """The repository's replay (evals/nextstep/challenge/fit.py), also yielding the query second."""
    ranker = factory()
    h, t = defaultdict(list), defaultdict(list)
    for seconds, group in itertools.groupby(events, key=lambda e: e[3]):
        batch = list(group)
        for n, u, target, _ in batch:
            if wanted(n):
                yield n, u, target, seconds, ranker, h[u], t[u]
        for _, u, item, _ in batch:
            ranker.update(h[u], t[u], item, seconds)
            h[u].append(item)
            t[u].append(seconds)


class Rows:
    """Turn replayed events into second-stage rows, a few thousand events at a time."""

    def __init__(self, trees, width, sink):
        self.trees, self.width, self.sink = trees, width, sink
        self.base, self.new, self.info = [], [], []

    def add(self, n, u, item, clock, ranker, h, t):
        order, rows = ranker.timed_features(h, t, ITEMS, self.width)
        self.base.append(rows)
        self.new.append(ranker.extra(h, t, order, self.width, clock))
        self.info.append((n, u, item, int(item in h), len(h), order.index(item)))
        if len(self.info) == 2048:
            self.flush()

    def flush(self):
        if not self.info:
            return
        base = np.asarray(self.base, dtype="f").reshape(-1, len(self.base[0][0]))
        raw = oblivious(self.trees, base)
        new = np.asarray(self.new, dtype="f").reshape(len(base), -1)
        x = np.concatenate([raw[:, None].astype("f"), base[:, KEEP], new], axis=1)
        assert x.shape[1] == ALL_COLUMNS, x.shape
        self.sink(np.asarray(self.info), x.reshape(len(self.info), self.width, -1),
                  raw.reshape(len(self.info), self.width))
        self.base, self.new, self.info = [], [], []


def shipped_rank(raw, truth):
    """Rank under the shipped ranker: its scores reorder the first 16 of the backoff order."""
    idx = np.argsort(-raw[:, :WIDTH], axis=1, kind="stable")
    place = np.argmax(idx == truth[:, None], axis=1)
    return np.where(truth < WIDTH, place, truth) + 1


def rerank(score, truth, width):
    idx = np.argsort(-score[:, :width], axis=1, kind="stable")
    place = np.argmax(idx == truth[:, None], axis=1)
    return np.where(truth < width, place, truth) + 1
