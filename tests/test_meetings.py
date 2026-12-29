"""Real Zoom and Google Meet meetings, against a stand-in for each provider on this machine.

Nothing here reaches zoom.us or googleapis.com. The stand-in checks that Orbit sends what each
provider's documentation asks for (research_notes/meeting-integrations.md) and plays back the
failures a real provider can produce.
"""
import base64
from contextlib import closing
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import socket
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib import parse

from learning import live, meetings
from learning.server import COOKIE, create_app
from tests.provider_fake import MEETING, Fake

ZOOM = dict(ORBIT_ZOOM_ACCOUNT_ID="acct-Qq11Zz", ORBIT_ZOOM_CLIENT_ID="client-Ww22Xx", ORBIT_ZOOM_CLIENT_SECRET="secret-Ee33Rr",
            ORBIT_ZOOM_USER="host@school.example")
GOOGLE = dict(ORBIT_GOOGLE_CLIENT_ID="gclient-Tt44Yy.apps.example", ORBIT_GOOGLE_CLIENT_SECRET="gsecret-Uu55Ii",
              ORBIT_GOOGLE_REFRESH_TOKEN="1//refresh-Oo66Pp")
TOKENS = ("tok-first-Aa77Ss", "tok-second-Dd88Ff")
BASIC = base64.b64encode(b"client-Ww22Xx:secret-Ee33Rr").decode()
PRIVATE = [*ZOOM.values(), *GOOGLE.values(), *TOKENS, BASIC, "asha.verma@school.example"]
GRANT = lambda token=TOKENS[0], life=3599: (200, dict(access_token=token, token_type="bearer", expires_in=life, scope="x"))
SPACE = dict(name="spaces/jQCFfuBOdN5z", meetingUri="https://meet.google.com/abc-mnop-xyz", meetingCode="abc-mnop-xyz")


class Case(unittest.TestCase):
    env = {}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.fake = Fake()
        self.addCleanup(self.fake.close)
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("ORBIT_ZOOM", "ORBIT_GOOGLE", "ORBIT_TIMEZONE"))}
        urls = dict(ORBIT_ZOOM_API=self.fake.url + "/v2", ORBIT_ZOOM_OAUTH=self.fake.url,
                    ORBIT_GOOGLE_API=self.fake.url, ORBIT_GOOGLE_OAUTH=self.fake.url)
        patcher = patch.dict(os.environ, {**clean, **urls, **self.env}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        meetings.tokens.clear()
        self.addCleanup(meetings.tokens.clear)
        self.said, self.logged = [], []
        handler = logging.Handler()
        handler.emit = lambda record: self.logged.append(record.getMessage() + str(record.args) + str(record.exc_info))
        logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler, handler)
        self.addCleanup(self.nothing_private_left)
        self.app = create_app(self.folder, finder=None, teacher_code="246810", clock=lambda: 1797700000)
        self.c = self.app.test_client()
        self.send("POST", "teacher/enter", code="246810")
        self.fake.on("POST", "/oauth/token", GRANT())
        self.fake.on("POST", "/token", GRANT())
        self.fake.on("POST", "/v2/users/host%40school.example/meetings", (201, MEETING))
        self.fake.on("POST", "/v2/spaces", (200, SPACE))

    def nothing_private_left(self):
        """No credential, token or email in any answer, any log line or the database."""
        stored = b"".join(p.read_bytes() for p in self.folder.rglob("*") if p.is_file()).decode("latin-1")
        for word in PRIVATE:
            for place, text in (("answer", "".join(self.said)), ("log", "".join(self.logged)), ("database", stored)):
                self.assertNotIn(word, text, place)

    def send(self, method, route, status=200, **payload):
        r = self.c.open("/api/" + route, method=method, json=payload if method == "POST" else None)
        self.said.append(r.get_data(as_text=True) + str(r.headers))
        self.assertEqual(status, r.status_code, (route, r.get_data(as_text=True)[:300]))
        return r.json if r.mimetype == "application/json" else r.get_data(as_text=True)

    def session(self, provider="zoom", status=200, **more):
        return self.send("POST", "teacher/sessions", status, **dict(dict(
            title="Reading  contour lines", course="maps", start="2026-12-21T17:00", minutes=45, provider=provider), **more))

    def rows(self, sql="SELECT id,join_url,meeting FROM sessions"):
        with closing(sqlite3.connect(self.folder / "learners.sqlite3")) as db:
            return db.execute(sql).fetchall()

    def refused(self, provider, code, status=502):
        """A class the provider would not make: the teacher is told, and nothing is saved."""
        got = self.session(provider, status)
        self.assertEqual(code, got["code"], got)
        self.assertEqual({"error", "code", "provider", "detail"}, set(got))
        self.assertEqual(dict(zoom="Zoom", meet="Google Meet")[provider], got["provider"])
        self.assertIn(got["provider"], got["error"])
        self.assertLess(len(got["error"]), 160)
        self.assertEqual([], self.rows())
        self.assertEqual([], self.send("GET", "teacher/sessions")["sessions"])
        self.assertEqual([], self.send("GET", "state")["sessions"])
        return got


