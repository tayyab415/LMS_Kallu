"""Fit the short-list scorer exclusively on earlier activity."""
import json
import numpy as np
from catboost import CatBoostClassifier
from .stream import CACHE, ITEMS, TRAIN, TEST, replay, read

WIDTH = 16


def examples(start, stop, stride):
    events = replay(read(stop), lambda n: n >= start and n % stride == 0)
    x, y = [], []
    for n, user, target, clock, history, times, model in events:
        order, rows = model.features(history, ITEMS, WIDTH)
        gap = clock - times[-1] if times else -1
        prev_gap = times[-1] - times[-2] if len(times) > 1 else -1
        x.extend([row + [prev_gap, gap] for row in rows])
        y.append(order.index(target))
        if len(y) == 1024:
            yield np.asarray(x, dtype='f'), np.asarray(y)
            x, y = [], []
    if y:
        yield np.asarray(x, dtype='f'), np.asarray(y)


def matrix(*args):
    x, y = zip(*examples(*args))
    return np.concatenate(x), np.concatenate(y)


def summary(rank):
    return dict(mrr=np.mean(1/rank), top1=np.mean(rank==1),
                top3=np.mean(rank<=3), top10=np.mean(rank<=10))


def run():
    x, y = matrix(12000, TRAIN, 5)
    v, truth = matrix(TRAIN, TEST, 1)
    print(x.shape, v.shape, flush=True)
    label = (y[:, None] == np.arange(WIDTH)).ravel()
    results = {'backoff': summary(truth+1)}
    for arm, width in [('sequence', -2), ('at_request', None)]:
        clf = CatBoostClassifier(iterations=220, depth=7, learning_rate=.12, random_seed=17,
                                 thread_count=2, verbose=55, allow_writing_files=False)
        clf.fit(x[:, :width], label)
        clf.save_model(str(CACHE / (arm + '.json')), format='json')
        for steps in [60, 120, 220]:
            pred = clf.predict(v[:, :width], prediction_type='RawFormulaVal',
                               thread_count=2, ntree_end=steps).reshape(-1, WIDTH)
            rank = np.argsort(np.argsort(-pred, kind='stable'), kind='stable')
            new = truth.copy()
            use = truth < WIDTH
            new[use] = rank[use, truth[use]]
            results[f'{arm}_{steps}'] = summary(new+1)
        print(results, flush=True)
    (CACHE/'validation.json').write_text(json.dumps(results, indent=2)+'\n')


if __name__ == '__main__':
    run()
