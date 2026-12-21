"""Lock the pre-test selection, then evaluate one chronological pass."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from catboost import CatBoostClassifier

from .stream import CACHE, ITEMS, TRAIN, TEST, END, read, replay
from .train import WIDTH, summary

HERE = Path(__file__).parent
LOCK = HERE/'lock.json'
PORTABLE = Path('content/nextstep.json')
FILES = [Path('learning/sequence.py'), PORTABLE, *sorted(HERE.glob('*.py')),
         HERE/'PROTOCOL.md', HERE/'validation.json']
ARMS = ['popularity', 'recent', 'transition', 'backoff', 'sequence', 'at_request',
        'immediate', 'shuffled']


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def pack(arm, steps):
    trees = json.loads((CACHE/(arm+'.json')).read_text())['oblivious_trees'][:steps]
    return [[[[s['float_feature_index'], s['border']] for s in tree['splits']],
             tree['leaf_values']] for tree in trees]


def tree_hash(arm, steps):
    # Ignore run UUID, time and other metadata that change on exact refits.
    return sha256(json.dumps(pack(arm, steps)).encode()).hexdigest()


def baselines(history, tables):
    pop = tables[0]
    current = tables[1] if history else pop
    popular = sorted(ITEMS, key=lambda i: pop.get(i, 0), reverse=True)
    recent = list(dict.fromkeys([*reversed(history), *popular]))
    transition = sorted(popular, key=lambda i: current.get(i, 0), reverse=True)
    return popular, recent, transition


def freeze():
    if LOCK.exists():
        raise FileExistsError(LOCK)
    results = json.loads((CACHE/'validation.json').read_text())
    ranks = []
    for _, _, target, _, history, _, model in replay(read(TEST), lambda n: n >= TRAIN):
        tables = [model.counts.get(k, {}) for k in list(model.keys(history))[:2]]
        ranks.append([o.index(target)+1 for o in baselines(history, tables)])
    for arm, rank in zip(ARMS, np.asarray(ranks).T):
        results[arm] = summary(rank)
    ref = max(ARMS[:3], key=lambda arm: results[arm]['mrr'])
    best = {arm: max((60, 120, 220), key=lambda step: results[f'{arm}_{step}']['mrr'])
            for arm in ['sequence', 'at_request']}
    assert results[f"sequence_{best['sequence']}"]['mrr'] > results['backoff']['mrr']
    PORTABLE.write_text(json.dumps(pack('sequence', best['sequence']), separators=(',', ':')))
    (HERE/'validation.json').write_text(json.dumps(results, indent=2)+'\n')
    lock = dict(reference=ref, steps=best, files={str(p.relative_to(Path.cwd())): digest(p)
                 for p in (f.resolve() for f in FILES)},
                weights={arm: tree_hash(arm, best[arm]) for arm in best})
    LOCK.write_text(json.dumps(lock, indent=2)+'\n')
    print(ref, best)


def infer(arm, steps, x, orders):
    clf = CatBoostClassifier()
    clf.load_model(str(CACHE/(arm+'.json')), format='json')
    raw = clf.predict(x, prediction_type='RawFormulaVal', thread_count=2, ntree_end=steps)
    if arm == 'sequence':
        # Independent portable tree format. Compare every raw score to the fitted engine.
        approx = np.zeros(len(x))
        columns = np.ascontiguousarray(x.T)
        for splits, leaves in json.loads(PORTABLE.read_text()):
            leaf = np.zeros(len(x), dtype=np.int32)
            for bit, (feature, border) in enumerate(splits):
                leaf += (columns[feature] > np.float32(border)).astype(np.int32) << bit
            approx += np.asarray(leaves)[leaf]
        np.testing.assert_allclose(raw, approx, rtol=0, atol=1e-10)
    idx = np.argsort(-raw.reshape(-1, WIDTH), kind='stable')
    result = orders.copy()
    result[:, :WIDTH] = np.take_along_axis(orders, idx, axis=1)
    return result


def evaluate():
    lock = json.loads(LOCK.read_text())
    for path, expected in lock['files'].items():
        if digest(Path(path)) != expected:
            raise ValueError(path)
    for arm, expected in lock['weights'].items():
        if tree_hash(arm, lock['steps'][arm]) != expected:
            raise ValueError(arm)
    with (CACHE/'started').open('x') as f:
        f.write(digest(LOCK))
    rng = np.random.default_rng(20261221)
    predictions = defaultdict(list)
    records, gaps, earlier = [], [], []
    # Save features at the evaluation boundary and just after each timestamp.
    # Only the learner who acted gets a refreshed proactive list.
    snapshots, rows, lists = {}, [], []
    def save(user, history, model):
        order, features = model.features(history, ITEMS)
        snapshots[user] = len(lists)
        lists.append(order)
        rows.append(np.asarray(features, dtype='f'))

    for n, u, item, clock, h, ts, model in replay(read(END), lambda n: n >= TEST,
                                                  after=save, boundary=TEST):
        order, features = model.features(h, ITEMS)
        earlier.append(snapshots.get(u, snapshots[None]))
        rows.append(np.asarray(features, dtype='f'))
        lists.append(order)
        records.append((u, item, int(item in h), len(h), len(lists)-1))
        gaps.append((ts[-1]-ts[-2] if len(ts)>1 else -1, clock-ts[-1] if ts else -1))
        tables = [model.counts.get(k, {}) for k in list(model.keys(h))[:2]]
        for arm, ranking in zip(ARMS, baselines(h, tables)):
            predictions[arm].append(ranking)
        predictions['shuffled'].append(rng.permutation(ITEMS))
    assert len(records) == END-TEST
    records = np.asarray(records)
    chosen = records[:, -1]
    lists = np.asarray(lists, dtype='uint8')
    x = np.concatenate(rows)
    del rows
    predictions['backoff'] = lists[chosen]
    ranked = infer('sequence', lock['steps']['sequence'], x, lists)
    predictions['immediate'] = ranked[earlier]
    predictions['sequence'] = ranked[chosen]
    timed = np.column_stack((x.reshape(len(lists), WIDTH, -1)[chosen].reshape(-1,x.shape[1]),
                             np.repeat(np.asarray(gaps, dtype='f'), WIDTH, axis=0)))
    predictions['at_request'] = infer('at_request', lock['steps']['at_request'], timed, lists[chosen])
    packed = {arm: np.asarray(predictions[arm], dtype='uint8') for arm in ARMS}
    np.savez_compressed(CACHE/'predictions.npz', records=records[:, :4], **packed)
    ranks = {arm: np.argmax(p == records[:, 1:2], axis=1)+1 for arm, p in packed.items()}
    results = {arm: summary(rank) for arm, rank in ranks.items()}
    (HERE/'scores.json').write_text(json.dumps(results, indent=2)+'\n')
    print(results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['freeze', 'test'])
    args = parser.parse_args()
    freeze() if args.command == 'freeze' else evaluate()
