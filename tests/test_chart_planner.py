"""Budget, coverage and prerequisite checks against a separate subset oracle."""
from itertools import product
import unittest

from learning import learner
from learning.chart_planner import plan


def event(skill, correct, helped=False, kind="revision"):
    return dict(skill=skill, correct=correct, helped=helped, kind=kind, when=100, tag="")


def fresh_oracle():
    # Construct from the course independently. Every prefix of each video is
    # legal, except that rates needs the complete baseline. Try every subset
    # of exercises, including those the planner would never recommend.
    costs = ((0, 9, 19, 28), (0, 9, 17, 25), (0, 8, 16, 25))
    for a, b, c in product(range(4), repeat=3):
        if b and a != 3:
            continue
        for x, y, z, m in product((0, 1), repeat=4):
            if x and a != 3 or y and b != 3 or z and c != 3 or m and b+c != 6:
                continue
            spent = costs[0][a]+costs[1][b]+costs[2][c]+30*x+40*y+45*z+75*m
            value = 5*a+4*b+3*c+16*x+13*y+10*z+22*m
            yield value, -spent


class TestChartPlanner(unittest.TestCase):
    def setUp(self):
        self.data = learner.new_record(False)

    def test_all_fresh_budgets(self):
        oracle = list(fresh_oracle())
        scores = {"baseline": 5, "rates": 4, "trend": 3, "experiment": 16,
                  "diagnosis": 13, "teach": 10, "mission": 22}
        needs = {"rates": ["baseline"], "experiment": ["baseline"],
                 "diagnosis": ["rates"], "teach": ["trend"], "mission": ["rates","trend"]}
        for budget in range(269):
            route = plan(self.data, [], budget)
            total = value = 0
            counts = {}
            for step in route["steps"]:
                path, key, *rest = step["href"].split("/")
                for pre in needs.get(key, []):
                    self.assertEqual(counts.get(pre), 3)
                if path == "#watch":
                    self.assertEqual(int(rest[0]), counts.get(key, 0))
                    self.assertEqual(step["seconds"], int(rest[2])-int(rest[1]))
                else:
                    self.assertNotIn(key, counts)
                counts[key] = counts.get(key, 0)+1
                value += scores[key]
                total += step["seconds"]
            self.assertEqual((value, -total), max(row for row in oracle if -row[1] <= budget), budget)
            self.assertEqual(route["remaining"], budget-total)
            self.assertGreaterEqual(route["remaining"], 0)

    def test_resume_beats_whole_lesson_rule(self):
        course = learner.COURSES["data"]
        learner.set_path(self.data, course, 30, {})
        learner.save_view(self.data, learner.LESSONS["baseline"], 20, [[0,20]])
        self.assertEqual(learner.path(self.data, course)["remaining"], 30)
        self.assertEqual(learner.plan(course, self.data, 10), [])
        route = plan(self.data, [], 10)
        self.assertEqual(route["remaining"], 2)
        self.assertEqual(route["steps"][0]["href"], "#watch/baseline/2/20/28")

    def test_discontinuous_watching_and_seek(self):
        lesson = learner.LESSONS["baseline"]
        learner.save_view(self.data, lesson, 28, [])
        self.assertEqual(plan(self.data, [], 9)["steps"][0]["start"], 0)
        learner.save_view(self.data, lesson, 28, [[0, 2.2], [4, 6], [8.3, 9]])
        step = plan(self.data, [], 7)["steps"][0]
        self.assertEqual((step["start"], step["end"], step["seconds"]), (2.2, 8.3, 7))
        self.assertFalse(plan(self.data, [], 6)["steps"])

    def test_results_change_route_without_awarding_credit(self):
        no_help = event("baseline", True)
        hint = event("baseline", True, True)
        missed = event("trend", False)
        self.assertEqual(plan(self.data, [no_help], 30)["steps"][0]["href"], "#watch/rates/0/0/9")
        self.assertEqual(plan(self.data, [hint], 30)["steps"][0]["href"], "#charts/experiment")
        self.assertEqual(plan(self.data, [missed], 30)["steps"][0]["href"], "#watch/trend/0/0/8")
        self.assertEqual(self.data, learner.new_record(False))

    def test_counts_only_actual_checks(self):
        l = learner.LESSONS["baseline"]
        learner.record_answer(self.data, l, True, "diagnostic")
        self.assertFalse(any(s["href"].startswith("#watch/baseline") for s in plan(self.data, [], 300)["steps"]))
        learner.record_answer(self.data, l, False, "practice", topic=0)
        self.assertEqual(plan(self.data, [], 9)["steps"][0]["href"], "#watch/baseline/0/0/9")

    def test_recovery_order_respects_dependencies(self):
        missed = event("trend", False)
        self.assertEqual(plan(self.data, [missed], 120)["steps"][0]["href"], "#watch/trend/0/0/8")
        history = [event("baseline", True, True), event("rates", False)]
        for budget in range(269):
            steps = plan(self.data, history, budget)["steps"]
            self.assertLessEqual(sum(s["seconds"] for s in steps), budget)
            completed = {"baseline"}
            for step in steps:
                _, key, *rest = step["href"].split("/")
                if rest:
                    self.assertNotEqual(key, "baseline")
                    if rest[0] == "2":
                        completed.add(key)
                if key in ("diagnosis", "mission"):
                    self.assertIn("rates", completed)
                if key in ("teach", "mission"):
                    self.assertIn("trend", completed)

    def test_no_repeated_activities_after_success_and_time_bounds(self):
        done = [event("baseline", True), event("rates", True), event("trend", True, kind="mission")]
        self.assertEqual(plan(self.data, done, 300), {"steps": [], "remaining": 300})
        for budget in [-1, True, "30", 2.5, 86401]:
            with self.assertRaises(learner.InputError):
                plan(self.data, [], budget)
