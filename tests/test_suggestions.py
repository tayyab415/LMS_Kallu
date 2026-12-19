"""Course suggestions as ranked and as shown on the learner dashboard."""
import unittest
from copy import deepcopy

from learning import learner, routing as suggestions


def course(cid, *subjects, requires=(), duration=30, available=True):
    """One lesson teaches the named skill. The broader subjects are tags."""
    lesson = dict(id=cid + "-1", skill=cid, requires=list(requires), duration=duration)
    return dict(id=cid, title=cid.title(), skills=list(subjects), lessons=[lesson],
                available=available)


def cards(data):
    view = learner.dashboard(data, now=0)
    reasons = {c["id"]: c["reason"] for c in view["courses"] if c["reason"]}
    return view["picks"], reasons


def paired_courses():
    """One introduction and one follow-up in each of two subjects."""
    return [course("gear", "photography"), course("wind", "weather"),
            course("lens", "photography"), course("clouds", "weather")]


class CourseSuggestions(unittest.TestCase):
    def test_second_slot_can_cover_a_second_interest(self):
        catalog = [course("lens", "photography"), course("zoom", "photography"),
                   course("clouds", "weather")]
        for interests in (["photography", "weather"], ["weather", "photography"]):
            state = dict(interests=interests)
            picks = suggestions.recommend(catalog, state)
            tags = {c["skills"][0] for c in catalog if c["id"] in picks[:2]}
            self.assertEqual(tags, set(interests))
            self.assertEqual(suggestions.recommend(catalog, state, 2), picks[:2])
            self.assertEqual(suggestions.recommend(catalog, state, 0), [])

    def test_history_breaks_a_tie_and_a_new_goal_can_reverse_it(self):
        catalog = paired_courses()
        gear = dict(lesson="gear-1", type="watch")
        wind = dict(lesson="wind-1", type="watch")
        state = dict(enrolled=["gear", "wind"], activity=[gear, wind])
        self.assertEqual(suggestions.recommend(catalog, state), ["clouds", "lens"])
        self.assertEqual(suggestions.recommend(catalog, dict(state, activity=[wind, gear])),
                         ["lens", "clouds"])
        changed = dict(state, interests=["photography"])
        self.assertEqual(suggestions.recommend(catalog, changed), ["lens", "clouds"])
        noise = [dict(lesson="gear-1", type=t) for t in ("pause", "seek", "speed")]
        noisy = dict(state, activity=[gear] * 500 + [wind] + noise * 100)
        self.assertEqual(suggestions.recommend(catalog, noisy), ["clouds", "lens"])

    def test_opt_out_ignores_stale_events_in_both_ranking_steps(self):
        catalog = paired_courses()
        state = dict(enrolled=["wind", "gear"], activity=[dict(lesson="wind-1", type="help")])
        baseline = suggestions.recommend(catalog, dict(state, activity=[]))
        self.assertNotEqual(suggestions.recommend(catalog, state), baseline)
        self.assertEqual(suggestions.recommend(catalog, dict(state, signals=False)), baseline)

    def test_ineligible_courses_never_fill_spare_slots(self):
        closed = course("closed", "weather")
        closed["lessons"][0]["available"] = False
        catalog = [course("retired", "weather", available=False), closed,
                   course("empty", "weather", duration=0), course("joined", "weather"),
                   course("hidden", "weather"), course("known", "weather"),
                   course("rain", "weather", requires=["clouds"]), course("maps", "data")]
        state = dict(interests=["weather"], enrolled=["joined"], hidden=["hidden"],
                     attempts=[dict(skill="known", kind="diagnostic", correct=True)])
        self.assertEqual(suggestions.recommend(catalog, state, 20), ["maps"])
        self.assertEqual(suggestions.recommend(catalog, dict(state, hidden=["hidden", "maps"])), [])

    def test_a_previous_budget_breaks_a_tie_without_banning_long_courses(self):
        catalog = [course("tour", "art", duration=60), course("wind", "weather", duration=20),
                   course("past", "geography")]
        state = dict(enrolled=["past"], routes={"past": {"budget": 20}})
        self.assertEqual(suggestions.recommend(catalog, state), ["wind", "tour"])
        self.assertEqual(suggestions.recommend(catalog, dict(state, interests=["art"])),
                         ["tour", "wind"])
        self.assertEqual(suggestions.plan(catalog[0], state, 59), [])
        self.assertEqual(suggestions.plan(catalog[0], state, 60), ["tour-1"])

    def test_failed_check_overrides_coverage_and_reopens_the_foundation(self):
        basics = course("speed", "physics")
        flying = course("flying", "flight", requires=["speed"])
        catalog = [basics, flying]
        state = dict(progress={"speed-1": {"seconds": 27}}, attempts=[])
        self.assertIn("flying", suggestions.recommend(catalog, state))
        self.assertIn("already covered", suggestions.reason(flying, state, catalog=catalog))
        state["attempts"].append(dict(skill="speed", kind="practice", correct=False))
        self.assertEqual(suggestions.recommend(catalog, state), ["speed"])
        self.assertEqual(suggestions.plan(flying, state, catalog=catalog), [])
        state["attempts"].append(dict(skill="speed", kind="diagnostic", correct=True))
        self.assertEqual(suggestions.recommend(catalog, state), ["flying"])
        self.assertIn("shown you know", suggestions.reason(flying, state, catalog=catalog))

    def test_open_book_success_unlocks_a_course_without_proving_mastery(self):
        basics = course("speed", "physics")
        flying = course("flying", "flight", requires=["speed"])
        catalog = [basics, flying]
        for kind in ("practice", "later"):
            with self.subTest(kind=kind):
                state = dict(attempts=[dict(skill="speed", kind=kind, correct=True)])
                self.assertCountEqual(suggestions.recommend(catalog, state), ["speed", "flying"])
                self.assertEqual(suggestions.plan(basics, state), ["speed-1"])
                self.assertNotIn("shown you know", suggestions.reason(flying, state, catalog=catalog))


