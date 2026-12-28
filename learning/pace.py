"""Learn navigation patterns from completed visits. Never read the next arrival time."""

from collections import Counter, defaultdict

from .sequence import Sequence, tree_score


def bucket(gap):
    if gap < 0:
        return -1
    return sum(gap > edge for edge in (0, 1, 3, 8, 25, 120, 600, 3600))


class Pace(Sequence):
    """Back off from a specific path to learners with a similar recent rhythm."""

    def __init__(self):
        super().__init__()
        self.by_context = defaultdict(Counter)
        self.fast = Counter()
        self.pairs = Counter()
        self.starts = Counter()
        self.returning = Counter()
        self.preceded = Counter()
        self.appearances = Counter()

    @staticmethod
    def conditions(h, times):
        if not h:
            return ()
        previous = h[-2] if len(h) > 1 else None
        gap = bucket(times[-1] - times[-2]) if len(times) > 1 else -1
        fresh = h[-1] not in h[:-1]
        tail = h[-11:]
        repeats = sum(a == b for a, b in zip(tail, tail[1:]))
        return (
            (0, h[-1], gap),
            (1, previous, h[-1], gap),
            (2, h[-1], fresh, gap),
            (3, h[-1], fresh, previous),
            (4, h[-1], min(repeats, 3)),
        )

    def update(self, h, times, item, timestamp):
        self.observe(h, item)
        self.appearances[item] += 1
        for condition in self.conditions(h, times):
            self.by_context[condition][item] += 1
        if not h:
            self.starts[item] += 1
            return
        last = h[-1]
        if timestamp - times[-1] <= 2:
            self.fast[last, item] += 1
        if timestamp == times[-1]:
            self.pairs[last, item] += 1
        if item in h:
            self.returning[last, item] += 1
        for x in set(h[-6:]):
            self.preceded[x, item] += 1

    def rank_visits(self, h, times, candidates, trees):
        order, rows = self.timed_features(h, times, candidates)
        scores = {item: tree_score(row, trees) for item, row in zip(order, rows)}
        return sorted(scores, key=scores.get, reverse=True) + order[len(rows) :]

    def timed_features(self, h, times, candidates, width=16):
        order, rows = self.features(h, candidates, width)
        last = h[-1] if h else None
        prev = h[-2] if len(h) > 1 else None
        tail = times[-11:]
        gaps = [b - a for a, b in zip(tail, tail[1:])]
        idx = {v: j for j, v in enumerate(h)}
        groups = [self.by_context.get(k, {}) for k in self.conditions(h, times)]
        support = [sum(g.values()) for g in groups]
        shared = (gaps[::-1] + [-1] * 3)[:3] + [
            sum(g <= 2 for g in gaps),
            sum(g > 120 for g in gaps),
            len(set(h[-10:])),
            len(set(h)) / max(1, len(h)),
            self.fast[prev, last],
            self.pairs[prev, last],
            self.appearances[last],
            self.counts.get((prev,), {}).get(last, 0),
        ]
        first = self.counts.get((last,), {})
        for item, row in zip(order, rows):
            row.extend(shared)
            for j in range(5):
                n = groups[j].get(item, 0) if groups else 0
                total = support[j] if groups else 0
                row.extend([n, total, n / max(total, 1)])
            cnt = first.get(item, 0)
            links = self.counts.get((item,), {})
            k = idx.get(item)
            row.extend(
                [
                    self.fast[last, item],
                    self.fast[last, item] / max(cnt, 1),
                    self.fast[item, last],
                    self.pairs[last, item],
                    self.pairs[item, last],
                    self.returning[last, item] / max(cnt, 1),
                    self.returning[last, item],
                    self.starts[item],
                    self.preceded[last, item],
                    self.preceded[item, last],
                    (times[-1] - times[k]) if k is not None else -1,
                    int(k is not None and k > 0 and h[k - 1] == last),
                    int(k is not None and k + 1 < len(h) and h[k + 1] == last),
                    int(k is not None and k > 0 and h[k - 1] == prev),
                    sum(v for x, v in links.items() if x in h[-6:]) / max(1, sum(links.values())),
                    max(links.values(), default=0) / max(1, sum(links.values())),
                    sum(self.preceded[x, item] for x in h[-4:]),
                    self.counts.get((prev,), {}).get(item, 0),
                ]
            )
        return order, rows


class GroupPace(Pace):
    """Match the prediction boundary when counting transitions with tied times."""

    def __init__(self):
        super().__init__()
        self.group_counts = defaultdict(Counter)
        self.durations = defaultdict(Counter)

    @staticmethod
    def group_keys(h, t):
        if not h:
            return []
        last = h[-1]
        prev = h[-2] if len(h) > 1 else None
        gap = bucket(t[-1] - t[-2]) if len(t) > 1 else -1
        fresh = last not in h[:-1]
        repeat = min(3, h.count(last))
        tail = h[-16:]
        distinct = list(dict.fromkeys(reversed(tail)))
        before = distinct[1] if len(distinct) > 1 else None
        twin = prev if gap == 0 else None
        return [
            (0, last),
            (1, prev, last),
            (2, *h[-3:]),
            (3, last, gap),
            (4, last, fresh, gap),
            (5, last, prev, gap),
            (6, last, before, fresh),
            (7, last, repeat),
            (8, last, twin),
            (9, last, len(set(tail)) // 3),
            (10, *distinct[:3]),
            (11, last, fresh, prev == last),
        ]

    def update(self, h, times, item, timestamp):
        super().update(h, times, item, timestamp)
        if times and times[-1] == timestamp:
            from bisect import bisect_left

            end = bisect_left(times, timestamp)
            h, times = h[:end], times[:end]
        for key in self.group_keys(h, times):
            self.group_counts[key][item] += 1
        if h:
            self.durations[h[-1], item][bucket(timestamp - times[-1])] += 1

    def timed_features(self, h, times, candidates, width=16):
        order, rows = super().timed_features(h, times, candidates, width)
        keys = self.group_keys(h, times)
        last = h[-1] if h else None
        prev = h[-2] if len(h) > 1 else None
        g = bucket(times[-1] - times[-2]) if len(times) > 1 else -1
        tail = h[-10:]
        for depth in range(12):
            counts = self.group_counts.get(keys[depth], {}) if keys else {}
            total = sum(counts.values())
            for row, item in zip(rows, order):
                n = counts.get(item, 0)
                row.extend([n, n / max(1, total)])
        for row, item in zip(rows, order):
            durations = self.durations.get((last, item), {})
            support = max(1, sum(durations.values()))
            prev_counts = self.group_counts.get((0, prev), {})
            item_counts = self.group_counts.get((0, item), {})
            row.extend(
                [
                    durations.get(g, 0) / support,
                    durations.get(1, 0) / support,
                    sum(durations.get(j, 0) for j in (1, 2, 3)) / support,
                    sum(durations.get(j, 0) for j in (7, 8)) / support,
                    prev_counts.get(item, 0),
                    item_counts.get(last, 0),
                    tail.count(item),
                    self.fast[prev, item],
                    self.pairs[prev, item],
                    self.pairs[item, prev],
                    self.pairs[prev, last] + self.pairs[last, prev],
                    sum(a == item and b == last for a, b in zip(tail, tail[1:])),
                    sum(a == last and b == item for a, b in zip(tail, tail[1:])),
                ]
            )
        return order, rows


RANKERS = {"pace": Pace, "groups": GroupPace}
