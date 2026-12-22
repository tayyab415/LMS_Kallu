"""Deterministic checks of timing and all chart review question variants."""
import re
import unittest

from learning.chart_revision import schedule, present, grade
from learning.learner import InputError

HOUR = 3600
DAY = 24 * HOUR


def row(when=0, skill='baseline', correct=True, helped=False, kind='experiment', tag=''):
    return dict(when=when, skill=skill, correct=correct, helped=helped, kind=kind, tag=tag)


class RevisionTest(unittest.TestCase):
    def test_no_preview_or_future_attempts(self):
        for history in ([], [row(correct=None)], [row(when=10)], [row(skill='other')]):
            self.assertEqual(schedule(history, 9), [])
            self.assertIsNone(present(history, 9))

    def test_first_due_boundary(self):
        for correct, helped, hours in [(False, False, 6), (False, True, 6), (True, True, 12),
                                       (True, None, 12), (True, False, 24)]:
            history = [row(.125, correct=correct, helped=helped)]
            due = .125 + hours*HOUR
            self.assertEqual(schedule(history, 1), [dict(skill='baseline', due=due)])
            self.assertIsNone(present(history, due-.001))
            self.assertEqual(present(history, due)['skill'], 'baseline')

    def test_skill_order_and_due_item_consumption(self):
        history = [row(skill='rates'), row(skill='trend', correct=False), row(helped=True)]
        self.assertEqual([r['skill'] for r in schedule(history, DAY)], ['trend', 'baseline', 'rates'])
        for skill in ['trend', 'baseline', 'rates']:
            task = present(history, DAY)
            self.assertEqual(task['skill'], skill)
            history.append(row(DAY, skill=skill, kind='revision'))
        self.assertIsNone(present(history, DAY))

    def test_practice_cannot_bury_a_miss_or_advance_spacing(self):
        history = [row(correct=False), row(10), row(25), row(DAY)]
        self.assertEqual(schedule(history, DAY)[0]['due'], 6*HOUR)
        history.append(row(DAY, kind='revision'))
        self.assertEqual(schedule(history, DAY)[0]['due'], 2*DAY)
        history += [row(DAY+1, kind='revision'), row(DAY+2)]
        self.assertEqual(schedule(history, DAY+2)[0]['due'], 2*DAY)

    def test_only_due_successes_extend_spacing_and_help_resets_it(self):
        history = [row()]
        now = DAY
        for days in [3, 7, 14, 28, 28]:
            history.append(row(now, kind='revision'))
            self.assertEqual(schedule(history, now)[0]['due'], now + days*DAY)
            now += days*DAY
        for correct, hours in [(True, 12), (False, 6)]:
            retry = history + [row(now, correct=correct, helped=True, kind='revision')]
            due = now + hours*HOUR
            self.assertEqual(schedule(retry, now)[0]['due'], due)
            retry.append(row(due, kind='revision'))
            self.assertEqual(schedule(retry, due)[0]['due'], due + DAY)

    def test_all_choices_against_numbers_in_public_prompt(self):
        for skill in ['baseline', 'rates', 'trend']:
            history = [row(skill=skill)]
            prompts = set()
            for _ in range(100):
                now = history[-1]['when'] + 30*DAY
                task = present(history, now)
                self.assertNotIn('answer', task)
                self.assertNotIn(task['prompt'], prompts)
                prompts.add(task['prompt'])
                values = list(map(int, re.findall(r'\d+', task['prompt'])))
                if skill == 'baseline':
                    a, b, c = values[:3]
                    key = str(a-c if len(values)==4 else (b-c)//(a-c))
                elif skill == 'rates':
                    a, b, c, d = values
                    if 'badge' in task['prompt']:
                        key = str(a+c)
                    else:
                        key = 'Monday' if a*d > c*b else 'Tuesday' if a*d < c*b else 'Same rate'
                else:
                    delta = values[-1] - values[0]
                    key = f'{abs(delta)} ' + ('more' if delta > 0 else 'fewer')
                self.assertEqual(task['choices'].count(key), 1)
                self.assertEqual(len(set(task['choices'])), 3)
                for i, choice in enumerate(task['choices']):
                    result = grade(task, i)
                    self.assertIs(result['correct'], choice == key)
                    self.assertEqual(result['skill'], skill)
                history.append(row(now, skill=skill, kind='revision', tag=result['tag']))

    def test_reject_invalid_choices(self):
        for bad in [False, True, 1.0, '1', None, [], {}, -1, 3]:
            with self.assertRaises(InputError):
                grade(present([row()], DAY), bad)
