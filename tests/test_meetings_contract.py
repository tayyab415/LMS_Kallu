"""What Orbit sends Zoom and Google Meet, held against what each publishes about its own API.

evals/meetings/contract.json holds the parts of Zoom's OpenAPI file, Google's discovery document
and both OAuth metadata documents that the adapters depend on. evals/meetings/contract.py builds
it, and no account is needed to do so. Each test runs the adapter itself with learning.meetings.send
replaced by a recorder, so the address, method, headers and body checked are the ones a provider
would receive. Replies are built from the published definitions and nothing else, so an adapter
that read a field the provider does not publish would fail here.

This shows the requests have the published shape and the replies are read as published. It cannot
show what an account's own plan, settings or consent allow. evals/meetings/probe.py covers what the
live servers show without an account, and research_notes/meeting-integrations.md says what is left.
"""
import base64
from datetime import datetime
import json
import os
from pathlib import Path
import re
import unittest
from unittest.mock import patch
from urllib import parse

from evals.meetings import probe
from learning import meetings
from scripts import google_meet_consent

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((ROOT / "evals" / "meetings" / "contract.json").read_text())
ZOOM = dict(ORBIT_ZOOM_ACCOUNT_ID="acct-Qq11Zz", ORBIT_ZOOM_CLIENT_ID="client-Ww22Xx", ORBIT_ZOOM_CLIENT_SECRET="secret-Ee33Rr",
            ORBIT_ZOOM_USER="host+classes@school.example")
GOOGLE = dict(ORBIT_GOOGLE_CLIENT_ID="gclient-Tt44Yy.apps.example", ORBIT_GOOGLE_CLIENT_SECRET="gsecret-Uu55Ii",
              ORBIT_GOOGLE_REFRESH_TOKEN="1//refresh-Oo66Pp")
TOKEN = "tok-Aa77Ss"
START = datetime(2031, 1, 8, 11, 30)  # typed in Asia/Kolkata: 06:00 UTC
KINDS = dict(string=str, integer=int, boolean=bool, array=list, object=dict)
WHOLE = dict(int32=31, int64=63)
MOMENT = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)"  # RFC 3339, which both formats are


def wrong(value, shape):
    """Why a value does not fit a published shape. Empty when it fits."""
    found = []
    if "type" in shape and type(value) is not KINDS[shape["type"]]:
        return [f"{value!r} is not {shape['type']}"]
    if "enum" in shape and value not in shape["enum"]:
        found.append(f"{value!r} is not one of {shape['enum']}")
    if type(value) is int:
        bits = WHOLE.get(shape.get("format"))
        if bits and not -2**bits <= value < 2**bits:
            found.append(f"{value} does not fit {shape['format']}")
        if value < shape.get("minimum", value) or value > shape.get("maximum", value):
            found.append(f"{value} is outside {shape.get('minimum')} to {shape.get('maximum')}")
    if type(value) is str:
        if not shape.get("minLength", 0) <= len(value) <= shape.get("maxLength", len(value)):
            found.append(f"{len(value)} characters is outside {shape.get('minLength')} to {shape.get('maxLength')}")
        if "pattern" in shape and not re.search(shape["pattern"], value):
            found.append(f"{value!r} does not match {shape['pattern']}")
        if shape.get("format") in ("date-time", "google-datetime") and not re.fullmatch(MOMENT, value):
            found.append(f"{value!r} is not a date and time")
    return found


def held(start, call, address):
    """The path parameters of an address, once it is the published one for this call. None when it is not."""
    shape = re.sub(r"\\\{\\\+(\w+)\\\}", r"(?P<\1>.+)", re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>[^/]+)", re.escape(call["path"])))
    found = re.fullmatch(re.escape(start) + shape, address)
    return None if not found else {k: parse.unquote(v) for k, v in found.groupdict().items()}