class SuggestionReasons(unittest.TestCase):
    def setUp(self):
        self.basics = course("circuits", "physics")
        self.survey = course("safety", "circuits")
        self.goal = course("repair", "electronics", requires=["circuits"])
        self.catalog = [self.basics, self.goal]
        self.state = dict(interests=["electronics"])

    def test_a_recommended_prerequisite_really_unlocks_the_named_goal(self):
        self.assertEqual(suggestions.recommend(self.catalog, self.state), ["circuits"])
        self.assertIn("Repair", suggestions.reason(self.basics, self.state, catalog=self.catalog))
        self.state["progress"] = {"circuits-1": {"seconds": 30}}
        self.assertEqual(suggestions.plan(self.goal, self.state, catalog=self.catalog), ["repair-1"])
        self.assertEqual(suggestions.recommend(self.catalog, self.state, 1), ["repair"])

    def test_watching_a_survey_does_not_earn_credit_for_its_subject_tags(self):
        catalog = [self.survey, *self.catalog]
        after = dict(self.state, progress={"safety-1": {"seconds": 30}})
        self.assertEqual(suggestions.plan(self.goal, after, catalog=catalog), [])

    def test_a_subject_tag_alone_cannot_promise_to_unlock_repair(self):
        catalog = [self.survey, *self.catalog]
        self.assertNotIn("Repair", suggestions.reason(self.survey, self.state, catalog=catalog))

    def test_no_prerequisite_pitch_for_a_withdrawn_course(self):
        self.goal["available"] = False
        self.assertNotIn("Repair", suggestions.reason(self.basics, self.state, catalog=self.catalog))

    def test_no_prerequisite_pitch_for_a_hidden_course(self):
        # Repair was accessible when hidden. A later miss restores the prerequisite.
        self.state["attempts"] = [dict(skill="circuits", kind="practice", correct=ok)
                                  for ok in (True, False)]
        self.state["hidden"] = ["repair"]
        self.assertNotIn("Repair", suggestions.reason(self.basics, self.state, catalog=self.catalog))


class RetiredLesson(unittest.TestCase):
    def setUp(self):
        self.garden = course("gardening", "plants")
        self.catalog = [self.garden, course("fieldwork", "weather", "science")]
        self.state = dict(interests=["weather"])
        self.old = dict(id="old", skill="weather", duration=30, available=False)

    def test_a_retired_lesson_cannot_outrank_a_live_interest_match(self):
        before = suggestions.recommend(self.catalog, self.state)
        self.garden["lessons"].append(self.old)
        self.assertEqual(suggestions.recommend(self.catalog, self.state), before)

    def test_no_interest_claim_based_only_on_a_retired_lesson(self):
        self.garden["lessons"].append(self.old)
        reason = suggestions.reason(self.garden, self.state, catalog=self.catalog)
        self.assertNotIn("weather", reason.lower())