class NotConnected(Case):
    def test_nothing_changes_and_nothing_is_sent(self):
        self.assertEqual(dict(zoom=False, meet=False, teams=False), self.send("GET", "teacher/meetings"))
        with patch.object(meetings.OPENER, "open", side_effect=AssertionError("an outbound call")):
            shapes = dict(zoom=r"https://zoom\.example/j/\d{11}", meet=r"https://meet\.example/[a-z]{3}-[a-z]{4}-[a-z]{3}",
                          teams=r"https://teams\.example/l/meetup-join/[\w-]+")
            for provider, shape in shapes.items():
                s = self.session(provider)
                self.assertRegex(s["joinUrl"], shape + "$")
                self.assertIs(True, s["simulated"])
                self.assertEqual({"id", "title", "course", "start", "minutes", "provider", "joinUrl", "simulated",
                                  "recordingLesson", "material", "courseTitle", "attendance"}, set(s))
                self.assertIn("this meeting link is simulated",
                              self.send("GET", f"teacher/sessions/{s['id']}/invite.ics").replace("\r\n ", ""))
                got = self.send("POST", f"teacher/sessions/{s['id']}/attendance", provider="zoom", csv="Name,Duration\nAsha,9\n")
                self.assertIs(True, got["simulated"])
                self.assertEqual("attendance_source", self.send(
                    "POST", f"teacher/sessions/{s['id']}/attendance/fetch", 400)["code"])
            self.assertEqual([None] * 3, [meeting for _, _, meeting in self.rows()])
            self.assertEqual({"id", "title", "course", "start", "minutes", "provider", "joinUrl", "simulated",
                              "recordingLesson", "material", "ended"}, set(self.send("GET", "state")["sessions"][0]))
            # Deleting a placeholder answers exactly as before: the list and nothing about a meeting.
            self.assertEqual({"sessions"}, set(self.send("DELETE", f"teacher/sessions/{s['id']}")))
        self.assertEqual([], self.fake.seen)

    def test_the_status_is_for_staff_and_holds_booleans_only(self):
        self.assertEqual(403, self.app.test_client().get("/api/teacher/meetings").status_code)
        with patch.dict(os.environ, ZOOM):
            self.assertEqual(dict(zoom=True, meet=False, teams=False), self.send("GET", "teacher/meetings"))
        with patch.dict(os.environ, GOOGLE):
            self.assertEqual(dict(zoom=False, meet=True, teams=False), self.send("GET", "teacher/meetings"))
        self.assertEqual([], self.fake.seen)

    def test_a_half_finished_setup_is_refused_instead_of_simulated(self):
        for provider, half in (("zoom", dict(ZOOM, ORBIT_ZOOM_CLIENT_SECRET=" ")),
                               ("zoom", dict(ZOOM, ORBIT_ZOOM_USER="")),  # Zoom asks for the host by name
                               ("meet", {k: v for k, v in GOOGLE.items() if k != "ORBIT_GOOGLE_REFRESH_TOKEN"})):
            with patch.dict(os.environ, half):
                self.assertIs(False, self.send("GET", "teacher/meetings")[provider])
                self.refused(provider, "meeting_setup", 500)
        self.assertEqual([], self.fake.seen)

    def test_a_database_from_before_real_meetings(self):
        old = self.folder / "old"
        old.mkdir()
        owner = "CREATE TABLE sessions (id TEXT PRIMARY KEY, title TEXT NOT NULL, course TEXT NOT NULL, start TEXT NOT NULL, " \
                "minutes INTEGER NOT NULL, provider TEXT NOT NULL, join_url TEXT NOT NULL, created REAL NOT NULL, recording TEXT{})"
        for name, extra in (("first", ""), ("owned", ", owner TEXT")):
            (old / name).mkdir()
            with closing(sqlite3.connect(old / name / "learners.sqlite3")) as db, db:
                db.execute(owner.format(extra))
                db.execute("INSERT INTO sessions(id,title,course,start,minutes,provider,join_url,created) VALUES "
                           "('abc123abc123','Old class','maps','2026-12-21T17:00',45,'zoom','https://zoom.example/j/12345678901',1.0)")
            browser = None
            for _ in range(2):  # opening it a second time changes nothing more
                app = create_app(old / name, finder=None, teacher_code="246810", clock=lambda: 1797700000)
                c = app.test_client()
                if browser:
                    c.set_cookie(COOKIE, browser)
                c.post("/api/teacher/enter", json=dict(code="246810"))
                with patch.dict(os.environ, ZOOM):
                    [s] = c.get("/api/teacher/sessions").json["sessions"]
                self.assertEqual(("Old class", "https://zoom.example/j/12345678901", True),
                                 (s["title"], s["joinUrl"], s["simulated"]))
                with closing(sqlite3.connect(old / name / "learners.sqlite3")) as db:
                    self.assertEqual(["owner", "meeting"], [c[1] for c in db.execute("PRAGMA table_info(sessions)")][-2:])
                    self.assertEqual([(None,)], db.execute("SELECT meeting FROM sessions").fetchall())
                self.assertIn(b"simulated", c.get("/api/teacher/sessions/abc123abc123/invite.ics").data)
                browser = c.get_cookie(COOKIE).value
        self.assertEqual([], self.fake.seen)

    def test_class_times_follow_the_named_zone(self):
        s = dict(start="2026-12-21T17:00", minutes=45)
        at = lambda hour, minute: datetime(2026, 12, 21, hour, minute, tzinfo=timezone.utc).timestamp()
        with patch.dict(os.environ, ORBIT_TIMEZONE="Asia/Kolkata"):  # 17:45 in India is 12:15 UTC
            self.assertEqual((False, True), (live.ended(s, at(12, 14)), live.ended(s, at(12, 15))))
            self.assertEqual("2026-12-21T11:30:00Z", meetings.instant(datetime(2026, 12, 21, 17)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        with patch.dict(os.environ, ORBIT_TIMEZONE="America/New_York"):
            self.assertEqual((False, True), (live.ended(s, at(22, 44)), live.ended(s, at(22, 45))))
        # Without it, this machine's own zone, as before.
        local = datetime(2026, 12, 21, 17, 45).timestamp()
        self.assertEqual((False, True), (live.ended(s, local - 1), live.ended(s, local)))
        self.assertEqual(datetime(2026, 12, 21, 17).astimezone(timezone.utc), meetings.instant(datetime(2026, 12, 21, 17)))
        with patch.dict(os.environ, ORBIT_TIMEZONE="Mars/Olympus"):
            # A learner's page still loads. A real meeting is refused, since its time would be a guess.
            self.assertEqual((False, True), (live.ended(s, local - 1), live.ended(s, local)))
            with patch.dict(os.environ, ZOOM):
                got = self.session("zoom", 500)
            self.assertEqual(("meeting_zone", []), (got["code"], self.rows()))
        self.assertEqual([], self.fake.seen)


class ZoomMeetings(Case):
    env = ZOOM

    def test_token_then_meeting_as_the_documentation_asks(self):
        with patch.dict(os.environ, ORBIT_TIMEZONE="Asia/Kolkata"):
            s = self.session()
        grant, made = self.fake.seen
        self.assertEqual(("POST", "/oauth/token", "Basic " + BASIC, "application/x-www-form-urlencoded"),
                         (grant["method"], grant["path"], grant["headers"]["authorization"], grant["headers"]["content-type"]))
        self.assertEqual(dict(grant_type=["account_credentials"], account_id=[ZOOM["ORBIT_ZOOM_ACCOUNT_ID"]]),
                         parse.parse_qs(grant["body"].decode()))
        self.assertEqual(("POST", "/v2/users/host%40school.example/meetings", "Bearer " + TOKENS[0], "application/json"),
                         (made["method"], made["path"], made["headers"]["authorization"], made["headers"]["content-type"]))
        # A scheduled meeting (type 2), its start in GMT as yyyy-MM-ddTHH:mm:ssZ, its length in minutes.
        self.assertEqual(dict(topic="Reading contour lines", type=2, start_time="2026-12-21T11:30:00Z", duration=45),
                         json.loads(made["body"]))
        self.assertEqual((MEETING["join_url"], False, "2026-12-21T17:00"), (s["joinUrl"], s["simulated"], s["start"]))
        self.assertNotIn("meeting", s)
        self.assertEqual([(s["id"], MEETING["join_url"], "85746065432")], self.rows())
        self.assertEqual(dict(zoom=True, meet=False, teams=False), self.send("GET", "teacher/meetings"))
        invite = self.send("GET", f"teacher/sessions/{s['id']}/invite.ics").replace("\r\n ", "")
        self.assertIn("LOCATION:https://us05web.zoom.us/j/85746065432?pwd=aBc.1\r\n", invite)
        self.assertNotIn("simulated", invite)
        [mine] = self.send("GET", "state")["sessions"]
        self.assertEqual((MEETING["join_url"], False), (mine["joinUrl"], mine["simulated"]))
        self.assertEqual({"id", "title", "course", "start", "minutes", "provider", "joinUrl", "simulated",
                          "recordingLesson", "material", "ended"}, set(mine))
        # Other providers on the same server are untouched: Meet and Teams still get placeholders.
        self.assertRegex(self.session("teams")["joinUrl"], r"^https://teams\.example/")
        self.assertIs(True, self.session("meet")["simulated"])
        self.assertEqual(2, len(self.fake.seen))

    def test_the_host_can_be_named(self):
        self.fake.on("POST", "/v2/users/teacher%2Bone%40school.example/meetings", (201, MEETING))
        with patch.dict(os.environ, ORBIT_ZOOM_USER="teacher+one@school.example"):
            self.assertIs(False, self.session()["simulated"])
        self.assertEqual("/v2/users/teacher%2Bone%40school.example/meetings", self.fake.seen[-1]["path"])

    def test_a_token_is_reused_until_it_is_about_to_run_out(self):
        clock = [1000.0]
        with patch.object(meetings, "now", lambda: clock[0]):
            self.fake.on("POST", "/oauth/token", GRANT(TOKENS[0]), GRANT(TOKENS[1]))
            self.session()
            clock[0] += 3599 - 61
            self.session()
            self.assertEqual(1, len(self.fake.calls("POST", "/oauth/token")))
            clock[0] += 2  # inside its last minute
            self.session()
        self.assertEqual(2, len(self.fake.calls("POST", "/oauth/token")))
        self.assertEqual(["Bearer " + TOKENS[0]] * 2 + ["Bearer " + TOKENS[1]],
                         [r["headers"]["authorization"] for r in self.fake.calls("POST", "/v2/users/host%40school.example/meetings")])
        # Other credentials never ride on a token granted for the first ones.
        with patch.dict(os.environ, ORBIT_ZOOM_CLIENT_SECRET="secret-other"):
            self.session()
        self.assertEqual(3, len(self.fake.calls("POST", "/oauth/token")))

    def test_a_token_zoom_no_longer_accepts_is_replaced_once(self):
        self.fake.on("POST", "/oauth/token", GRANT(TOKENS[0]), GRANT(TOKENS[1]))
        self.fake.on("POST", "/v2/users/host%40school.example/meetings", (401, dict(code=124, message="Access token is expired.")), (201, MEETING))
        self.assertIs(False, self.session()["simulated"])
        self.assertEqual(["Bearer " + t for t in TOKENS],
                         [r["headers"]["authorization"] for r in self.fake.calls("POST", "/v2/users/host%40school.example/meetings")])
        self.fake.on("POST", "/v2/users/host%40school.example/meetings", (401, dict(code=124, message="Invalid access token.")))
        before = self.rows()
        got = self.session("zoom", 502)
        self.assertEqual(("meeting_auth", "HTTP 401, 124"), (got["code"], got["detail"]))
        self.assertEqual(before, self.rows())
        self.assertEqual(4, len(self.fake.calls("POST", "/v2/users/host%40school.example/meetings")))

    def test_refused_credentials(self):
        for status, body, detail in ((401, dict(reason="Invalid client_id or client_secret", error="invalid_client"), "HTTP 401, invalid_client"),
                                     (400, dict(reason="Bad " + ZOOM["ORBIT_ZOOM_CLIENT_SECRET"], error="invalid_request"), "HTTP 400, invalid_request"),
                                     (403, b"<html>no</html>", "HTTP 403")):
            self.fake.on("POST", "/oauth/token", (status, body))
            self.assertEqual(detail, self.refused("zoom", "meeting_auth")["detail"])
        self.assertEqual([], self.fake.calls("POST", "/v2/users/host%40school.example/meetings"))
        for body in (dict(token_type="bearer"), dict(access_token=""), dict(access_token=7), dict(access_token="a b"),
                     dict(access_token="x\r\nX-Injected: 1"), [1], b"not json"):
            self.fake.on("POST", "/oauth/token", (200, body))
            self.refused("zoom", "meeting_reply")
        self.fake.on("POST", "/oauth/token", (503, b""))
        self.refused("zoom", "meeting_down")
        # A grant with no stated life is used once and never kept.
        self.fake.on("POST", "/oauth/token", (200, dict(access_token=TOKENS[0])))
        tokens = len(self.fake.calls("POST", "/oauth/token"))
        self.session(), self.session()
        self.assertEqual(tokens + 2, len(self.fake.calls("POST", "/oauth/token")))

    def test_a_failed_meeting_stores_nothing(self):
        echo = dict(code=300, message="Bad request with Bearer " + TOKENS[0] + " from " + ZOOM["ORBIT_ZOOM_CLIENT_ID"])
        for reply, code, detail in (
                ((400, echo), "meeting_refused", "HTTP 400, 300"),
                ((400, dict(code=4711, message="Invalid access token, does not contain scopes")), "meeting_refused", "HTTP 400, 4711"),
                ((404, dict(code=1001, message="User does not exist: me.")), "meeting_refused", "HTTP 404, 1001"),
                ((403, dict(code="<b>" * 5, message="x")), "meeting_refused", "HTTP 403"),
                ((429, dict(code=429, message="Too many")), "meeting_down", "HTTP 429, 429"),
                ((500, b"<html>Server Error</html>"), "meeting_down", "HTTP 500"),
                ((502, dict(error=dict(status="UNAVAILABLE", message="x"))), "meeting_down", "HTTP 502, UNAVAILABLE"),
                ((204, b""), "meeting_refused", "HTTP 204"),
                ((302, b""), "meeting_refused", "HTTP 302"),
                ((201, b"{not json"), "meeting_reply", ""), ((201, b"\xff\xfe"), "meeting_reply", ""),
                ((201, [MEETING]), "meeting_reply", ""), ((201, b"null"), "meeting_reply", ""),
                ((201, b"[" * 100000), "meeting_reply", ""),
                ((201, dict(MEETING, pad="x" * meetings.LIMIT)), "meeting_reply", ""),
                ((201, dict(join_url=MEETING["join_url"])), "meeting_reply", ""),
                ((201, dict(MEETING, id="85746065432")), "meeting_reply", ""),
                ((201, dict(MEETING, id=True)), "meeting_reply", ""),
                ((201, dict(MEETING, id=-4)), "meeting_reply", ""),
                ((201, dict(MEETING, id=2**63)), "meeting_reply", ""),
                ((201, dict(MEETING, id=8574606.5)), "meeting_reply", "")):
            with self.subTest(reply=str(reply)[:60]):
                self.fake.on("POST", "/v2/users/host%40school.example/meetings", reply)
                self.assertEqual(detail, self.refused("zoom", code)["detail"])

    def test_a_join_link_must_be_https_on_zooms_own_host(self):
        for url in ("http://us05web.zoom.us/j/1", "https://zoom.us.evil.example/j/1", "https://evil.example/zoom.us/j/1",
                    "https://notzoom.us/j/1", "https://zoom.example/j/1", "javascript:alert(1)//zoom.us",
                    "https://user:pw@zoom.us/j/1", "https://evil.example\\@zoom.us/j/1", "https://zoom.us\\@evil.example/j/1",
                    "https://zoom.us:8443/j/1", "https://zoom.us/j/1 ", "https://zoom.us/j/\n1", "//zoom.us/j/1",
                    "https://zoom.us@evil.example/j/1", "https://zoom.us/j/" + "1" * 500, "https://ZOOM.US.evil.example",
                    "ftp://zoom.us/j/1", "https://[::1]/zoom.us", "https://zoom.us:x/j/1", "", None, 7, ["https://zoom.us/j/1"]):
            with self.subTest(url=str(url)[:50]):
                self.fake.on("POST", "/v2/users/host%40school.example/meetings", (201, dict(MEETING, join_url=url)))
                self.refused("zoom", "meeting_reply")
        for url in ("https://zoom.us/j/1", "https://us05web.zoom.us/j/85746065432?pwd=aBc.1", "https://School.Zoom.US:443/j/1"):
            self.fake.on("POST", "/v2/users/host%40school.example/meetings", (201, dict(MEETING, join_url=url)))
            self.assertEqual((url, False), tuple(self.session()[k] for k in ("joinUrl", "simulated")))

    def test_a_provider_that_does_not_answer(self):
        with patch.object(meetings, "TIMEOUT", 0.3):
            self.fake.on("POST", "/v2/users/host%40school.example/meetings", (201, MEETING, 1.2))
            began = time.monotonic()
            self.refused("zoom", "meeting_unreachable", 504)
            self.assertLess(time.monotonic() - began, 1.1)

            def drip(handler):  # a reply sent a few bytes at a time, each inside the socket's own timeout
                handler.send_response(201)
                handler.end_headers()
                for _ in range(20):
                    handler.wfile.write(b" ")
                    handler.wfile.flush()
                    time.sleep(0.1)
            self.fake.on("POST", "/v2/users/host%40school.example/meetings", drip)
            began = time.monotonic()
            self.refused("zoom", "meeting_unreachable", 504)
            self.assertLess(time.monotonic() - began, 1.5)
            self.fake.on("POST", "/oauth/token", (200, GRANT()[1], 1.2))
            meetings.tokens.clear()
            self.refused("zoom", "meeting_unreachable", 504)
        # Nothing listening at all.
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            closed = f"http://127.0.0.1:{s.getsockname()[1]}"
        with patch.dict(os.environ, ORBIT_ZOOM_API=closed + "/v2"):
            self.fake.on("POST", "/oauth/token", GRANT())
            self.refused("zoom", "meeting_unreachable", 504)

    def test_a_redirect_is_not_followed(self):
        other = Fake()
        self.addCleanup(other.close)
        other.on("POST", "/v2/users/host%40school.example/meetings", (201, MEETING))

        def moved(handler):  # a 302 is the one Python would follow for a POST, as a GET
            handler.send_response(302)
            handler.send_header("Location", other.url + "/v2/users/host%40school.example/meetings")
            handler.end_headers()
        self.fake.on("POST", "/v2/users/host%40school.example/meetings", moved)
        other.on("GET", "/v2/users/host%40school.example/meetings", (201, MEETING))
        self.assertEqual("HTTP 302", self.refused("zoom", "meeting_refused")["detail"])
        self.fake.on("POST", "/oauth/token", moved)
        meetings.tokens.clear()
        self.refused("zoom", "meeting_down")
        self.assertEqual([], other.seen)

    def test_credentials_only_go_to_https_or_this_machine(self):
        for bad in ("http://api.zoom.example/v2", "ftp://127.0.0.1/v2", "https://user:pw@api.zoom.us/v2", "api.zoom.us/v2",
                    "https://api.zoom.us/v2?x=1", "http://127.0.0.1:bad/v2", "http://[::1/v2"):
            with self.subTest(bad=bad), patch.dict(os.environ, ORBIT_ZOOM_API=bad):
                self.refused("zoom", "meeting_setup", 500)
        with patch.dict(os.environ, ORBIT_ZOOM_OAUTH="http://zoom.example"):
            meetings.tokens.clear()
            self.refused("zoom", "meeting_setup", 500)
        self.assertEqual([], self.fake.calls("POST", "/v2/users/host%40school.example/meetings"))
        self.assertEqual("https://api.zoom.us/v2", meetings.base("Zoom", "ORBIT_NOT_SET", "https://api.zoom.us/v2"))

    def test_a_class_that_cannot_be_saved_takes_its_meeting_back(self):
        self.fake.on("DELETE", "/v2/meetings/85746065432", (204, b""))
        real = live.run

        def broken(records, sql, *args, **more):
            if sql.startswith("INSERT INTO sessions"):
                raise sqlite3.OperationalError("database is locked")
            return real(records, sql, *args, **more)
        self.app.config["PROPAGATE_EXCEPTIONS"] = False
        with patch.object(live, "run", broken):
            self.assertEqual(500, self.c.post("/api/teacher/sessions", json=dict(
                title="t", course="maps", start="2026-12-21T17:00", minutes=45, provider="zoom")).status_code)
        self.assertEqual(1, len(self.fake.calls("DELETE", "/v2/meetings/85746065432")))
        self.assertEqual([], self.rows())

    def test_deleting_a_class_cancels_its_meeting(self):
        path = "/v2/meetings/85746065432"
        for reply, said in (((204, b""), "removed"), ((404, dict(code=3001, message="Meeting does not exist")), "removed"),
                            ((400, dict(code=3018, message="Not allowed to delete PMI")), "kept"),
                            ((500, b"down"), "kept"), ((204, b"", 1.0), "kept")):
            with self.subTest(reply=reply), patch.object(meetings, "TIMEOUT", 0.3):
                self.fake.on("POST", "/v2/users/host%40school.example/meetings", (201, MEETING))
                s = self.session()
                self.fake.on("DELETE", path, reply)
                seen = len(self.fake.calls("DELETE", path))
                got = self.send("DELETE", f"teacher/sessions/{s['id']}")
                # The class row goes either way. Only the answer differs.
                self.assertEqual((said, [], []), (got["meeting"], got["sessions"], self.rows()))
                self.assertEqual(seen + 1, len(self.fake.calls("DELETE", path)))
                self.assertEqual("Bearer " + TOKENS[0], self.fake.calls("DELETE", path)[-1]["headers"]["authorization"])
        # Credentials taken away since, or left half set: the row can still be removed.
        for env in ({k: "" for k in ZOOM}, dict(ORBIT_ZOOM_CLIENT_SECRET="")):
            s = self.session()
            with patch.dict(os.environ, env):
                self.assertIs(False, self.send("GET", "teacher/meetings")["zoom"])
                self.assertIs(False, self.send("GET", "teacher/sessions")["sessions"][0]["simulated"])
                got = self.send("DELETE", f"teacher/sessions/{s['id']}")
                self.assertEqual(("kept", [], []), (got["meeting"], got["sessions"], self.rows()))

    def test_attendance_is_read_page_by_page_and_matched(self):
        s = self.session()
        path, route = "/v2/past_meetings/85746065432/participants", f"teacher/sessions/{s['id']}/attendance/fetch"
        person = lambda name, seconds, joined, left, **more: dict(dict(
            id="", name=name, user_id="1", user_email="", join_time=joined, leave_time=left, duration=seconds,
            status="in_meeting"), **more)
        first = dict(page_size=30, total_records=5, next_page_token="Tva2 CuId/+", participants=[
            person("Asha Verma", 1500, "2026-12-21T11:31:03Z", "2026-12-21T11:56:03Z", user_email="asha.verma@school.example"),
            person("R.K. (Ravi Kumar)", 2520, "2026-12-21T11:34:50Z", "2026-12-21T12:16:50Z"),
            person("Waiting Wanda", 60, "2026-12-21T11:30:00Z", "2026-12-21T11:31:00Z", status="in_waiting_room"),
            "not a person", dict(name="  ", duration=5)])
        second = dict(page_size=30, next_page_token="", participants=[
            person("Asha Verma", 1020, "2026-12-21T11:58:00Z", "2026-12-21T12:15:00Z", user_email="ASHA.VERMA@school.example"),
            person("Priya Iyer", 89, "2026-12-21T11:40:00.123456789Z", "2026-12-21T11:41:29+00:00"),
            person("x" * 300, 0, None, "soon")])
        self.fake.on("GET", path, (200, first), (200, second))
        with patch.dict(os.environ, ORBIT_TIMEZONE="Asia/Kolkata"):
            got = self.send("POST", route)
        self.assertEqual(("zoom", False), (got["format"], got["simulated"]))
        self.assertEqual([("Asha Verma", "asha", 42, "2026-12-21 17:01", "2026-12-21 17:45"),
                          ("R.K. (Ravi Kumar)", "ravi", 42, "2026-12-21 17:04", "2026-12-21 17:46")],
                         [tuple(m[k] for k in ("name", "student", "minutes", "joined", "left")) for m in got["matched"]])
        self.assertEqual(["Priya Iyer", "x" * 120], got["unmatched"])
        asked = self.fake.calls("GET", path)
        self.assertEqual([dict(page_size=["300"]), dict(page_size=["300"], next_page_token=["Tva2 CuId/+"])],
                         [r["query"] for r in asked])
        self.assertEqual({"Bearer " + TOKENS[0]}, {r["headers"]["authorization"] for r in asked})
        summary = self.send("GET", "teacher/sessions")["sessions"][0]["attendance"]
        self.assertEqual((2, 2, 2), (summary["present"], summary["roster"], summary["unmatched"]))
        with closing(sqlite3.connect(self.folder / "learners.sqlite3")) as db:
            self.assertEqual([("Priya Iyer", None, 1, "2026-12-21 17:10", "2026-12-21 17:11"), ("x" * 120, None, 0, "", "")],
                             db.execute("SELECT name,student,minutes,joined,left FROM attendance WHERE student IS NULL").fetchall())
        # A fetch that fails keeps the list already saved.
        before = self.send("GET", "teacher/sessions")
        for reply, status, code, detail in (
                # The two refusals Zoom documents for this call say what they mean. Others keep their code.
                ((400, dict(code=200, message="Only available for paid account: abc")), 400, "attendance_plan", ""),
                ((404, dict(code=3001, message="Meeting does not exist: 85746065432.")), 400, "attendance_none", ""),
                ((400, dict(code=12702, message="Can not access a meeting a year ago.")), 502, "meeting_refused", "HTTP 400, 12702"),
                ((404, dict(code=200, message="x")), 502, "meeting_refused", "HTTP 404, 200"),
                ((200, dict(participants=[])), 400, "attendance_none", ""),
                # Zoom returns durations of 0 until it has worked a large meeting out. Nobody is marked 0 minutes.
                ((200, dict(participants=[person("Asha Verma", 0, "2026-12-21T11:31:03Z", "2026-12-21T11:56:03Z"),
                                          person("Ravi Kumar", 0, None, None)])), 400, "attendance_none", ""),
                ((200, dict(participants="everyone")), 502, "meeting_reply", ""),
                ((200, dict(participants=[person("Asha", "long", None, None)])), 502, "meeting_reply", ""),
                ((200, dict(participants=[person("Asha", -5, None, None)])), 502, "meeting_reply", ""),
                ((200, dict(participants=[person("Asha", 10**9, None, None)])), 502, "meeting_reply", ""),
                ((200, dict(participants=[], next_page_token=["x"])), 502, "meeting_reply", ""),
                ((200, dict(participants=[person("Asha", 60, None, None)], next_page_token="again")), 400, "attendance_large", ""),
                ((500, b""), 502, "meeting_down", "HTTP 500")):
            with self.subTest(reply=str(reply)[:70]):
                self.fake.on("GET", path, reply)
                seen = len(self.fake.seen)
                failed = self.send("POST", route, status)
                self.assertEqual((code, detail), (failed["code"], failed.get("detail")))
                self.assertLessEqual(len(self.fake.seen) - seen, meetings.CALLS)
                self.assertEqual(before, self.send("GET", "teacher/sessions"))
        self.send("POST", "teacher/sessions/nope/attendance/fetch", 400)

    def test_one_account_is_one_person_whatever_names_it_used(self):
        s = self.session()
        path, route = "/v2/past_meetings/85746065432/participants", f"teacher/sessions/{s['id']}/attendance/fetch"
        row = lambda name, mail, joined, left, seconds, **more: dict(dict(
            id="", name=name, user_email=mail, join_time=joined and f"2026-12-21T{joined}:00Z",
            leave_time=left and f"2026-12-21T{left}:00Z", duration=seconds, status="in_meeting"), **more)
        def fetch(*rows):
            self.fake.on("GET", path, (200, dict(participants=list(rows))))
            with patch.dict(os.environ, ORBIT_TIMEZONE="Asia/Kolkata"):
                return self.send("POST", route)
        table = lambda got: ([(m["name"], m["student"], m["minutes"]) for m in got["matched"]], got["unmatched"])
        # Left as "iPad", came back under her own name: one person, all her minutes.
        got = fetch(row("iPad", "asha@school.example", "11:30", "11:40", 600),
                    row("Asha Verma", "ASHA@school.example", "11:45", "12:15", 1800),
                    row("Ravi Kumar", "", "11:30", "12:15", 2700))
        self.assertEqual(([("iPad (Asha Verma)", "asha", 40), ("Ravi Kumar", "ravi", 45)], []), table(got))
        self.assertEqual(("2026-12-21 17:00", "2026-12-21 17:45"), (got["matched"][0]["joined"], got["matched"][0]["left"]))
        # A phone beside a laptop, and a reconnect that overlaps the dropped visit: one person, and
        # a minute spent on two devices is one minute. The account ID serves where there is no email.
        got = fetch(row("Asha's iPhone", "", "11:30", "12:15", 2700, id="Uab12"),
                    row("Asha Verma", "", "11:31", "12:00", 1740, id="uAB12"),
                    row("asha verma", "", "11:59", "12:15", 960, id="Uab12"))
        self.assertEqual(([("Asha's iPhone (Asha Verma)", "asha", 45)], []), table(got))
        # With no times to compare, the seconds Zoom gives are added up.
        got = fetch(row("iPad", "asha@school.example", None, None, 600), row("Asha Verma", "asha@school.example", "11:45", None, 1800))
        self.assertEqual(([("iPad (Asha Verma)", "asha", 40)], []), table(got))
        # Two students on one account cannot be told apart. The teacher sees both names, matched to neither.
        got = fetch(row("Asha Verma", "home@school.example", "11:30", "12:15", 2700),
                    row("Ravi Kumar", "home@school.example", "11:31", "12:15", 2640))
        self.assertEqual(([], ["Asha Verma (Ravi Kumar)"]), table(got))
        # No account and two names: nothing says they are one person.
        got = fetch(row("iPad", "", "11:30", "11:40", 600), row("Asha Verma", "", "11:45", "12:15", 1800))
        self.assertEqual(([("Asha Verma", "asha", 30)], ["iPad"]), table(got))

    def test_a_class_deleted_while_its_attendance_was_being_read_keeps_no_list(self):
        s = self.session()
        route = f"teacher/sessions/{s['id']}"
        def gone(handler):
            # The teacher deletes the class in another tab while Zoom is still answering.
            with closing(sqlite3.connect(self.folder / "learners.sqlite3")) as db, db:
                db.execute("DELETE FROM attendance WHERE session=?", (s["id"],))
                db.execute("DELETE FROM sessions WHERE id=?", (s["id"],))
            body = json.dumps(dict(participants=[dict(id="", name="Asha Verma", user_email="", duration=600,
                                                      status="in_meeting")])).encode()
            handler.send_response(200)
            handler.send_header("Content-Type", "application/json")
            handler.send_header("Content-Length", str(len(body)))
            handler.end_headers()
            handler.wfile.write(body)
        self.fake.on("GET", "/v2/past_meetings/85746065432/participants", gone)
        self.assertEqual("class_missing", self.send("POST", route + "/attendance/fetch", 400)["code"])
        with closing(sqlite3.connect(self.folder / "learners.sqlite3")) as db:
            self.assertEqual(0, db.execute("SELECT count(*) FROM attendance").fetchone()[0])


class GoogleMeetings(Case):
    env = GOOGLE

    def test_token_then_space_as_the_documentation_asks(self):
        s = self.session("meet")
        grant, made = self.fake.seen
        self.assertEqual(("POST", "/token", "application/x-www-form-urlencoded"),
                         (grant["method"], grant["path"], grant["headers"]["content-type"]))
        self.assertNotIn("authorization", grant["headers"])
        self.assertEqual(dict(client_id=[GOOGLE["ORBIT_GOOGLE_CLIENT_ID"]], client_secret=[GOOGLE["ORBIT_GOOGLE_CLIENT_SECRET"]],
                              refresh_token=[GOOGLE["ORBIT_GOOGLE_REFRESH_TOKEN"]], grant_type=["refresh_token"]),
                         parse.parse_qs(grant["body"].decode()))
        self.assertEqual(("POST", "/v2/spaces", "Bearer " + TOKENS[0], "application/json", b"{}"),
                         (made["method"], made["path"], made["headers"]["authorization"], made["headers"]["content-type"], made["body"]))
        self.assertEqual((SPACE["meetingUri"], False), (s["joinUrl"], s["simulated"]))
        self.assertEqual([(s["id"], SPACE["meetingUri"], "spaces/jQCFfuBOdN5z")], self.rows())
        self.assertEqual(dict(zoom=False, meet=True, teams=False), self.send("GET", "teacher/meetings"))
        self.assertNotIn("simulated", self.send("GET", f"teacher/sessions/{s['id']}/invite.ics").replace("\r\n ", ""))
        self.assertIs(True, self.session("zoom")["simulated"])
        self.session("meet")
        self.assertEqual(1, len(self.fake.calls("POST", "/token")))

    def test_refused_credentials_and_failed_spaces(self):
        self.fake.on("POST", "/token", (400, dict(error="invalid_grant", error_description="Token has been expired or revoked.")))
        self.assertEqual("HTTP 400, invalid_grant", self.refused("meet", "meeting_auth")["detail"])
        self.fake.on("POST", "/token", (401, dict(error="invalid_client", error_description=GOOGLE["ORBIT_GOOGLE_CLIENT_SECRET"])))
        self.assertEqual("HTTP 401, invalid_client", self.refused("meet", "meeting_auth")["detail"])
        self.fake.on("POST", "/token", GRANT())
        denied = dict(error=dict(code=403, status="PERMISSION_DENIED", message="Request had insufficient scopes " + TOKENS[0]))
        for reply, code, detail in (
                ((403, denied), "meeting_refused", "HTTP 403, PERMISSION_DENIED"),
                ((429, dict(error=dict(code=429, status="RESOURCE_EXHAUSTED"))), "meeting_down", "HTTP 429, RESOURCE_EXHAUSTED"),
                ((503, b""), "meeting_down", "HTTP 503"), ((200, b"<html>"), "meeting_reply", ""),
                ((201, SPACE), "meeting_refused", "HTTP 201"),
                ((200, dict(SPACE, name="spaces/a b")), "meeting_reply", ""),
                ((200, dict(SPACE, name='spaces/x" OR space.name != "')), "meeting_reply", ""),
                ((200, dict(SPACE, name="conferenceRecords/abc")), "meeting_reply", ""),
                ((200, dict(meetingUri=SPACE["meetingUri"])), "meeting_reply", ""),
                ((200, dict(SPACE, meetingUri="https://meet.google.com.evil.example/abc")), "meeting_reply", ""),
                ((200, dict(SPACE, meetingUri="https://evil.meet.google.com/abc-mnop-xyz")), "meeting_reply", ""),
                ((200, dict(SPACE, meetingUri="http://meet.google.com/abc-mnop-xyz")), "meeting_reply", ""),
                ((200, dict(SPACE, meetingUri="https://us05web.zoom.us/j/1")), "meeting_reply", ""),
                ((200, dict(name=SPACE["name"])), "meeting_reply", "")):
            with self.subTest(reply=str(reply)[:70]):
                self.fake.on("POST", "/v2/spaces", reply)
                self.assertEqual(detail, self.refused("meet", code)["detail"])
        self.fake.on("POST", "/v2/spaces", (401, denied))
        self.assertEqual("HTTP 401, PERMISSION_DENIED", self.refused("meet", "meeting_auth")["detail"])

    def test_deleting_a_class_leaves_the_space_and_says_so(self):
        s = self.session("meet")
        seen = len(self.fake.seen)
        got = self.send("DELETE", f"teacher/sessions/{s['id']}")
        self.assertEqual(("kept", [], []), (got["meeting"], got["sessions"], self.rows()))
        self.assertEqual(seen, len(self.fake.seen))

    def test_attendance_comes_from_each_persons_own_sessions(self):
        s = self.session("meet")
        route = f"teacher/sessions/{s['id']}/attendance/fetch"
        one, two = "conferenceRecords/rec-One_1", "conferenceRecords/rec-Two_2"
        self.fake.on("GET", "/v2/conferenceRecords",
                     (200, dict(conferenceRecords=[dict(name=one, space=SPACE["name"])], nextPageToken="next/1")),
                     (200, dict(conferenceRecords=[dict(name=two, space=SPACE["name"])])))
        signed = lambda rec, pid, user, name: dict(name=f"{rec}/participants/{pid}", signedinUser=dict(user=user, displayName=name))
        self.fake.on("GET", f"/v2/{one}/participants",
                     (200, dict(participants=[signed(one, "p1", "users/101", "Asha Verma")], nextPageToken="more")),
                     (200, dict(participants=[signed(one, "p2", "users/102", "RAVI Kumar"),
                                              dict(name=f"{one}/participants/p3", anonymousUser=dict(displayName="Priya Iyer")),
                                              dict(name=f"{one}/participants/p4", phoneUser=dict(displayName="+91 ****** 4321")),
                                              dict(name=f"{one}/participants/p5", signedinUser=dict(user="users/105"))])))
        self.fake.on("GET", f"/v2/{two}/participants", (200, dict(participants=[signed(two, "p9", "users/101", "Asha V")])))
        stay = lambda start, end: dict(name="s", startTime=start, **(dict(endTime=end) if end else {}))
        self.fake.on("GET", f"/v2/{one}/participants/p1/participantSessions",
                     (200, dict(participantSessions=[stay("2026-12-21T11:31:00Z", "2026-12-21T11:41:00Z")], nextPageToken="t2")),
                     (200, dict(participantSessions=[stay("2026-12-21T12:00:00.5Z", "2026-12-21T12:12:00.5Z")])))
        self.fake.on("GET", f"/v2/{one}/participants/p2/participantSessions",
                     (200, dict(participantSessions=[stay("2026-12-21T11:33:00Z", "2026-12-21T12:35:10Z")])))
        self.fake.on("GET", f"/v2/{one}/participants/p3/participantSessions",
                     (200, dict(participantSessions=[stay("2026-12-21T11:35:00Z", "2026-12-21T11:40:00Z")])))
        self.fake.on("GET", f"/v2/{one}/participants/p4/participantSessions",
                     (200, dict(participantSessions=[stay("2026-12-21T11:35:00Z", None)])))  # still in the call
        self.fake.on("GET", f"/v2/{two}/participants/p9/participantSessions",
                     (200, dict(participantSessions=[stay("2026-12-22T11:30:00Z", "2026-12-22T11:50:00Z")])))
        with patch.dict(os.environ, ORBIT_TIMEZONE="Asia/Kolkata"):
            got = self.send("POST", route)
        self.assertEqual("meet", got["format"])
        self.assertEqual([("Asha Verma", "asha", 42, "2026-12-21 17:01", "2026-12-22 17:20"),
                          ("RAVI Kumar", "ravi", 62, "2026-12-21 17:03", "2026-12-21 18:05")],
                         [tuple(m[k] for k in ("name", "student", "minutes", "joined", "left")) for m in got["matched"]])
        self.assertEqual(["Priya Iyer"], got["unmatched"])
        records = self.fake.calls("GET", "/v2/conferenceRecords")
        self.assertEqual([dict(pageSize=["100"], filter=['space.name = "spaces/jQCFfuBOdN5z"']),
                          dict(pageSize=["100"], filter=['space.name = "spaces/jQCFfuBOdN5z"'], pageToken=["next/1"])],
                         [r["query"] for r in records])
        self.assertEqual([dict(pageSize=["250"]), dict(pageSize=["250"], pageToken=["more"])],
                         [r["query"] for r in self.fake.calls("GET", f"/v2/{one}/participants")])
        self.assertEqual({"Bearer " + TOKENS[0]}, {r["headers"]["authorization"] for r in self.fake.calls("GET")})
        before = self.send("GET", "teacher/sessions")
        for path, reply, status, code in (
                ("/v2/conferenceRecords", (200, dict(conferenceRecords=[])), 400, "attendance_none"),
                ("/v2/conferenceRecords", (200, {}), 400, "attendance_none"),
                ("/v2/conferenceRecords", (403, dict(error=dict(status="PERMISSION_DENIED"))), 502, "meeting_refused"),
                ("/v2/conferenceRecords", (200, dict(conferenceRecords=[dict(name="spaces/../x")])), 502, "meeting_reply"),
                ("/v2/conferenceRecords", (200, dict(conferenceRecords=[dict(name=one)], nextPageToken="again")), 400, "attendance_large")):
            with self.subTest(reply=str(reply)[:70]):
                self.fake.on("GET", path, reply)
                seen = len(self.fake.seen)
                self.assertEqual(code, self.send("POST", route, status)["code"])
                self.assertLessEqual(len(self.fake.seen) - seen, meetings.CALLS)
                self.assertEqual(before, self.send("GET", "teacher/sessions"))


class Parts(unittest.TestCase):
    def test_every_refusal_has_its_words_in_both_languages(self):
        import re
        for table in ("teacher.en.js", "teacher.hi.js"):
            text = (Path(__file__).resolve().parents[1] / "web" / "strings" / table).read_text()
            words = dict(re.findall(r'"staff\.error\.(\w+)": "(.*)",', text))
            for code, english in meetings.MESSAGES.items():
                with self.subTest(table=table, code=code):
                    self.assertIn(code, words)
                    # The page fills in the same blanks the server's own sentence has.
                    self.assertEqual(set(re.findall(r"\{(\w+)\}", english)), set(re.findall(r"\{(\w+)\}", words[code])))

    def test_provider_timestamps(self):
        for text, expected in (("2022-03-23T06:58:09Z", (2022, 3, 23, 6, 58, 9)), ("2023-10-01T15:01:23.045123456Z", (2023, 10, 1, 15, 1, 23)),
                               ("2026-12-21T17:00:00+05:30", (2026, 12, 21, 11, 30, 0))):
            self.assertEqual(datetime(*expected, tzinfo=timezone.utc), meetings.moment(text))
        for text in ("2022-03-23", "2022-03-23T06:58:09", "2022-13-40T06:58:09Z", "yesterday", "", None, 5, "9" * 5000):
            self.assertIsNone(meetings.moment(text))

    def test_the_helper_script_keeps_the_token_out_of_everything_but_the_terminal(self):
        from scripts import google_meet_consent as consent
        self.assertEqual(meetings.Meet.SCOPE, consent.SCOPE)
        verifier, challenge = consent.pkce()
        self.assertRegex(verifier, r"^[A-Za-z0-9._~-]{43,128}$")
        import hashlib
        self.assertEqual(base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode(), challenge)
        url = parse.urlsplit(consent.consent_url("cid", "http://127.0.0.1:9004", "st", challenge))
        self.assertEqual(("https", "accounts.google.com", "/o/oauth2/v2/auth"), (url.scheme, url.netloc, url.path))
        self.assertEqual(dict(client_id=["cid"], redirect_uri=["http://127.0.0.1:9004"], response_type=["code"],
                              scope=[consent.SCOPE], state=["st"], code_challenge=[challenge],
                              code_challenge_method=["S256"]),
                         parse.parse_qs(url.query))


if __name__ == "__main__":
    unittest.main()
