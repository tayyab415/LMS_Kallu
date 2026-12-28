"""Compare the shipped Python ranking path with the fitted scorer on validation."""
from catboost import CatBoostClassifier
import numpy as np

from learning.nextstep import _trees
from learning.sequence import tree_score
from .stream import CACHE, ITEMS, TRAIN, TEST, read, replay


def main():
    clf = CatBoostClassifier()
    clf.load_model(str(CACHE/'sequence.json'), format='json')
    count = 0
    for _, _, _, _, h, _, model in replay(read(TEST), lambda n:n >= TRAIN and n % 100 == 0):
        order, rows = model.features(h, ITEMS)
        raw = clf.predict(np.array(rows,dtype='f'), prediction_type='RawFormulaVal', thread_count=1)
        np.testing.assert_allclose(raw, [tree_score(row, _trees()) for row in rows], atol=1e-10, rtol=0)
        expected = [order[i] for i in np.argsort(-raw, kind='stable')] + order[len(rows):]
        assert expected == model.rank(h, ITEMS, _trees())
        count += 1
    print(count, 'validation lists match')


if __name__ == '__main__':
    main()
