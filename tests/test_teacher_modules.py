"""Private controls for both lecture series and the third, original module."""
import copy
import csv
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from evals.teachers.corpus import catalog, cases
from evals.teachers.plans import assess
from evals.teachers.verify import excerpt
from evals.observed_dates import observed
from evals.replay.data import ID_PREFIX, quarter_index
from learning import recommend, tutor


class ModuleTests(unittest.TestCase):
    def test_real_teacher_records(self):
        original, laplace, algebra = catalog()
        self.assertEqual([sum(l["duration"] for l in c["lessons"]) for c in (original,laplace,algebra)],
                         [158,5279,3340])
        self.assertEqual([sum(len(l["chapters"]) for l in c["lessons"]) for c in (original,laplace,algebra)],
                         [18,18,23])
        self.assertEqual(12,len({l["video_id"] for c in (laplace,algebra) for l in c["lessons"]}))
        for c in (laplace,algebra):
            self.assertTrue(c["playlist"].startswith("https://www.youtube.com/playlist?list="))
            for l in c["lessons"]:
                for i, ch in enumerate(l["chapters"]):
                    self.assertTrue(ch["visual"])
                    self.assertIsNone(tutor.source(l,ch["end"]-.001,i))
                    src=tutor.source(l,ch["end"],i)
                    self.assertEqual(set(src),{"title","text","visual"})
                    self.assertNotIn(ch["trap"],src.values())

    def test_split_is_by_lesson_and_early_controls_are_matched(self):
        groups = []
        for part in ("dev","final"):
            rows = list(cases(part))
            self.assertEqual(72,len(rows))
            groups.append({r["lesson"]["id"] for r in rows})
            for early, ready in zip(rows[::2],rows[1::2]):
                self.assertEqual(early["at"]+1, ready["at"])
                self.assertEqual(early["id"],ready["id"]+".early")
                self.assertEqual(early["expect"],"decline")
                self.assertEqual(ready["expect"],"answer")
        self.assertEqual([9,9],list(map(len,groups)))
        self.assertFalse(groups[0] & groups[1])

    def test_launch_controls_and_plans(self):
        for group in assess(recommend).values():
            self.assertEqual({"interests":12,"scenarios":270,"possible_reviews":36},group["counts"])
            self.assertFalse(group["issues"])

    def test_adversarial_routes_are_caught(self):
        def broken(course, state, budget, **kwargs):
            if state.get("activity"):
                return []
            return [l["id"] for l in reversed(course["lessons"])]
        stub = SimpleNamespace(plan=broken,recommend=lambda *a,**kw:["mock"])
        for label, group in assess(stub).items():
            flags=group["counts"]
            for key in ("plan_over_budget","plan_rewatch","seek_changed_plan","repeated_verified","false_credit"):
                self.assertGreater(flags[key],0)
            if label!="mock":
                self.assertGreater(flags["wrong_series"],0)
                self.assertGreater(flags["plan_prereq_unmet"],0)

    def test_damaged_and_straddling_captions_are_not_indexed(self):
        lines=[(1,4,"previous"),(3,4,"good"),(7,5,"broken"),(9,11,"future"),(5,10,"boundary")]
        self.assertEqual(excerpt(lines,dict(start=3,end=10)),["good","boundary"])

    def test_observed_only_uses_first_dated_event_and_preserves_the_catalogue(self):
        courses={ID_PREFIX+k:object() for k in ("a","b")}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"input.csv"
            p.write_text("userid_DI,course_id_DI,start_time_DI\ns,a,\ns,b,2015 Q3\ns,b,2015 Q2\nt,b,\n")
            data=observed(p,courses)
            self.assertIs(data.courses,courses)
            self.assertEqual(data.events,{"s":{ID_PREFIX+"b":quarter_index("2015 Q2")}})
