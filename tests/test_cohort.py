"""Cohort signals in the course ranker: what they may and may not change."""
import copy
import json
import unittest

from learning import cohort, learner, routing


def course(cid, *subjects, requires=(), duration=30, available=True, **signals):
    lesson = dict(id=cid + "-1", skill=cid, requires=list(requires), duration=duration)
    out = dict(id=cid, title=cid.title(), skills=list(subjects) or [cid], lessons=[lesson],
               available=available)
    if signals:
        out["signals"] = dict(signals)
    return out


def crowd(catalog, **counts):
    """Copy a catalogue and attach (learners, recent, related) by course id."""
    out = copy.deepcopy(catalog)
    for c in out:
        n, r, related = counts.get(c["id"], (0, 0, []))
        c["signals"] = dict(learners=n, recent_learners=r, planned_week=None, related=related)
    return out


class WithoutSignals(unittest.TestCase):
    def test_simulated_learners_get_the_same_ranking_and_reason(self):
        from evals.recs import splits
        _, world, learners, _ = splits.load_split("test")
        for person in learners:
            state = person["state"]
            for k in (1, 3, 50):
                self.assertEqual(cohort.recommend(world.catalog, state, k),
                                 routing.recommend(world.catalog, state, k))
            for c in world.catalog[:4]:
                self.assertEqual(cohort.reason(c, state, catalog=world.catalog),
                                 routing.reason(c, state, catalog=world.catalog))

    def test_empty_or_malformed_signals_count_as_none(self):
        catalog = [course("lens", "photography"), course("clouds", "weather"), course("maps", "data")]
        state = dict(interests=["weather"])
        expected = routing.recommend(catalog, state)
        for junk in ({}, None, "many", [], {"learners": "12"}, {"learners": -4},
                     {"recent_learners": float("nan")}, {"learners": True}, {"related": "lens"}):
            odd = [dict(c, signals=junk) for c in catalog]
            self.assertFalse(cohort.has_signals(odd))
            self.assertEqual(cohort.recommend(odd, state), expected)
        self.assertEqual(cohort.recommend(None, None), [])
        self.assertEqual(cohort.recommend(catalog, state, 0), [])
        self.assertEqual(cohort.recommend(catalog, state, "x"), expected)

    def test_the_dashboard_uses_this_entry_point(self):
        self.assertIs(learner.recommend, cohort.recommend)
        self.assertIs(learner.reason, cohort.reason)
        self.assertIs(learner.plan, routing.plan)
        self.assertFalse(cohort.has_signals(learner.CATALOG))


