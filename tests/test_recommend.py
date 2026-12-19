import re
import unittest

from learning.recommend import plan, reason, recommend


def lesson(lid, skill, requires=(), duration=100, title=None):
    return {"id": lid, "title": title or f"Lesson {lid}", "duration": duration,
            "skill": skill, "requires": list(requires), "summary": "", "chapters": []}


def course(cid, lessons, title=None, **extra):
    skills = []
    for l in lessons:
        if l["skill"] not in skills:
            skills.append(l["skill"])
    return {"id": cid, "title": title or cid.title(), "description": "",
            "skills": skills, "lessons": lessons, **extra}


# A small chain: budgeting -> saving -> investing.
MONEY = course("money", [
    lesson("m1", "budgeting", duration=300, title="Making a budget"),
    lesson("m2", "saving", ["budgeting"], duration=200, title="Saving each month"),
    lesson("m3", "investing", ["saving"], duration=400, title="First investments"),
])


def watched(lid, seconds):
    return {lid: {"seconds": seconds, "position": seconds}}


class PlanTests(unittest.TestCase):
    def test_empty_state_follows_teaching_order(self):
        self.assertEqual(plan(MONEY, {}), ["m1", "m2", "m3"])

    def test_missing_state_fields_are_fine(self):
        self.assertEqual(plan(MONEY, {"attempts": None, "progress": "x"}), ["m1", "m2", "m3"])

    def test_watched_lesson_is_excluded_and_satisfies_prerequisite(self):
        self.assertEqual(plan(MONEY, {"progress": watched("m1", 280)}), ["m2", "m3"])

    def test_partial_watch_stays_in_plan(self):
        self.assertEqual(plan(MONEY, {"progress": watched("m1", 200)}), ["m1", "m2", "m3"])

    def test_seek_to_end_is_not_watching(self):
        state = {"progress": {"m1": {"seconds": 20, "position": 299}},
                 "activity": [{"lesson": "m1", "type": "seek", "value": 299}] * 50}
        self.assertEqual(plan(MONEY, state)[0], "m1")

    def test_help_and_replays_do_not_count_as_knowledge(self):
        state = {"activity": [{"lesson": "m1", "type": t, "value": 1}
                              for t in ("help", "explain", "replay", "transcript", "pause")] * 10}
        self.assertEqual(plan(MONEY, state), ["m1", "m2", "m3"])

    def test_diagnostic_correct_skips_the_lesson(self):
        state = {"attempts": [{"skill": "budgeting", "correct": True, "kind": "diagnostic", "lesson": "m1"}]}
        self.assertEqual(plan(MONEY, state), ["m2", "m3"])

    def test_practice_correct_routes_but_does_not_skip(self):
        # Open-book practice supports the route to m3 but m2 itself stays.
        state = {"progress": watched("m1", 300),
                 "attempts": [{"skill": "saving", "correct": True, "kind": "practice", "lesson": "m2"}]}
        self.assertEqual(plan(MONEY, state), ["m2", "m3"])
        only_m3 = course("x", [MONEY["lessons"][2]])
        self.assertEqual(plan(only_m3, state), ["m3"])
        self.assertEqual(plan(only_m3, {}), [])

    def test_latest_incorrect_overrides_watched(self):
        state = {"progress": {**watched("m1", 300), **watched("m2", 200)},
                 "attempts": [{"skill": "saving", "correct": False, "kind": "independent", "lesson": "m2"}]}
        self.assertEqual(plan(MONEY, state), ["m2", "m3"])

    def test_conflicting_attempts_latest_wins(self):
        state = {"attempts": [
            {"skill": "budgeting", "correct": True, "kind": "diagnostic", "lesson": "m1"},
            {"skill": "budgeting", "correct": False, "kind": "practice", "lesson": "m1"},
        ]}
        self.assertEqual(plan(MONEY, state), ["m1", "m2", "m3"])
        state["attempts"].append({"skill": "budgeting", "correct": True, "kind": "independent", "lesson": "m1"})
        self.assertEqual(plan(MONEY, state), ["m2", "m3"])

    def test_budget_never_exceeded_and_partial_watch_charged_in_full(self):
        state = {"progress": watched("m1", 250)}  # 83%: still due, costs 300
        for budget in (0, 100, 299, 300, 499, 500, 899, 900):
            chosen = plan(MONEY, state, budget=budget)
            cost = sum(l["duration"] for l in MONEY["lessons"] if l["id"] in chosen)
            self.assertLessEqual(cost, budget)
        self.assertEqual(plan(MONEY, state, budget=299), [])
        self.assertEqual(plan(MONEY, state, budget=500), ["m1", "m2"])

    def test_dependent_blocked_when_prerequisite_left_out(self):
        # 400s fits m1 (300s); m2 no longer fits, so m3 must not appear.
        self.assertEqual(plan(MONEY, {}, budget=400), ["m1"])
        only_m3 = course("x", [MONEY["lessons"][2]])
        self.assertEqual(plan(only_m3, {}, budget=400), [])

    def test_budget_fills_with_later_ready_lesson(self):
        c = course("c", [lesson("a", "x", duration=500), lesson("b", "y", duration=100)])
        self.assertEqual(plan(c, {}, budget=200), ["b"])

    def test_unknown_prerequisite_blocks(self):
        c = course("c", [lesson("a", "x", ["never-taught"]), lesson("b", "y")])
        self.assertEqual(plan(c, {}), ["b"])

    def test_prerequisite_met_by_evidence_from_another_course(self):
        c = course("c", [lesson("a", "investing", ["budgeting"])])
        self.assertEqual(plan(c, {}), [])
        verified = {"attempts": [{"skill": "budgeting", "correct": True, "kind": "independent", "lesson": "m1"}]}
        self.assertEqual(plan(c, verified), ["a"])
        seen = {"progress": watched("m1", 300)}
        self.assertEqual(plan(c, seen), [])            # catalog unknown: cannot tell
        self.assertEqual(plan(c, seen, catalog=[MONEY, c]), ["a"])

    def test_out_of_order_prerequisite_is_reordered(self):
        c = course("c", [lesson("b", "y", ["x"]), lesson("a", "x")])
        self.assertEqual(plan(c, {}), ["a", "b"])

    def test_unavailable_lessons_are_not_suggested(self):
        c = course("c", [lesson("a", "x"), {**lesson("b", "y"), "available": False}])
        self.assertEqual(plan(c, {}), ["a"])

    def test_short_session_reserves_time_for_a_gap_and_its_foundation(self):
        c = course("c", [lesson("a", "x"), lesson("b", "y"), lesson("c", "z", ["y"])])
        s = {"attempts": [{"skill": "z", "kind": "practice", "correct": False}]}
        self.assertEqual(plan(c, s, budget=200), ["b", "c"])
        self.assertEqual(plan(c, s, budget=100), ["b"])
        self.assertEqual(plan(c, s), ["a", "b", "c"])