class DashboardSuggestions(unittest.TestCase):
    def setUp(self):
        self.data = learner.new_record(sample=False)
        for cid in ("data", "sky"):
            c = learner.COURSES[cid]
            learner.set_path(self.data, c, 30, {})
            learner.save_view(self.data, c["lessons"][0], 5, [[0, 5]])

    def test_editing_interests_changes_the_cards_and_removes_old_reasons(self):
        before = deepcopy(self.data)
        original = cards(self.data)
        for interest in ("weather", "photography", "weather"):
            learner.set_preferences(self.data, {"interests": [interest]})
            picks, reasons = cards(self.data)
            self.assertEqual(set(reasons), set(picks))
            self.assertIn(interest, learner.COURSES[picks[0]]["skills"])
            self.assertIn(interest, reasons[picks[0]].lower())
        learner.set_preferences(self.data, {"interests": []})
        self.assertEqual(self.data, before)
        self.assertEqual(cards(self.data), original)

    def test_one_short_visit_leaves_room_for_each_available_stated_interest(self):
        for visited in learner.CATALOG:
            data = learner.new_record(sample=False)
            learner.set_path(data, visited, None, {})
            learner.save_view(data, visited["lessons"][0], 5, [[0, 5]])
            others = [c for c in learner.CATALOG if c["id"] != visited["id"]]
            for topic in sorted({tag for c in others for tag in c["skills"]}):
                with self.subTest(visited=visited["id"], interest=topic):
                    learner.set_preferences(data, {"interests": [topic]})
                    picks, reasons = cards(data)
                    matches = [c["id"] for c in others if topic in c["skills"] and c["id"] in picks]
                    self.assertTrue(matches, picks)
                    for cid in matches:
                        self.assertIn(topic, reasons[cid].lower())

    def test_opt_out_clears_activity_without_losing_answers_or_progress(self):
        learner.record_answer(self.data, learner.LESSONS["rotation"], False, "practice", topic=0)
        clean = deepcopy(self.data)
        clean["activity"] = []
        learner.set_preferences(self.data, dict(name="", interests=[], signals=False))
        learner.record_event(self.data, "baseline", "transcript", 2)
        learner.set_preferences(self.data, {"interests": []})
        self.assertEqual(self.data, dict(clean, signals=False))
        self.assertEqual(cards(self.data), cards(clean))
        learner.set_preferences(self.data, dict(name="", interests=[], signals=True))
        self.assertEqual(self.data, clean)

    def test_hiding_all_picks_and_undo_leave_the_lesson_plan_intact(self):
        before = cards(self.data)
        sky = learner.COURSES["sky"]
        original = learner.path(self.data, sky)
        eligible = set(learner.COURSES) - set(self.data["enrolled"])
        picks, _ = before
        for remaining in reversed(range(len(eligible))):
            learner.suggestion(self.data, picks[0], True)
            picks, reasons = cards(self.data)
            self.assertEqual(len(picks), min(3, remaining))
            self.assertFalse(set(picks).intersection(self.data["hidden"]))
            self.assertEqual(set(reasons), set(picks))
        self.assertEqual(cards(self.data), ([], {}))
        self.assertEqual(learner.path(self.data, sky), original)
        for cid in list(self.data["hidden"]):
            learner.suggestion(self.data, cid, False)
        self.assertEqual(cards(self.data), before)

    def test_recent_study_can_reverse_a_pick_without_altering_a_path(self):
        before, _ = cards(self.data)
        self.assertIn("light", learner.COURSES[before[0]]["skills"])
        plan = learner.path(self.data, learner.COURSES["sky"])
        learner.record_event(self.data, "baseline", "transcript", 3)
        self.assertEqual(cards(self.data)[0][0], "maps")
        learner.record_event(self.data, "rotation", "transcript", 3)
        self.assertIn("light", learner.COURSES[cards(self.data)[0][0]]["skills"])
        self.assertEqual(learner.path(self.data, learner.COURSES["sky"]), plan)

    def test_seek_spam_cannot_evict_real_study_from_suggestions(self):
        before = cards(self.data)
        for i in range(250):
            learner.record_event(self.data, "rotation", "seek", i % 2)
        self.assertEqual(cards(self.data), before)

    def test_a_miss_on_another_topic_reopens_a_passed_lesson_within_budget(self):
        sky = learner.COURSES["sky"]
        rotation = learner.LESSONS["rotation"]
        learner.set_path(self.data, sky, 30, {"rotation": rotation["diagnostic"]["answer"]})
        self.assertEqual(learner.path(self.data, sky)["path"], ["phases"])
        end = rotation["chapters"][0]["end"]
        learner.save_view(self.data, rotation, end, [[0, end]])
        learner.record_answer(self.data, rotation, False, "practice", topic=0)
        self.assertEqual(learner.path(self.data, sky)["path"], ["rotation"])
        learner.record_answer(self.data, rotation, True, "practice", topic=0, variant=1)
        self.assertEqual(learner.path(self.data, sky)["path"], ["phases"])

    def test_crossing_the_watch_threshold_spends_one_lesson_per_session(self):
        camera = learner.COURSES["camera"]
        learner.set_path(self.data, camera, 60, {})
        for seconds, remaining in [(23.399, 60), (23.401, 34), (23.401, 34)]:
            learner.save_view(self.data, learner.LESSONS["shutter"], seconds, [[0, seconds]])
            self.assertEqual(learner.path(self.data, camera)["remaining"], remaining)
        learner.set_path(self.data, camera, 60, {})
        route = learner.path(self.data, camera)
        self.assertEqual((route["remaining"], route["path"]), (60, ["aperture", "framing"]))

    def test_exactly_ninety_percent_unlocks_aperture_and_charges_shutter_once(self):
        camera = learner.COURSES["camera"]
        learner.set_path(self.data, camera, 60, {})
        learner.save_view(self.data, learner.LESSONS["shutter"], 23.4, [[0, 23.4]])
        route = learner.path(self.data, camera)
        self.assertEqual((route["remaining"], route["path"]), (34, ["aperture"]))
