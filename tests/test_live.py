"""Live classes: simulated links, a real calendar file and the providers' attendance exports."""
from pathlib import Path
import tempfile
import unittest

from learning import live
from learning.learner import InputError
from learning.server import COOKIE, create_app
from tests.test_teacher import BANNED, keys

FIXTURES = Path(__file__).parent / "fixtures" / "attendance"


class Live(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = create_app(Path(tmp.name), finder=None, teacher_code="246810", clock=lambda: 1797700000)
        self.c = self.app.test_client()
        self.c.post("/api/teacher/enter", json={"code": "246810"})

    def post(self, route, status=200, **payload):
        r = self.c.post("/api/" + route, json=payload)
        self.assertEqual(status, r.status_code, (route, r.json))
        return r.json

    def session(self, provider="zoom", course="maps", **more):
        return self.post("teacher/sessions", **dict(dict(title="Contours; slopes, and summits", course=course,
                         start="2026-12-21T17:00", minutes=45, provider=provider), **more))

    def test_sessions_are_simulated_and_reach_enrolled_learners(self):
        shapes = dict(zoom=r"https://zoom\.example/j/\d{11}", meet=r"https://meet\.example/[a-z]{3}-[a-z]{4}-[a-z]{3}",
                      teams=r"https://teams\.example/l/meetup-join/[\w-]+")
        for provider, shape in shapes.items():
            s = self.session(provider)
            self.assertRegex(s["joinUrl"], shape + "$")
            self.assertIs(True, s["simulated"])
        weather = self.session("meet", "weather", start="2026-12-21T09:30:00")
        listed = self.c.get("/api/teacher/sessions").json["sessions"]
        self.assertEqual(weather["id"], listed[0]["id"])  # by start time
        self.assertEqual(("Reading maps", dict(present=0, roster=2, unmatched=0, rows=[])),
                         (listed[1]["courseTitle"], listed[1]["attendance"]))
        self.assertEqual(listed, self.c.get("/api/teacher/class").json["sessions"])
        for bad in (dict(provider="skype"), dict(course="none"), dict(minutes=2), dict(minutes="45"), dict(title=" "),
                    dict(start="tomorrow"), dict(start="2026-12-21T17:00+05:30"), dict(start=None)):
            self.assertEqual(400, self.c.post("/api/teacher/sessions", json=dict(
                dict(title="t", course="maps", start="2026-12-21T17:00", minutes=45, provider="zoom"), **bad)).status_code, bad)
        # Asha takes maps but not weather. Ravi takes both.
        state = self.c.get("/api/state").json
        self.assertEqual(3, len(state["sessions"]))
        self.assertEqual({"id", "title", "course", "start", "minutes", "provider", "joinUrl", "simulated",
                          "recordingLesson", "material", "ended"}, set(state["sessions"][0]))
        self.assertEqual(4, len(self.post("persona", id="ravi")["sessions"]))
        self.post("teacher/sessions/nope/recording", 400, lesson="contours")
        self.post(f"teacher/sessions/{s['id']}/recording", 400, lesson="not-a-lesson")
        self.assertEqual("contours", self.post(f"teacher/sessions/{s['id']}/recording", lesson="contours")["recordingLesson"])
        state = self.c.get("/api/state").json
        self.assertEqual("contours", next(x for x in state["sessions"] if x["id"] == s["id"])["recordingLesson"])
        self.assertFalse(BANNED & keys(state))
        fresh = self.post("reset", confirm=True)
        self.assertEqual([], fresh["sessions"])

    def test_invite_is_a_valid_calendar(self):
        s = self.session(title="Contours; slopes, and summits — a long title that has to be folded over lines नमस्ते")
        r = self.c.get(f"/api/teacher/sessions/{s['id']}/invite.ics")
        self.assertEqual((200, "text/calendar"), (r.status_code, r.mimetype))
        self.assertIn("attachment", r.headers["Content-Disposition"])
        self.assertTrue(r.data.endswith(b"\r\n") and b"\n" not in r.data.replace(b"\r\n", b""))
        physical = r.data.split(b"\r\n")[:-1]
        self.assertTrue(all(len(line) <= 75 for line in physical))
        lines = r.data.replace(b"\r\n ", b"").decode().split("\r\n")[:-1]
        self.assertEqual(["BEGIN:VCALENDAR", "VERSION:2.0"], lines[:2])
        self.assertEqual(["END:VEVENT", "END:VCALENDAR"], lines[-2:])
        self.assertEqual(1, lines.count("BEGIN:VEVENT"))
        props = dict(line.split(":", 1) for line in lines[lines.index("BEGIN:VEVENT") + 1:-2])
        self.assertTrue(lines[2].startswith("PRODID:"))
        self.assertEqual({"UID", "DTSTAMP", "DTSTART", "DTEND", "SUMMARY", "DESCRIPTION", "LOCATION"}, set(props))
        self.assertEqual(("20261221T170000", "20261221T174500"), (props["DTSTART"], props["DTEND"]))
        self.assertRegex(props["DTSTAMP"], r"^\d{8}T\d{6}Z$")
        self.assertEqual(s["joinUrl"], props["LOCATION"])
        self.assertIn(s["joinUrl"], props["DESCRIPTION"])
        self.assertIn("simulated", props["DESCRIPTION"])
        self.assertTrue(props["SUMMARY"].startswith("Contours\\; slopes\\, and summits"))
        self.assertTrue(props["SUMMARY"].endswith("नमस्ते"))
        self.assertEqual(400, self.c.get("/api/teacher/sessions/nope/invite.ics").status_code)

    def test_each_provider_export_matches_the_roster(self):
        expected = dict(
            zoom=([("Asha Verma", "asha", 42, "12/21/2026 05:01:03 PM", "12/21/2026 05:46:38 PM"),
                   ("R.K. (Ravi Kumar)", "ravi", 42, "12/21/2026 05:04:50 PM", "12/21/2026 05:46:40 PM")],
                  ["Priya Iyer", "Nair, Meera"]),
            teams=([("asha", "asha", 44, "12/21/26, 5:01:20 PM", "12/21/26, 5:45:30 PM"),
                    ("Ravi Kumar", "ravi", 62, "12/21/26, 5:05:42 PM", "12/21/26, 6:07:45 PM")],
                   ["Priya Iyer", "Dev Shah"]),
            meet=([("Asha Verma", "asha", 42, "5:01 PM", "5:44 PM"), ("RAVI Kumar", "ravi", 62, "5:03 PM", "6:05 PM")],
                  ["Priya Iyer", "Meera Nair"]))
        files = dict(zoom="zoom_participants.csv", teams="teams_attendance.csv", meet="meet_attendance.csv")
        s = self.session()
        route = f"teacher/sessions/{s['id']}/attendance"
        for provider, (matched, unmatched) in expected.items():
            text = (FIXTURES / files[provider]).read_text(encoding="utf-8")
            got = self.post(route, provider=provider, csv=text)
            self.assertEqual(provider, got["format"])
            self.assertEqual(matched, [tuple(m[k] for k in ("name", "student", "minutes", "joined", "left"))
                                       for m in got["matched"]], provider)
            self.assertEqual(unmatched, got["unmatched"], provider)
            self.assertNotIn("@", str(got))  # email addresses are not kept
        # The latest upload replaces the earlier ones.
        summary = self.c.get("/api/teacher/sessions").json["sessions"][0]["attendance"]
        self.assertEqual((2, 2, 2, ["asha", "ravi"]), (summary["present"], summary["roster"], summary["unmatched"],
                                                        [r["student"] for r in summary["rows"]]))
        self.assertIn("Google Meet", self.post(route, 400, provider="meet", csv="a,b\n1,2\n")["error"])
        self.post(route, 400, provider="zoom", csv="Name (original name),Duration (minutes)\n")
        self.post(route, 400, provider="webex", csv="x")
        self.post("teacher/sessions/nope/attendance", 400, provider="zoom", csv="x")
        # Only this upload may be larger than the usual 32 KB, and not without limit.
        big = "Name (original name),Duration (minutes)\nAsha,5\n" + "x,1\n" * 20000
        self.assertEqual(["asha"], [m["student"] for m in self.post(route, provider="zoom", csv=big[:100000])["matched"]])
        self.assertEqual(413, self.c.post("/api/" + route, json=dict(provider="zoom", csv="x" * 300000)).status_code)
        self.assertEqual(413, self.c.post("/api/teacher/review", json=dict(key="x" * 40000)).status_code)
        self.assertFalse(BANNED & keys(self.c.get("/api/state").json))

    def test_names_and_durations(self):
        people = [dict(name=n) for n in ("Asha Rao", "asha mehta", "RAVI", "Ravindra", "ravi k")]
        live.match(people, dict(asha="Asha", ravi="Ravi"))
        # Two people share Asha's first name, so neither is assumed. The exact Ravi wins.
        self.assertEqual([None, None, "ravi", None, None], [p["student"] for p in people])
        for text, minutes in (("47", 47), ("12.6", 13), ("1h 2m 3s", 62), ("25m 40s", 26), ("0:30:20", 30),
                              ("1 hr 5 min", 65), ("", 0), ("90 min", 90), ("1h2m3s", 62)):
            self.assertEqual(minutes, live.whole_minutes(text), text)
        for text in ("1:78:60", "1:78", "0:10:60", "0:60:00", "-5", "-1:10:00", "1h 78m", "1h 5m 60s", "5m 60s",
                     "-5 min", "n/a", "bad", "GGGGGGGG", "nan", "inf", "10081", "9" * 5000, "9" * 5000 + "h"):
            with self.subTest(text=text[:20]), self.assertRaises(InputError) as caught:
                live.whole_minutes(text)
            self.assertEqual(("attendance_duration", 400), (caught.exception.code, caught.exception.status))

    def test_a_name_must_identify_one_student(self):
        roster = dict(asha="Ravi", ravi="Ravi")
        for name in ("Ravi", "RAVI", "R.K. (Ravi)", "Ravi K"):
            people = [dict(name=name)]
            live.match(people, roster)
            self.assertIsNone(people[0]["student"], name)
        people = [dict(name="Asha (Ravi)"), dict(name="Ravi K")]
        live.match(people, dict(asha="Asha", ravi="Ravi"))
        self.assertEqual([None, None], [p["student"] for p in people])
        # The same thing through the app: the student shown as Asha renames to Ravi.
        self.c.get("/api/state")
        self.post("profile", name="Ravi", signals=True, interests=[])
        s = self.session()
        got = self.post(f"teacher/sessions/{s['id']}/attendance", provider="zoom", csv="Name,Duration\nRavi,37\n")
        self.assertEqual(([], ["Ravi"]), (got["matched"], got["unmatched"]))
        summary = self.c.get("/api/teacher/sessions").json["sessions"][0]["attendance"]
        self.assertEqual(dict(present=0, roster=2, unmatched=1, rows=[]), summary)

    def test_blank_rows_inside_the_participants_table(self):
        names = lambda provider, text: [(p["name"], p["minutes"]) for p in live.parse(provider, text)]
        both = [("Asha", 10), ("Ravi", 15)]
        for gap in ("\n", "\n\n", ",\n", " , \n"):
            self.assertEqual(both, names("zoom", f"Name,Duration\nAsha,10\n{gap}Ravi,15\n"), repr(gap))
            self.assertEqual(both, names("meet", f"First name,Duration\nAsha,10\n{gap}Ravi,15\n"), repr(gap))
        teams = "1. Summary\nMeeting duration\t20m\n\n2. Participants\nName\tDuration\nAsha\t10m\n\t\n\nRavi\t15m\n\n"
        activities = "Name\tJoin Time\tDuration\nAsha\tx\t10m\nRavi\tx\t15m\n"
        # The activities table repeats everyone. It must not be added to the participants.
        for tail in ("", "3. In-Meeting Activities\n", "3. In-Meeting Activities\t\n" + activities,
                     "In-Meeting Activities\n" + activities, activities):
            self.assertEqual(both, names("teams", teams + tail), tail)
        self.assertEqual([("1. Asha", 10), ("Ravi", 15)], names("zoom", "Name,Duration\n1. Asha,10\nRavi,15\n"))
        # Each shipped export, with a blank line after its first participant, reads as it did without one.
        for provider, name in dict(zoom="zoom_participants", teams="teams_attendance", meet="meet_attendance").items():
            lines = (FIXTURES / f"{name}.csv").read_text(encoding="utf-8").splitlines()
            at = next(i for i, line in enumerate(lines) if line.startswith(("Priya Iyer", "Priya,Iyer")))
            self.assertEqual(live.parse(provider, "\n".join(lines)),
                             live.parse(provider, "\n".join(lines[:at + 1] + [""] + lines[at + 1:])), provider)

    def test_a_rejected_import_keeps_the_earlier_report(self):
        s = self.session()
        route = f"teacher/sessions/{s['id']}/attendance"
        self.post(route, provider="zoom", csv="Name,Duration\nAsha,9\nGuest,3\n")
        before = self.c.get("/api/teacher/sessions").json
        self.assertEqual((1, 1), tuple(before["sessions"][0]["attendance"][k] for k in ("present", "unmatched")))
        for rows, code in (("Asha,9\nRavi,1:78", "attendance_duration"), ("Asha,9\nRavi,1:78:60", "attendance_duration"),
                           ("Asha,GGGGGGGG", "attendance_duration"), ("Asha,-5", "attendance_duration"),
                           ("Asha," + "9" * 5000 + "h", "attendance_duration"),
                           ("Asha,10\n" + "G" * 140000 + ",30", "attendance_format"),
                           ('Asha,10\n"Ravi,15\nMeera,5', "attendance_format"),
                           ("Asha,10\rRavi,15", "attendance_format"),
                           ("\ud800,10", "attendance_format"), ("", "attendance_empty")):
            with self.subTest(rows=rows[:20]):
                got = self.post(route, 400, provider="zoom", csv="Name,Duration\n" + rows)
                self.assertEqual(code, got["code"])
                self.assertLess(len(got["error"]), 100)
                self.assertEqual(before, self.c.get("/api/teacher/sessions").json)

    def test_attendance_of_a_student_no_longer_on_the_class_list(self):
        with tempfile.TemporaryDirectory() as folder:
            def staff(classmates, cookie=None):
                app = create_app(Path(folder), finder=None, teacher_code="246810", clock=lambda: 1797700000,
                                 classmates=classmates)
                self.c = app.test_client()
                if cookie:
                    self.c.set_cookie(COOKIE, cookie)
                self.post("teacher/enter", code="246810")
                return lambda: self.c.get("/api/teacher/sessions").json["sessions"][0]["attendance"]

            summary = staff(1)
            s = self.session()
            got = self.post(f"teacher/sessions/{s['id']}/attendance", provider="zoom",
                            csv="Name,Duration\nMeera,10\nAsha,20\n")
            self.assertEqual(["m01", "asha"], [m["student"] for m in got["matched"]])
            full = summary()
            self.assertEqual((2, 3, 0), (full["present"], full["roster"], full["unmatched"]))
            cookie = self.c.get_cookie(COOKIE).value
            reduced = staff(0, cookie)()
            self.assertEqual(set(full), set(reduced))
            self.assertEqual((1, 2, 1, ["asha"]), (reduced["present"], reduced["roster"], reduced["unmatched"],
                                                    [r["student"] for r in reduced["rows"]]))
            self.assertEqual(200, self.c.get("/api/teacher/class").status_code)
            # Nothing stored was changed: the student's row is matched again when they are back.
            self.assertEqual(full, staff(1, cookie)())


if __name__ == "__main__":
    unittest.main()
