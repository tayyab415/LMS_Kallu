"""Rank eligible activities from past transitions. No grades or course prerequisites here."""
from collections import Counter, defaultdict, deque


class Sequence:
    """One stream per course. The caller owns learner histories and candidate order."""

    def __init__(self):
        self.counts = defaultdict(Counter)
        self.recent = Counter()
        self.window = deque()
        self.conditional = defaultdict(Counter)
        self.transitions = Counter()

    @staticmethod
    def keys(history):
        yield ()
        for n in range(1, min(5, len(history)) + 1):
            yield tuple(history[-n:])

    @staticmethod
    def contexts(history, visits):
        if history:
            last = history[-1]
            yield 'visit', last, min(4, visits[last])
            yield 'newest', last, next(reversed(visits))
            yield 'previous', last, next((i for i in reversed(history) if i != last), None)
            yield 'extent', last, len(visits) // 5

    def observe(self, history, target):
        for key in self.keys(history):
            self.counts[key][target] += 1
        self.recent[target] += 1
        last = history[-1] if history else None
        for key in self.contexts(history, Counter(history)):
            self.conditional[key][target] += 1
        self.transitions[last, target] += 1
        self.window.append((last, target))
        if len(self.window) > 2500:
            pair = self.window.popleft()
            self.recent[pair[1]] -= 1
            self.transitions[pair] -= 1

    def predict(self, history, candidates):
        """Interpolate longer suffixes with shorter ones when support is thin."""
        tables = [self.counts.get(key, {}) for key in self.keys(history)]
        prior = tables[0]
        total = sum(prior.values()) or 1
        recent = len(self.window) or 1
        scores = {i: .35 * prior.get(i, 0) / total + .65 * self.recent[i] / recent
                  for i in candidates}
        for table in tables[1:]:
            if not table:
                break
            weight = 2 + 2 * len(table)
            factor = weight / (sum(table.values()) + weight)
            scores = {i: factor * (score + table.get(i, 0) / weight)
                      for i, score in scores.items()}
        return sorted(scores, key=scores.get, reverse=True), scores, tables

    def features(self, history, candidates, limit=16):
        """Rerank a short prefix. Lower positions keep their exact backoff order."""
        order, scores, tables = self.predict(history, candidates)
        previous = {item: len(history) - j for j, item in enumerate(history)}
        visits = Counter(history)
        last = history[-1] if history else None
        last_new = next(reversed(visits), None)
        fresh = self.counts.get((last_new,), {})
        prior = tables[0]
        first = tables[1] if history else prior
        rows = []
        for item in order[:limit]:
            rows.append([scores[item], self.recent[item], prior.get(item, 0),
                         previous.get(item, 0), visits[item], int(item == last),
                         fresh.get(item, 0), int(item == last_new),
                         self.counts.get((item,), {}).get(last, 0),
                         self.counts.get((item,), {}).get(item, 0),
                         first.get(last, 0), visits[last], len(history), len(visits),
                         int(last == last_new)])
        for depth in range(1, 6):
            table = tables[depth] if depth < len(tables) else {}
            total = sum(table.values())
            for row, item in zip(rows, order):
                count = table.get(item, 0)
                row.extend([count, total, count / max(1, total)])
        contexts = list(self.contexts(history, visits))
        for j in range(4):
            counts = self.conditional.get(contexts[j], {}) if contexts else {}
            support = sum(counts.values())
            for row, item in zip(rows, order):
                row.extend([counts.get(item, 0), support, counts.get(item, 0) / max(1, support)])
        seen = set(history)
        outgoing = Counter(zip(history, history[1:]))
        for row, item in zip(rows, order):
            links = self.counts.get((item,), {})
            row.extend([self.transitions[last, item], outgoing[last, item],
                        sum(v for k, v in links.items() if k in seen) / max(1, sum(links.values())),
                        max((self.counts.get((i,), {}).get(item, 0)
                             for i in history[-4:-1]), default=0)])
        return order, rows

    def rank(self, history, candidates, trees):
        order, rows = self.features(history, candidates)
        scores = {item: tree_score(row, trees) for item, row in zip(order, rows)}
        return sorted(scores, key=scores.get, reverse=True) + order[len(rows):]


def tree_score(row, trees):
    """Compare at training precision. The same split applies across a tree level."""
    from array import array
    features = array('f', row)
    total = 0.
    for splits, leaves in trees:
        leaf = 0
        for bit, (index, threshold) in enumerate(splits):
            if features[index] > threshold:
                leaf |= 1 << bit
        total += leaves[leaf]
    return total
