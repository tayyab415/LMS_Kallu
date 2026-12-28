import copy
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from learning import learner, nextstep
from learning.sequence import Sequence, tree_score
from evals.nextstep.stream import replay


class NextStepTests(TestCase):
    def test_hold_back_all_events_at_one_time(self):
        events = [(0, 1, 5, 2), (1, 1, 8, 2), (2, 2, 6, 2), (3, 1, 4, 3)]
        before = [(list(h), sum(m.counts.get((), {}).values()))
                  for _, _, _, _, h, _, m in replay(events, lambda n: True)]
        self.assertEqual(before, [([], 0), ([], 0), ([], 0), ([5, 8], 3)])

    def test_last_action_predictions_survive_other_learners(self):
        saved = {}
        def capture(uid, history, model):
            saved[uid] = (list(history), sum(model.counts.get((), {}).values()))
        events = [(0, 1, 4, 2), (1, 2, 7, 3), (2, 2, 8, 4), (3, 1, 1, 5)]
        before = [saved.get(u, saved[None]) for _, u, *_ in
                  replay(events, lambda n: n >= 1, capture, 1)]
        self.assertEqual(before, [([], 1), ([7], 2), ([4], 1)])

    def test_scoring_ties_and_tail(self):
        seq = Sequence()
        ids = list(reversed(range(97)))
        self.assertEqual(seq.rank([], ids, []), ids)
        seq.observe([2, 3], 1)
        seq.observe([4, 3], 5)
        self.assertEqual(seq.predict([4, 3], ids)[0][0], 5)
        ranked = seq.rank([4, 3], ids, nextstep._trees())
        self.assertEqual(set(ranked), set(ids))
        self.assertEqual(ranked[16:], seq.predict([4, 3], ids)[0][16:])
        self.assertEqual(tree_score([1, 2], [([[0, 1], [1, 1]], [2, 4, 6, 8])]), 6)

    def test_only_ready_heads_change_order(self):
        data = learner.new_record()
        snapshot = copy.deepcopy(data)
        before = learner.dashboard(data)
        self.assertEqual(data, snapshot)
        self.assertEqual(before['nextCourses'], ['sky', 'optics', 'maps'])
        learner.save_view(data, learner.LESSONS['contours'], 12, [[9,12]])
        after = learner.dashboard(data)
        self.assertEqual(after['nextCourses'][0], 'maps')
        self.assertEqual([c['path'] for c in before['courses']], [c['path'] for c in after['courses']])
        with patch.object(nextstep, '_trees', return_value=None):
            self.assertEqual(learner.dashboard(data)['picks'], after['picks'])
        data['routes']['maps'] = dict(before=[], budget=1)
        self.assertNotIn('maps', learner.dashboard(data)['nextCourses'])

    def test_controls_cannot_promote_a_lesson(self):
        data = learner.new_record()
        before = learner.dashboard(data)['nextCourses']
        for action in ['seek', 'pause', 'speed', 'replay', 'help', 'transcript', 'explain']:
            learner.record_event(data, 'contours', action, 1)
        learner.record_event(data, 'phases', 'watch', 14)
        self.assertEqual(learner.dashboard(data)['nextCourses'], before)

    def test_opt_out_and_missing_weights(self):
        data = learner.new_record()
        with patch.object(nextstep, '_trees', return_value=None):
            self.assertEqual(learner.dashboard(data)['nextCourses'], [])
        learner.set_preferences(data, dict(name='', interests=[], signals=False))
        self.assertFalse(data['activity'])
        self.assertEqual(learner.dashboard(data)['nextCourses'], [])
        data['signals'] = True
        learner.record_event(data, 'phases', 'watch', 13)
        self.assertEqual(learner.dashboard(data)['nextCourses'], [])

    def test_lock_and_recount(self):
        root = Path(__file__).resolve().parents[1]
        here = root/'evals/nextstep'
        for path, expected in json.loads((here/'lock.json').read_text())['files'].items():
            self.assertEqual(sha256((root/path).read_bytes()).hexdigest(), expected, path)
        report = json.loads((here/'recount.json').read_text())
        total = report['scores']['sequence']
        for metric in ['n','hit1','hit3','hit10']:
            self.assertEqual(total[metric], sum(report['groups'][g]['sequence'][metric]
                                               for g in ('first','repeat')))
        self.assertGreater(report['paired']['backoff']['mrr']['interval'][0], 0)