class WithSignals(unittest.TestCase):
    def setUp(self):
        self.catalog = [course("lens", "photography"), course("zoom", "photography"),
                        course("clouds", "weather"), course("wind", "weather"), course("maps", "data")]

    def test_a_sharp_cohort_view_can_lead_and_a_flat_one_changes_nothing(self):
        state = {}
        plain = routing.recommend(self.catalog, state)
        flat = crowd(self.catalog, **{c["id"]: (40, 8, []) for c in self.catalog})
        self.assertEqual(cohort.recommend(flat, state), plain)
        sharp = crowd(self.catalog, **{c["id"]: (40, 1, []) for c in self.catalog} | {"maps": (60, 55, [])})
        self.assertEqual(cohort.recommend(sharp, state)[0], "maps")
        self.assertEqual(cohort.recommend(sharp, state, 1), ["maps"])

    def test_a_stated_interest_still_beats_mild_popularity(self):
        state = dict(interests=["weather"])
        mild = crowd(self.catalog, **{c["id"]: (30, 6, []) for c in self.catalog} | {"maps": (40, 12, [])})
        self.assertEqual(set(cohort.recommend(mild, state, 2)), {"clouds", "wind"})

    def test_signals_never_widen_the_pool(self):
        closed = course("closed", "weather")
        closed["lessons"][0]["available"] = False
        catalog = [course("retired", "weather", available=False), closed,
                   course("empty", "weather", duration=0), course("joined", "weather"),
                   course("hidden", "weather"), course("known", "weather"),
                   course("rain", "weather", requires=["clouds"]), course("maps", "data")]
        state = dict(interests=["weather"], enrolled=["joined"], hidden=["hidden"],
                     attempts=[dict(skill="known", kind="diagnostic", correct=True)])
        loud = crowd(catalog, **{c["id"]: (900, 800, ["joined"]) for c in catalog} | {"maps": (1, 0, [])})
        self.assertEqual(cohort.recommend(loud, state, 20), ["maps"])
        self.assertEqual(cohort.recommend(loud, dict(state, hidden=["hidden", "maps"])), [])
        self.assertEqual(cohort.reason(catalog[4], state, catalog=loud), "")

    def test_a_failed_check_still_reopens_the_foundation(self):
        catalog = [course("speed", "physics"), course("flying", "flight", requires=["speed"])]
        loud = crowd(catalog, flying=(500, 400, ["speed"]), speed=(500, 0, []))
        state = dict(progress={"speed-1": {"seconds": 27}},
                     attempts=[dict(skill="speed", kind="practice", correct=False)])
        self.assertEqual(cohort.recommend(loud, state), ["speed"])
        self.assertEqual(cohort.plan(catalog[1], state, catalog=loud), [])

    def test_recent_study_points_at_courses_the_same_learners_opened(self):
        base = {c["id"]: (50, 10, []) for c in self.catalog}
        linked = crowd(self.catalog, **base | {"wind": (50, 10, ["lens"]), "maps": (50, 10, ["clouds"])})
        seen_lens = dict(enrolled=["lens"], activity=[dict(lesson="lens-1", type="watch")])
        seen_clouds = dict(enrolled=["clouds"], activity=[dict(lesson="clouds-1", type="watch")])
        self.assertEqual(cohort.recommend(linked, seen_lens)[0], "wind")
        self.assertEqual(cohort.recommend(linked, seen_clouds)[0], "maps")

    def test_seeking_pausing_and_speed_add_nothing(self):
        base = {c["id"]: (50, 10, []) for c in self.catalog}
        linked = crowd(self.catalog, **base | {"wind": (50, 10, ["lens"]), "maps": (50, 10, ["clouds"])})
        watch = dict(lesson="lens-1", type="watch")
        state = dict(enrolled=["lens", "clouds"], activity=[dict(lesson="clouds-1", type="watch"), watch])
        expected = cohort.recommend(linked, state)
        noise = [dict(lesson="clouds-1", type=t, value=29.) for t in ("seek", "pause", "speed")] * 200
        self.assertEqual(cohort.recommend(linked, dict(state, activity=state["activity"] + noise)), expected)
        self.assertEqual(cohort.recommend(linked, dict(state, activity=[watch] * 300 + state["activity"])),
                         expected)

    def test_opting_out_of_activity_drops_it_from_the_cohort_view_too(self):
        catalog = [course("alpha"), course("beta"), course("gamma"), course("delta")]
        linked = crowd(catalog, alpha=(50, 10, []), beta=(50, 10, []),
                       gamma=(50, 10, ["alpha"]), delta=(50, 10, ["beta"]))
        state = dict(enrolled=["alpha", "beta"], activity=[dict(lesson="alpha-1", type="watch")])
        # Without activity the latest enrolment (beta) is the nearest anchor.
        without = cohort.recommend(linked, dict(state, activity=[]))
        self.assertEqual(without, ["delta", "gamma"])
        self.assertEqual(cohort.recommend(linked, state), ["gamma", "delta"])
        self.assertEqual(cohort.recommend(linked, dict(state, signals=False)), without)

    def test_a_launch_with_no_record_is_not_treated_as_unpopular(self):
        catalog = copy.deepcopy(self.catalog)
        for c in catalog:
            c["newly_available"] = c["id"] in ("zoom", "wind", "maps")
        plain = routing.recommend(catalog, {})
        # Old courses carry large counts. The three launches have none yet.
        counted = crowd(catalog, lens=(5000, 3000, []), clouds=(4000, 10, []))
        self.assertEqual(cohort.recommend(counted, {}), plain)
        pool, rows = cohort.rows(counted, {})
        self.assertEqual({cid for cid, r in rows.items() if not r["known"]}, {"zoom", "wind", "maps"})

    def test_inputs_are_left_alone_and_the_answer_repeats(self):
        loud = crowd(self.catalog, maps=(60, 55, ["lens"]), wind=(20, 3, ["lens"]))
        state = dict(interests=["weather"], enrolled=["lens"], activity=[dict(lesson="lens-1", type="watch")])
        before = json.dumps([loud, state], sort_keys=True)
        first = cohort.recommend(loud, state)
        self.assertEqual(first, cohort.recommend(loud, state))
        self.assertEqual(len(first), len(set(first)))
        self.assertEqual(json.dumps([loud, state], sort_keys=True), before)

    def test_trust_zero_gives_back_the_existing_scores(self):
        loud = crowd(self.catalog, maps=(60, 55, ["lens"]), wind=(20, 3, ["lens"]))
        state = dict(interests=["weather"], enrolled=["lens"])
        pool, rows = cohort.rows(loud, state)
        for cid, (score, share) in cohort.blend(pool, rows, trust=0.).items():
            self.assertAlmostEqual(score, pool[cid][0], places=9)
            self.assertEqual(share, 0.)


