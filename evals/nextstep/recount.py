"""Read saved ordered IDs independently. Do not call the ranker or train anything."""
import csv
from hashlib import sha256
from itertools import groupby
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
CACHE = Path('.local/nextstep')


def compare(diff, users):
    _, idx = np.unique(users, return_inverse=True)
    counts = np.bincount(idx)
    totals = np.bincount(idx, weights=diff)
    rng = np.random.default_rng(20261221)
    samples = rng.integers(len(counts), size=(2000, len(counts)))
    estimates = totals[samples].sum(axis=1) / counts[samples].sum(axis=1)
    return dict(delta=diff.mean(), interval=np.quantile(estimates, [.025, .975]).tolist())


def count(ranks):
    return dict(n=len(ranks), mrr=float(np.mean(1 / ranks)),
                **{f'hit{k}':int((ranks <= k).sum()) for k in (1, 3, 10)})


def main():
    lock = json.loads((HERE/'lock.json').read_text())
    assert (CACHE/'started').read_text() == sha256((HERE/'lock.json').read_bytes()).hexdigest()
    truth = []
    histories = defaultdict(list)
    with (CACHE/'mooc.csv').open() as file:
        reader = csv.reader(file)
        next(reader)
        for _, rows in groupby(reader, key=lambda r:r[2]):
            batch = [(int(r[0]), int(r[1])) for r in rows]
            for user, item in batch:
                truth.append((user, item, int(item in histories[user]), len(histories[user])))
            for user, item in batch:
                histories[user].append(item)
    path = CACHE/'predictions.npz'
    data = np.load(path)
    records = data['records']
    assert len(truth) == 411749 and len(records) == 41175
    np.testing.assert_array_equal(records, truth[-41175:])
    users, targets, seen, length = records.T
    scores = json.loads((HERE/'scores.json').read_text())
    ranks = {}
    for arm, expected in scores.items():
        order = data[arm]
        assert order.shape == (len(users), 97) and (np.sort(order, axis=1) == np.arange(97)).all()
        rank = np.asarray([row.tolist().index(int(item))+1 for row, item in zip(order, targets)])
        ranks[arm] = rank
        totals = count(rank)
        assert abs(totals['mrr']-expected['mrr']) < 1e-12
        for k in (1, 3, 10):
            assert totals[f'hit{k}'] / len(rank) == expected[f'top{k}']
    report = dict(learners=len(set(users)), predictions_sha256=sha256(path.read_bytes()).hexdigest(),
                  scores={k:count(v) for k,v in ranks.items()}, groups={}, paired={})
    for label, mask in [('first', seen==0), ('repeat', seen==1), ('cold', length==0),
                        ('first_with_history', (seen==0) & (length>0))]:
        report['groups'][label] = dict(learners=len(set(users[mask])), **{
            k:count(r[mask]) for k,r in ranks.items() if mask.any()})
    for ref in [lock['reference'], 'backoff', 'immediate']:
        report['paired'][ref] = {
            'mrr':compare(1/ranks['sequence'] - 1/ranks[ref],users),
            'top3':compare((ranks['sequence']<=3).astype(float) - (ranks[ref]<=3), users)}
    (HERE/'recount.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['learners'], report['scores'], report['paired'])


if __name__ == '__main__':
    main()