# Catalog for course suggestions.
STATS = course("stats", [lesson("s1", "statistics", title="Basic statistics")], title="Statistics")
ML = course("ml", [lesson("ml1", "ml-models", ["statistics"], title="Machine learning models")],
            title="Machine Learning")
COOK = course("cook", [lesson("k1", "cooking", title="Home cooking")], title="Cooking")
TAX = course("tax", [lesson("t1", "tax-filing", ["budgeting"], title="Filing tax")], title="Tax")
CATALOG = [MONEY, STATS, ML, COOK, TAX]


class RecommendTests(unittest.TestCase):
    def test_excludes_enrolled_and_respects_k(self):
        out = recommend(CATALOG, {"enrolled": ["money", "cook"]}, k=2)
        self.assertEqual(out, ["stats"])  # no filler the learner cannot begin
        self.assertEqual(len(recommend(CATALOG, {}, k=2)), 2)
        self.assertNotIn("money", out)
        self.assertNotIn("cook", out)
        self.assertEqual(recommend(CATALOG, {}, k=0), [])

    def test_ready_interest_course_first(self):
        self.assertEqual(recommend(CATALOG, {"interests": ["cooking"]}, k=1), ["cook"])

    def test_stepping_stone_before_blocked_interest(self):
        out = recommend(CATALOG, {"interests": ["ml-models"]}, k=3)
        self.assertEqual(out[0], "stats")
        self.assertNotIn("ml", out)
        self.assertEqual(set(out), {"stats", "money", "cook"})

    def test_interest_course_first_once_ready(self):
        state = {"interests": ["ml-models"], "enrolled": ["stats"],
                 "attempts": [{"skill": "statistics", "correct": True, "kind": "independent", "lesson": "s1"}]}
        self.assertEqual(recommend(CATALOG, state, k=1), ["ml"])

    def test_skill_transfer_from_finished_course(self):
        state = {"enrolled": ["money"], "progress": {**watched("m1", 300), **watched("m2", 200), **watched("m3", 400)}}
        self.assertEqual(recommend(CATALOG, state, k=1), ["tax"])

    def test_mastered_course_is_not_suggested(self):
        state = {"attempts": [{"skill": "cooking", "correct": True, "kind": "diagnostic", "lesson": "k1"}]}
        self.assertNotIn("cook", recommend(CATALOG, state, k=5))

    def test_watching_alone_is_not_mastery(self):
        state = {"progress": watched("k1", 100)}
        self.assertIn("cook", recommend(CATALOG, state, k=5))

    def test_cold_start_prefers_foundations_over_list_order(self):
        # Statistics unlocks ML; budgeting unlocks tax. Cooking unlocks nothing.
        catalog = [COOK, ML, TAX, STATS, MONEY]
        out = recommend(catalog, {}, k=5)
        self.assertLess(out.index("stats"), out.index("cook"))
        self.assertLess(out.index("money"), out.index("cook"))
        self.assertNotIn("ml", out)
        self.assertNotIn("tax", out)

    def test_activity_spam_only_breaks_ties(self):
        spam = [{"lesson": "k1", "type": "help", "value": 1}] * 500
        out = recommend(CATALOG, {"interests": ["ml-models"], "activity": spam}, k=2)
        self.assertEqual(out, recommend(CATALOG, {"interests": ["ml-models"], "activity": spam[:1]}, k=2))
        self.assertEqual(out[0], "stats")
        self.assertNotIn("ml", out)

    def test_completed_intro_does_not_hide_a_blocked_course(self):
        c = course("x", [lesson("i", "intro"), lesson("q", "advanced", ["missing"])])
        self.assertEqual(recommend([c], {}), ["x"])
        s = {"attempts": [{"skill":"intro", "kind":"diagnostic", "correct":True}]}
        self.assertEqual(recommend([c], s), [])
        self.assertEqual(plan(c, s), [])

    def test_known_schedule_can_break_a_tie_but_a_goal_matters_more(self):
        a = course("a", [lesson("a1", "alpha")])
        b = course("b", [lesson("b1", "beta")], newly_available=True)
        self.assertEqual(recommend([a, b], {}), ["b", "a"])
        self.assertEqual(recommend([a, b], {"interests":["alpha"]}), ["a", "b"])

    def test_related_history_is_a_reason_to_recommend_a_new_course(self):
        a = course("a", [lesson("a1", "alpha")])
        b = course("b", [lesson("b1", "beta")])
        c = course("c", [lesson("c1", "beta")])
        self.assertEqual(recommend([a,b,c], {"enrolled":["c"]}), ["b", "a"])

    def test_previously_chosen_time_limit_breaks_ties_without_hiding_courses(self):
        long = course("long", [lesson("long1","alpha",duration=900)])
        short = course("short", [lesson("short1","beta",duration=100)])
        cat = [long,short]
        self.assertEqual(recommend(cat, {}), ["long","short"])
        state = {"routes":{"first":{"budget":180}}}
        self.assertEqual(recommend(cat, state), ["short","long"])
        self.assertEqual(recommend(cat, {**state,"interests":["alpha"]}), ["long","short"])

    def test_recent_activity_breaks_a_tie(self):
        a = course("a", [lesson("a1", "alpha")])
        b = course("b", [lesson("b1", "beta")])
        self.assertEqual(recommend([a, b], {}, k=2), ["a", "b"])
        state = {"activity": [{"lesson": "b1", "type": "explain", "value": 1}]}
        self.assertEqual(recommend([a, b], state, k=2), ["b", "a"])

    def test_semantic_vectors_are_optional_and_used(self):
        a = course("a", [lesson("a1", "alpha")], vector=[1.0, 0.0])
        b = course("b", [lesson("b1", "beta")], vector=[0.0, 1.0])
        state = {"interests": ["gamma"], "skill_vectors": {"gamma": [0.1, 0.9]}}
        self.assertEqual(recommend([a, b], state, k=1), ["b"])
        self.assertEqual(recommend([a, b], {"interests": ["gamma"]}, k=2), ["a", "b"])
        bad = {"interests": ["gamma"], "skill_vectors": {"gamma": [1.0, 0.0, 0.0]}}
        self.assertEqual(len(recommend([a, b], bad, k=2)), 2)

    def test_deterministic(self):
        state = {"interests": ["tax-filing", "cooking"]}
        self.assertEqual(recommend(CATALOG, state, k=5), recommend(CATALOG, state, k=5))