class CohortReasons(unittest.TestCase):
    def setUp(self):
        self.catalog = [course("lens", "photography"), course("clouds", "weather"),
                        course("wind", "weather"), course("maps", "data")]

    def test_a_cohort_pick_states_a_count_the_learner_can_check(self):
        sharp = crowd(self.catalog, **{c["id"]: (40, 1, []) for c in self.catalog} | {"maps": (60, 55, [])})
        self.assertEqual(cohort.recommend(sharp, {})[0], "maps")
        self.assertEqual(cohort.reason(sharp[3], {}, catalog=sharp), "55 other learners opened this recently.")
        one = crowd(self.catalog, **{c["id"]: (40, 0, []) for c in self.catalog} | {"maps": (1, 1, [])})
        if cohort.blend(*cohort.rows(one, {}))["maps"][1] > .5:
            self.assertEqual(cohort.reason(one[3], {}, catalog=one), "1 other learner opened this recently.")

    def test_a_related_pick_names_the_course_it_follows(self):
        base = {c["id"]: (50, 10, []) for c in self.catalog}
        linked = crowd(self.catalog, **base | {"wind": (50, 10, ["lens"])})
        state = dict(enrolled=["lens"], activity=[dict(lesson="lens-1", type="watch")])
        self.assertEqual(cohort.recommend(linked, state)[0], "wind")
        self.assertEqual(cohort.reason(linked[2], state, catalog=linked),
                         "Often opened by learners who also opened Lens.")

    def test_a_personal_pick_keeps_its_usual_reason(self):
        mild = crowd(self.catalog, **{c["id"]: (30, 6, []) for c in self.catalog})
        state = dict(interests=["weather"])
        usual = routing.reason(self.catalog[1], state, catalog=self.catalog)
        self.assertIn("interest", usual)
        self.assertEqual(cohort.reason(mild[1], state, catalog=mild), usual)

    def test_reasons_carry_no_score_or_identifier(self):
        sharp = crowd(self.catalog, **{c["id"]: (40, 1, ["lens"]) for c in self.catalog} | {"maps": (60, 55, [])})
        for state in ({}, dict(enrolled=["lens"], activity=[dict(lesson="lens-1", type="watch")])):
            for c in sharp:
                text = cohort.reason(c, state, catalog=sharp)
                self.assertLessEqual(len(text), 240)
                self.assertNotRegex(text, r"\d\.\d|%|score|rating")


if __name__ == "__main__":
    unittest.main()