class Wire:
    """Stands where learning.meetings.send is. Keeps each request and answers it."""

    def __init__(self, answer):
        self.seen, self.answer = [], answer

    def __call__(self, label, method, url, headers, data=None):
        parts = parse.urlsplit(url)
        asked = dict(method=method, url=url, address=f"{parts.scheme}://{parts.netloc}{parts.path}",
                     query=parse.parse_qs(parts.query, keep_blank_values=True, strict_parsing=True) if parts.query else {},
                     headers={k.lower(): v for k, v in headers.items()}, data=data)
        self.seen.append(asked)
        status, body = self.answer(asked)
        return status, body if isinstance(body, bytes) else json.dumps(body).encode()


class Case(unittest.TestCase):
    provider, env = "", {}

    def setUp(self):
        clean = {k: v for k, v in os.environ.items() if not k.startswith("ORBIT_")}
        patcher = patch.dict(os.environ, {**clean, **self.env, "ORBIT_TIMEZONE": "Asia/Kolkata"}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        meetings.tokens.clear()
        self.addCleanup(meetings.tokens.clear)
        self.spec = CONTRACT[self.provider]
        self.calls = self.spec["calls"]
        self.adapter = meetings.PROVIDERS[{"zoom": "zoom", "google": "meet"}[self.provider]]
        self.start = self.spec.get("server") or self.spec["root"]

    def wire(self, *replies, **named):
        """A recorder. It answers the token, then each call from its own list or from replies; a last reply repeats."""
        left = dict({name: list(v) for name, v in named.items()}, any=list(replies))

        def answer(asked):
            if asked["address"] == self.spec["token"]["endpoint"]:
                return 200, dict(access_token=TOKEN, token_type="bearer", expires_in=3599)
            name = self.which(asked)
            mine = left.get(name) or left["any"]
            self.assertTrue(mine, f"no reply planned for {name}")
            return mine.pop(0) if len(mine) > 1 else mine[0]
        return Wire(answer)

    def run_on(self, wire, act):
        """(what the adapter returned, the requests it made after its token)"""
        with patch.object(meetings, "send", wire):
            made = act()
        return made, [r for r in wire.seen if r["address"] != self.spec["token"]["endpoint"]]

    def refusal(self, reply, act):
        with patch.object(meetings, "send", self.wire(reply)), self.assertRaises(meetings.ProviderError) as caught:
            act()
        return caught.exception

    def held(self, call, asked):
        """The path parameters of a request, once its address is the published one for this call."""
        return held(self.start, call, asked["address"])

    def which(self, asked):
        """The published call a request is, by method and address. The longest match wins."""
        fits = [name for name, call in self.calls.items() if call["method"] == asked["method"] and self.held(call, asked) is not None]
        self.assertTrue(fits, f"{asked['method']} {asked['address']} is not a call in the contract")
        return max(fits, key=lambda name: len(self.calls[name]["path"]))

    def published(self, name, asked):
        """Check one request against the published call: address, parameters, token. Returns its path parameters."""
        call = self.calls[name]
        self.assertEqual(call["method"], asked["method"], name)
        path = self.held(call, asked)
        self.assertIsNotNone(path, f"{asked['address']} is not {self.start}{call['path']}")
        for key, text in {**path, **{k: v[0] for k, v in asked["query"].items()}}.items():
            self.assertIn(key, call["parameters"], f"{name} has no parameter called {key}")
            rule = call["parameters"][key]
            self.assertEqual("path" if key in path else "query", rule["where"], key)
            if key in asked["query"]:
                self.assertEqual(1, len(asked["query"][key]), key)
            value = text
            if rule["type"] == "integer":
                self.assertRegex(text, r"^(0|[1-9]\d*)$", key)
                value = int(text)
            self.assertEqual([], wrong(value, rule), f"{name}.{key}")
        needed = {k for k, rule in call["parameters"].items() if rule["required"]}
        self.assertLessEqual(needed, set(path) | set(asked["query"]), name)
        self.assertEqual("Bearer " + TOKEN, asked["headers"]["authorization"])
        return path


class ZoomContract(Case):
    provider, env = "zoom", ZOOM

    def sample(self, fields, **over):
        """A reply made of Zoom's own example values, and of nothing its definition does not list."""
        return dict({k: v["example"] for k, v in fields.items() if "example" in v}, **over)

    def link(self, number):
        return f"https://us05web.zoom.us/j/{number}?pwd=aBc.1"

    def failures(self, name):
        """(status, code) for each refusal Zoom documents for a call. A status with no code listed has None."""
        return [(int(status), code) for status, codes in self.calls[name]["replies"].items() if not status.startswith("2")
                for code in codes or [None]]

    def test_the_token_is_asked_for_where_and_how_zoom_publishes(self):
        token = self.spec["token"]
        wire = self.wire()
        with patch.object(meetings, "send", wire):
            self.assertEqual(TOKEN, self.adapter.token())
        (asked,) = wire.seen
        self.assertEqual(("POST", token["endpoint"]), (asked["method"], asked["url"]))
        # Zoom lists one way to prove who the client is: its ID and secret in a Basic header.
        self.assertEqual(["client_secret_basic"], token["methods"])
        self.assertEqual("Basic " + base64.b64encode(b"client-Ww22Xx:secret-Ee33Rr").decode(), asked["headers"]["authorization"])
        self.assertEqual("application/x-www-form-urlencoded", asked["headers"]["content-type"])
        # The grant type is Zoom's own and its metadata does not list it. The live probe shows the
        # token address knows it: evals/meetings/results/.
        self.assertEqual(dict(grant_type=["account_credentials"], account_id=["acct-Qq11Zz"]),
                         parse.parse_qs(asked["data"].decode(), strict_parsing=True))

    def test_the_api_takes_a_bearer_token_at_the_published_address(self):
        self.assertEqual(dict(scheme="bearer", type="http"), self.spec["security"]["openapi_authorization"])
        with patch.dict(os.environ, ORBIT_ZOOM_API=""):
            self.assertEqual(self.spec["server"], self.adapter.api())

    def test_a_new_meeting_is_asked_for_in_the_published_shape(self):
        call = self.calls["create"]
        self.assertEqual(["application/json"], call["sends"]["types"])
        # Orbit's own limits (learning/live.py): a title of 1 to 120 characters and 5 to 480 minutes.
        for title, minutes in (("A", 5), ("न" * 120, 480), ("Thermodynamics, week 3", 60)):
            with self.subTest(minutes=minutes):
                good = self.sample(call["returns"], join_url=self.link(92674392836))
                made, (asked,) = self.run_on(self.wire((201, good)), lambda: self.adapter.create(title, START, minutes))
                path = self.published("create", asked)
                self.assertEqual("host+classes@school.example", path["userId"])
                self.assertEqual("application/json", asked["headers"]["content-type"])
                sent = json.loads(asked["data"])
                for key, value in sent.items():
                    self.assertIn(key, call["sends"]["fields"], f"Zoom's definition has no field called {key}")
                    self.assertEqual([], wrong(value, call["sends"]["fields"][key]), key)
                self.assertLessEqual(set(call["sends"]["required"]), set(sent))
                # 2 is a scheduled meeting, and the start is in the GMT form Zoom describes.
                self.assertEqual(dict(topic=title, type=2, start_time="2031-01-08T06:00:00Z", duration=minutes), sent)
                self.assertEqual(dict(join_url=good["join_url"], meeting_id="92674392836"), made)

    def test_a_new_meeting_is_read_from_the_published_fields_alone(self):
        call, act = self.calls["create"], lambda: self.adapter.create("Class", START, 60)
        self.assertEqual(["201"], [s for s in call["replies"] if s.startswith("2")])
        for key in ("id", "join_url"):
            self.assertEqual([], wrong(self.sample(call["returns"])[key], call["returns"][key]), key)
        # The largest meeting number the published type allows.
        most = self.sample(call["returns"], id=2**63 - 1, join_url=self.link(2**63 - 1))
        self.assertEqual([], wrong(most["id"], call["returns"]["id"]))
        self.assertEqual(str(2**63 - 1), self.run_on(self.wire((201, most)), act)[0]["meeting_id"])
        # Zoom's example link is on a placeholder host. A link that is not Zoom's is never shown to a trainee.
        self.assertEqual("https://example.com/j/11111", self.sample(call["returns"])["join_url"])
        self.assertEqual("meeting_reply", self.refusal((201, self.sample(call["returns"])), act).code)

    def test_every_refusal_zoom_documents_reaches_the_trainer_with_its_code(self):
        acts = dict(create=lambda: self.adapter.create("Class", START, 60), remove=lambda: self.adapter.remove("85746065432"),
                    participants=lambda: self.adapter.participants("85746065432"))
        self.assertEqual(set(acts), set(self.calls))
        seen = 0
        for name, act in acts.items():
            for status, code in self.failures(name):
                with self.subTest(call=name, status=status, code=code):
                    body = dict(message="Words Zoom wrote, which never reach the page.", **({} if code is None else dict(code=code)))
                    why = f"HTTP {status}" + ("" if code is None else f", {code}")
                    seen += 1
                    if name == "remove" and status == 404:
                        # A meeting Zoom no longer has is a meeting cancelled.
                        self.assertTrue(self.run_on(self.wire((status, body)), act)[0])
                        continue
                    refused = self.refusal((status, body), act)
                    named = self.adapter.refusals.get(why) if name == "participants" else None
                    self.assertEqual(named or ("meeting_down" if status == 429 else "meeting_refused"), refused.code)
                    self.assertEqual("" if named else why, refused.extra["detail"])
                    self.assertNotIn("Words", str(refused))
        self.assertGreaterEqual(seen, 15)

    def test_the_refusals_orbit_names_are_ones_zoom_documents_for_attendance(self):
        documented = {f"HTTP {status}, {code}" for status, code in self.failures("participants")}
        self.assertEqual({"HTTP 400, 200": "attendance_plan", "HTTP 404, 3001": "attendance_none"}, self.adapter.refusals)
        self.assertLessEqual(set(self.adapter.refusals), documented)

    def test_a_meeting_is_cancelled_in_the_published_shape(self):
        for number in ("85746065432", str(2**63 - 1)):
            made, (asked,) = self.run_on(self.wire((204, b"")), lambda: self.adapter.remove(number))
            self.assertTrue(made)
            self.assertEqual(dict(meetingId=number), self.published("remove", asked))
            self.assertEqual(({}, None), (asked["query"], asked["data"]))
        self.assertEqual(["204"], [s for s in self.calls["remove"]["replies"] if s.startswith("2")])

    def test_attendance_is_asked_for_and_read_in_the_published_shape(self):
        call = self.calls["participants"]
        row = self.sample(call["row"])
        for key, value in row.items():
            self.assertEqual([], wrong(value, call["row"][key]), key)
        # Zoom publishes two states. One still in the waiting room was not in the class.
        self.assertEqual(["in_meeting", "in_waiting_room"], call["row"]["status"]["enum"])
        waiting = self.sample(call["row"], name="Waiting Wanda", id="", user_email="", status="in_waiting_room")
        first = self.sample(call["returns"], participants=[row])
        last = self.sample(call["returns"], participants=[waiting], next_page_token="")
        made, asked = self.run_on(self.wire((200, first), (200, last)), lambda: self.adapter.participants("85746065432"))
        self.assertEqual(2, len(asked))
        for request in asked:
            self.assertEqual(dict(meetingId="85746065432"), self.published("participants", request))
            self.assertEqual(str(call["parameters"]["page_size"]["maximum"]), request["query"]["page_size"][0])
        self.assertEqual([None, [first["next_page_token"]]], [r["query"].get("next_page_token") for r in asked])
        self.assertIn("next_page_token", call["returns"])
        # Zoom's example person: in from 06:58:09 to 07:02:28 UTC, which is the 259 seconds it gives.
        self.assertEqual([dict(name="Jill Chill", minutes=4, joined="2022-03-23 12:28", left="2022-03-23 12:32")], made)

    def test_the_setup_guide_names_the_scopes_these_calls_need(self):
        needed = {name: set(call["scopes"]) for name, call in self.calls.items()}
        for page in ("README.md", "research_notes/meeting-integrations.md"):
            named = set(re.findall(r"`(meeting:[a-z_:]+)`", (ROOT / page).read_text()))
            for name, scopes in needed.items():
                self.assertTrue(named & scopes, f"{page} names no scope for {name}")
        # The setup steps in the README name nothing else. The research note also discusses Zoom's older scopes.
        self.assertLessEqual(set(re.findall(r"`(meeting:[a-z_:]+)`", (ROOT / "README.md").read_text())),
                             set().union(*needed.values()))


class GoogleContract(Case):
    provider, env = "google", GOOGLE

    def made(self, name, **over):
        """One of Google's published objects with every field filled, from its definition alone."""
        return dict({key: self.value(shape) for key, shape in self.spec["schemas"][name].items()}, **over)

    def value(self, shape):
        if "$ref" in shape:
            return self.made(shape["$ref"])
        if shape["type"] == "array":
            return [self.value(shape["items"])]
        if shape.get("format") == "google-datetime":
            return "2031-01-08T06:00:00Z"
        if "named" in shape:
            return re.sub(r"\{\w+\}", "jQCFfuBOdN5z", shape["named"])
        return shape.get("example") if shape["type"] == "string" and str(shape.get("example", "")).startswith("https://") \
            else dict(string="Asha Verma", integer=1, boolean=False)[shape["type"]]

    def listed(self, name, *rows, after=""):
        """A page of a list, under the field names its published reply has."""
        fields = self.spec["schemas"][self.calls[name]["returns"]]
        (field,) = [k for k, shape in fields.items() if shape.get("type") == "array"]
        self.assertIn("nextPageToken", fields)
        return 200, {field: list(rows), "nextPageToken": after}

    def test_the_token_is_asked_for_where_and_how_google_publishes(self):
        token = self.spec["token"]
        wire = self.wire()
        with patch.object(meetings, "send", wire):
            self.assertEqual(TOKEN, self.adapter.token())
        (asked,) = wire.seen
        self.assertEqual(("POST", token["endpoint"]), (asked["method"], asked["url"]))
        self.assertIn("refresh_token", token["grants"])
        # The client's ID and secret go in the form, one of the two ways Google lists.
        self.assertIn("client_secret_post", token["methods"])
        self.assertNotIn("authorization", asked["headers"])
        self.assertEqual("application/x-www-form-urlencoded", asked["headers"]["content-type"])
        self.assertEqual(dict(grant_type=["refresh_token"], client_id=["gclient-Tt44Yy.apps.example"],
                              client_secret=["gsecret-Uu55Ii"], refresh_token=["1//refresh-Oo66Pp"]),
                         parse.parse_qs(asked["data"].decode(), strict_parsing=True))

    def test_one_scope_covers_every_call_and_the_sign_in_asks_for_it(self):
        self.assertEqual(self.adapter.SCOPE, google_meet_consent.SCOPE)
        for name, call in self.calls.items():
            self.assertIn(self.adapter.SCOPE, call["scopes"], name)
        for page in ("README.md", "research_notes/meeting-integrations.md"):
            self.assertIn(self.adapter.SCOPE, (ROOT / page).read_text(), page)

    def test_a_space_is_asked_for_and_read_in_the_published_shape(self):
        call, fields = self.calls["create"], self.spec["schemas"]["Space"]
        self.assertEqual(("Space", "Space"), (call["sends"], call["returns"]))
        space = self.made("Space")
        made, (asked,) = self.run_on(self.wire((200, space)), lambda: self.adapter.create("Class", START, 60))
        self.assertEqual({}, self.published("create", asked))
        self.assertEqual("application/json", asked["headers"]["content-type"])
        for key in json.loads(asked["data"]):
            self.assertIn(key, fields)
            self.assertNotIn("readOnly", fields[key], f"{key} is set by Google, not by the caller")
        self.assertEqual({}, json.loads(asked["data"]))  # no setting is asked for: Google's defaults apply
        # Google's own examples: the space jQCFfuBOdN5z and the link abc-mnop-xyz.
        self.assertEqual(dict(join_url="https://meet.google.com/abc-mnop-xyz", meeting_id="spaces/jQCFfuBOdN5z"), made)
        self.assertEqual((space["meetingUri"], space["name"]), (made["join_url"], made["meeting_id"]))

    def test_google_publishes_no_call_that_deletes_a_space(self):
        self.assertEqual(["create", "endActiveConference", "get", "patch"], self.spec["space_methods"])
        made, asked = self.run_on(self.wire(), lambda: self.adapter.remove("spaces/jQCFfuBOdN5z"))
        self.assertEqual((False, []), (made, asked))

    def test_attendance_is_asked_for_and_read_in_the_published_shape(self):
        people = self.spec["schemas"]["Participant"]
        kinds = sorted(k for k, shape in people.items() if "$ref" in shape)
        self.assertEqual(["anonymousUser", "phoneUser", "signedinUser"], kinds)  # every kind of person Google publishes
        record = self.made("ConferenceRecord")
        session = self.made("ParticipantSession", startTime="2031-01-08T06:00:00Z", endTime="2031-01-08T06:42:00.250Z")
        for kind in kinds:
            with self.subTest(kind=kind):
                meetings.tokens.clear()
                person = {k: v for k, v in self.made("Participant").items() if k == kind or k not in kinds}
                wire = self.wire(records=[self.listed("records", record, after="page 2/+"), self.listed("records")],
                                 participants=[self.listed("participants", person)], sessions=[self.listed("sessions", session)])
                made, asked = self.run_on(wire, lambda: self.adapter.participants("spaces/jQCFfuBOdN5z"))
                self.assertEqual(["records", "records", "participants", "sessions"], [self.which(r) for r in asked])
                for request in asked:
                    name = self.which(request)
                    path = self.published(name, request)
                    self.assertIn("maximum", self.calls[name]["parameters"]["pageSize"], name)
                    self.assertEqual(str(self.calls[name]["parameters"]["pageSize"]["maximum"]), request["query"]["pageSize"][0])
                    self.assertEqual(None if name == "records" else dict(
                        participants=record["name"], sessions=person["name"])[name], path.get("parent"))
                rule = self.calls["records"]["parameters"]["filter"]
                self.assertIn("space.name", rule["filterable"])
                self.assertIn('space.name = "spaces/NAME"', rule["forms"])
                self.assertEqual(['space.name = "spaces/jQCFfuBOdN5z"'], asked[0]["query"]["filter"])
                self.assertEqual([None, ["page 2/+"], None, None], [r["query"].get("pageToken") for r in asked])
                self.assertEqual([dict(name="Asha Verma", minutes=42, joined="2031-01-08 11:30", left="2031-01-08 12:12")], made)


class Sources(unittest.TestCase):
    def test_the_contract_says_where_each_part_came_from(self):
        hosts = {"zoom-meetings.json": "developers.zoom.us", "zoom-oauth.json": "zoom.us",
                 "google-meet.json": "meet.googleapis.com", "google-oauth.json": "accounts.google.com"}
        self.assertEqual(set(hosts), set(CONTRACT["sources"]))
        for name, source in CONTRACT["sources"].items():
            parts = parse.urlsplit(source["url"])
            self.assertEqual(("https", hosts[name]), (parts.scheme, parts.netloc))
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")
        self.assertRegex(CONTRACT["read"], r"^\d{4}-\d\d-\d\d$")
        self.assertEqual("https://api.zoom.us/v2", CONTRACT["zoom"]["server"])
        self.assertEqual(("https://meet.googleapis.com/", "v2"), (CONTRACT["google"]["root"], CONTRACT["google"]["version"]))

    def test_the_live_probe_sends_every_call_in_the_contract(self):
        for label, name in (("Zoom", "zoom"), ("Google Meet", "google")):
            steps = [s for s in probe.STEPS if s[0].label == label]
            self.assertEqual(len(CONTRACT[name]["calls"]), len(steps), label)
            self.assertEqual(1, sum(t[0].label == label for t in probe.TOKENS), label)
        # Its credentials are made-up words on reserved names, and it never reads a real one.
        self.assertTrue(all(v.startswith(("not-a", "nobody@example.com", "Asia/")) for v in probe.FAKE.values()))
        self.assertEqual({k for p in meetings.PROVIDERS.values() for k in p.keys} | {"ORBIT_TIMEZONE"}, set(probe.FAKE))

    def provider(self, silent=()):
        """Both providers as the probe found them on 30 Dec 2026, for the calls in the contract and no others."""
        zoom, google = CONTRACT["zoom"], CONTRACT["google"]

        def answer(label, method, url, headers, data=None):
            address, mine = url.split("?")[0], zoom if "zoom.us" in url else google
            if any(word in address for word in silent):
                raise meetings.ProviderError(label, "meeting_unreachable", status=504)
            if address == mine["token"]["endpoint"]:
                known = parse.parse_qs(data.decode())["grant_type"][0] in ("account_credentials", "refresh_token")
                return (400 if mine is zoom or not known else 401), json.dumps(
                    dict(error="invalid_client" if known else "unsupported_grant_type")).encode()
            start = mine.get("server") or mine["root"]
            if any(call["method"] == method and held(start, call, address) is not None for call in mine["calls"].values()):
                return 401, json.dumps(dict(code=124) if mine is zoom else dict(error=dict(code=401, status="UNAUTHENTICATED"))).encode()
            return 404, json.dumps(dict(code=2300)).encode() if mine is zoom else b"<!DOCTYPE html>"
        return answer

    def test_the_probe_passes_on_providers_that_know_the_contracts_calls_and_no_others(self):
        with patch.dict(os.environ, probe.FAKE), patch.object(probe, "live", self.provider()):
            rows = probe.run()
        self.assertEqual([True] * 9, [r["passed"] for r in rows])
        self.assertEqual(25, probe.line_count(rows))
        # Every request the adapters built is a call in the contract, and no control is.
        for r in rows[2:]:
            mine = CONTRACT["zoom" if r["provider"] == "Zoom" else "google"]
            known = lambda sent: any(c["method"] == sent["method"] and held(mine.get("server") or mine["root"], c, sent["address"])
                                     is not None for c in mine["calls"].values())
            self.assertEqual((True, False), (known(r["sent"]), known(r["control"]["sent"])), r["step"])

    def test_a_provider_that_does_not_answer_is_a_failed_row_in_the_probe(self):
        for silent, failed in ((("oauth", "/token"), [0, 1]), (("api.zoom.us",), [2, 3, 4]), (("spacez",), [5]),
                               (("zoom", "google"), list(range(9)))):
            with self.subTest(silent=silent):
                with patch.dict(os.environ, probe.FAKE), patch.object(probe, "live", self.provider(silent)):
                    rows = probe.run()
                self.assertEqual(failed, [i for i, r in enumerate(rows) if not r["passed"]])
                quiet = [r for r in rows if probe.SILENT in (r["sent"]["answer"], r["control"]["sent"]["answer"])]
                self.assertEqual(failed, [rows.index(r) for r in quiet])
                for r in quiet:
                    if r["sent"]["answer"] == probe.SILENT:
                        self.assertEqual("meeting_unreachable", r["orbit"]["code"])

    def test_a_value_is_checked_against_a_published_shape(self):
        for value, shape, fits in ((2, dict(type="integer", enum=[1, 2]), True), (5, dict(type="integer", enum=[1, 2]), False),
                                   ("2", dict(type="integer"), False), (True, dict(type="integer"), False),
                                   (1441, dict(type="integer", maximum=1440), False), (0, dict(type="integer", minimum=1), False),
                                   (2**63, dict(type="integer", format="int64"), False), ("x" * 201, dict(type="string", maxLength=200), False),
                                   ("2031-01-08 06:00", dict(type="string", format="date-time"), False),
                                   ("2031-01-08T06:00:00Z", dict(type="string", format="date-time"), True),
                                   ("spaces/a/b", dict(type="string", pattern="^spaces/[^/]+$"), False)):
            self.assertEqual(fits, not wrong(value, shape), (value, shape))


if __name__ == "__main__":
    unittest.main()