class ReasonTests(unittest.TestCase):
    SLUG = re.compile(r"\b[a-z]+[-_][a-z]+\b")

    def check(self, text):
        self.assertIsInstance(text, str)
        self.assertTrue(0 < len(text) <= 160, text)
        self.assertNotRegex(text, r"\d")
        self.assertIsNone(self.SLUG.search(text), text)

    def test_interest_reason_uses_readable_names(self):
        text = reason(ML, {"interests": ["ml-models"]}, catalog=CATALOG)
        self.check(text)
        self.assertIn("Machine learning models", text)
        self.assertIn("Basic statistics", text)

    def test_bridge_reason_names_target(self):
        text = reason(STATS, {"interests": ["ml-models"]}, catalog=CATALOG)
        self.check(text)
        self.assertIn("Machine Learning", text)

    def test_transfer_reason_does_not_overclaim_from_watching(self):
        seen = {"progress": watched("m1", 300)}
        text = reason(TAX, seen, catalog=CATALOG)
        self.check(text)
        self.assertIn("covered", text)
        self.assertNotIn("know", text)
        shown = {"attempts": [{"skill": "budgeting", "correct": True, "kind": "independent", "lesson": "m1"}]}
        self.assertIn("shown", reason(TAX, shown, catalog=CATALOG))

    def test_slug_without_lesson_title_is_humanised(self):
        c = course("c", [lesson("c1", "data-cleaning", ["spread-sheets"], title="")])
        c["lessons"][0].pop("title")
        text = reason(c, {})
        self.check(text)
        self.assertIn("Spread sheets", text)

    def test_cold_start_and_gap_reasons(self):
        self.check(reason(COOK, {}))
        gap = {"attempts": [{"skill": "cooking", "correct": False, "kind": "practice", "lesson": "k1"}]}
        text = reason(COOK, gap)
        self.check(text)
        self.assertIn("Home cooking", text)


if __name__ == "__main__":
    unittest.main()
