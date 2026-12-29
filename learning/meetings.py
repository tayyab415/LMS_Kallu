"""Real meetings at Zoom and Google Meet, once the operator has set that provider's credentials.

Every call made here is sourced in research_notes/meeting-integrations.md. Credentials are read
from the environment when a call is made, and access tokens are kept in memory only. Nothing a
provider sends back is repeated in an error. Microsoft Teams has no adapter: its links stay
placeholders.
"""
from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import threading
import time
from urllib import error, parse, request
from zoneinfo import ZoneInfo

from .learner import InputError

TIMEOUT = 8      # seconds one outbound call may take
LIMIT = 262144   # bytes read from one reply
CALLS = 150      # outbound calls one attendance fetch may make
WEEK = 7 * 24 * 60 * 60
LOCAL = ("127.0.0.1", "localhost", "::1")
MESSAGES = dict(
    meeting_setup="{provider} is not fully set up on this server. Nothing was changed.",
    meeting_unreachable="{provider} did not answer in time. Nothing was changed.",
    meeting_auth="{provider} did not accept the saved credentials ({detail}). Nothing was changed.",
    meeting_refused="{provider} refused the request ({detail}). Nothing was changed.",
    meeting_down="{provider} is not working right now ({detail}). Nothing was changed.",
    meeting_reply="{provider} sent an answer Orbit could not use. Nothing was changed.",
    meeting_zone="ORBIT_TIMEZONE is not a time zone this server knows. Nothing was changed.",
    attendance_none="{provider} has no attendance for this class yet.",
    attendance_large="{provider} has more attendance records for this class than Orbit fetches at once. "
                     "Import the report file instead.")


class ProviderError(InputError):
    """A refusal that names the provider. extra goes to the browser beside the code."""

    def __init__(self, label, code, detail="", status=502):
        super().__init__(MESSAGES[code].format(provider=label, detail=detail), code, status)
        self.extra = dict(provider=label, detail=detail)


class Still(request.HTTPRedirectHandler):
    """A redirect would carry the credentials to another address, so none is followed."""

    def redirect_request(self, *_):
        return None


# No proxy either: the credentials go to the provider's own address or nowhere.
OPENER = request.build_opener(request.ProxyHandler({}), Still)
tokens, lock = {}, threading.Lock()


def now():
    return time.monotonic()


def zone(strict=False):
    """The zone class times are typed in: ORBIT_TIMEZONE, else this machine's own (None)."""
    name = os.environ.get("ORBIT_TIMEZONE", "").strip()
    try:
        return ZoneInfo(name) if name else None
    except (KeyError, ValueError, OSError):
        if strict:
            raise ProviderError("", "meeting_zone", status=500) from None
        return None


def instant(local):
    """A class start as typed, wall-clock with no zone, as a moment in UTC."""
    named = zone(True)
    return (local.replace(tzinfo=named) if named else local.astimezone()).astimezone(timezone.utc)


def base(label, variable, default):
    """Where to send a call. An override must be https, or plain http on this machine for a test."""
    url = os.environ.get(variable, "").strip().rstrip("/") or default
    try:
        parts = parse.urlsplit(url)
        fine = (parts.scheme == "https" or parts.scheme == "http" and parts.hostname in LOCAL) and parts.hostname \
            and not (parts.query or parts.fragment or parts.username or parts.password) and parts.port != 0
    except ValueError:
        fine = False
    if not fine:
        raise ProviderError(label, "meeting_setup", status=500)
    return url


def send(label, method, url, headers, data=None):
    """(status, body). One call: no redirect, TIMEOUT seconds in all, at most LIMIT bytes read."""
    end = time.monotonic() + TIMEOUT
    try:
        try:
            reply = OPENER.open(request.Request(url, data=data, method=method, headers=headers), timeout=TIMEOUT)
        except error.HTTPError as refused:
            reply = refused
        with reply:
            status, body = reply.code if isinstance(reply, error.HTTPError) else reply.status, b""
            while len(body) <= LIMIT:
                # The socket timeout covers one read. This covers a reply sent a few bytes at a time.
                if time.monotonic() > end:
                    raise TimeoutError
                chunk = reply.read1(65536) if hasattr(reply, "read1") else reply.read(LIMIT + 1 - len(body))
                if not chunk:
                    break
                body += chunk
    except Exception:
        # Refused, reset, timed out, cut short or not HTTP at all. The cause can name the URL: not kept.
        raise ProviderError(label, "meeting_unreachable", status=504) from None
    if len(body) > LIMIT:
        raise ProviderError(label, "meeting_reply")
    return status, body


def read(label, body):
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        data = None
    if type(data) is not dict:
        raise ProviderError(label, "meeting_reply")
    return data


def detail(status, body):
    """The HTTP status and the provider's own short error code. Never its free text."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        data = None
    found = data if type(data) is dict else {}
    nested = found.get("error") if type(found.get("error")) is dict else {}
    for value in (found.get("code"), nested.get("status"), found.get("error")):
        if type(value) is int and 0 <= value < 10**6 or type(value) is str and re.fullmatch(r"[A-Za-z_]{1,40}", value):
            return f"HTTP {status}, {value}"
    return f"HTTP {status}"


def link(label, url, host, exact=False):
    """A join link is shown to students: https, on the provider's own host, with nothing hidden in it."""
    try:
        parts = parse.urlsplit(url) if type(url) is str and re.fullmatch(r"[!-\[\]-~]{1,500}", url) else None
        name = parts.hostname if parts else None
        fine = (parts.scheme == "https" and parts.netloc.lower() in (name, f"{name}:443")
                and (name == host or not exact and name.endswith("." + host)))
    except (ValueError, AttributeError, TypeError):
        fine = False
    if not fine:
        raise ProviderError(label, "meeting_reply")
    return url


def moment(text):
    """A provider timestamp (RFC 3339, any number of decimals) as an aware time, or None."""
    found = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d{1,12})?(Z|[+-]\d\d:\d\d)", text) \
        if type(text) is str else None
    try:
        return found and datetime.fromisoformat(found[1] + found[2].replace("Z", "+00:00"))
    except ValueError:
        return None


def shown(when):
    return when.astimezone(zone()).strftime("%Y-%m-%d %H:%M") if when else ""


class Provider:
    """One meeting provider. Subclasses say how to get a token and what each call looks like."""

    id = label = host = ""
    keys = ()

    def secrets(self):
        return [os.environ.get(k, "").strip() for k in self.keys]

    def configured(self):
        return all(self.secrets())

    def partly(self):
        """Some values set and others missing: an operator's mistake, not a choice to simulate."""
        return any(self.secrets()) and not self.configured()

    def fail(self, code, text="", status=502):
        raise ProviderError(self.label, code, text, status)

    def token(self, fresh=False):
        """An access token, asked for again a minute before it runs out or when one was refused."""
        if not self.configured():
            self.fail("meeting_setup", status=500)
        mark = hashlib.sha256("\0".join(self.secrets()).encode()).hexdigest()
        with lock:
            held = tokens.get(self.id)
            if not fresh and held and held[0] == mark and now() < held[2] - 60:
                return held[1]
            tokens.pop(self.id, None)
            status, body = self.grant()
            if status in (400, 401, 403):
                self.fail("meeting_auth", detail(status, body))
            if status != 200:
                self.fail("meeting_down", detail(status, body))
            data = read(self.label, body)
            token, life = data.get("access_token"), data.get("expires_in")
            # It goes into a header, so it must be one line of plain characters.
            if type(token) is not str or not re.fullmatch(r"[!-~]{1,4096}", token):
                self.fail("meeting_reply")
            life = min(life, 3600) if type(life) in (int, float) and life > 0 else 0
            tokens[self.id] = (mark, token, now() + life)
            return token

    def call(self, method, url, body=None, *, budget=None):
        """(status, body) of one authorised call. A refused token is replaced once."""
        for fresh in (False, True):
            if budget is not None:
                if budget[0] <= 0:
                    self.fail("attendance_large", status=400)
                budget[0] -= 1
            headers = {"Authorization": "Bearer " + self.token(fresh), "Accept": "application/json"}
            if body is not None:
                headers["Content-Type"] = "application/json"
            status, reply = send(self.label, method, url, headers,
                                 None if body is None else json.dumps(body).encode())
            if status != 401:
                break
        if status == 401:
            tokens.pop(self.id, None)
            self.fail("meeting_auth", detail(status, reply))
        if status == 429 or status >= 500:
            self.fail("meeting_down", detail(status, reply))
        return status, reply

    def get(self, url, budget):
        status, reply = self.call("GET", url, budget=budget)
        if status != 200:
            self.fail("meeting_refused", detail(status, reply))
        return read(self.label, reply)

    def pages(self, url, field, budget, token="pageToken", following="nextPageToken"):
        """Every row of a paged list. The call budget ends a list that never stops."""
        rows, after, join = [], "", "&" if "?" in url else "?"
        while True:
            data = self.get(url + (f"{join}{token}={parse.quote(after, safe='')}" if after else ""), budget)
            page = data.get(field, [])
            if type(page) is not list:
                self.fail("meeting_reply")
            rows += [r for r in page if type(r) is dict]
            after = data.get(following)
            if not after:
                return rows
            if type(after) is not str or len(after) > 2000:
                self.fail("meeting_reply")

    def rows(self, people):
        """Rows as the attendance table keeps them: name, whole minutes, first join, last leave."""
        rows = [dict(name=p["name"], minutes=round(p["seconds"] / 60), joined=shown(p["joined"]),
                     left=shown(p["left"])) for p in people]
        if any(r["minutes"] > WEEK // 60 for r in rows):
            self.fail("meeting_reply")
        return rows


def renamed(people):
    """One row per person where one account came back under another name.

    people is keyed by (account, name). Names on one account that were never in the meeting at
    the same moment are one person who changed their name, shown as "First name (Later name)",
    the form Zoom itself uses. Names on one account at the same moment are two people sharing
    it, and stay apart. With no account, or no times to compare, the name alone decides.
    """
    groups = {}
    for (who, name), p in people.items():
        groups.setdefault(who or ("", name), []).append(p)  # in the order Zoom listed them
    out = []
    for group in groups.values():
        timed = all(p["joined"] and p["left"] for p in group)
        group = sorted(group, key=lambda p: p["joined"]) if timed else group
        apart = timed and all(a["left"] <= b["joined"] for a, b in zip(group, group[1:]))
        if len(group) == 1 or not apart:
            out += group
            continue
        first, later = group[0]["name"], ", ".join(p["name"] for p in group[1:])
        out.append(dict(name=f"{first} ({later})"[:120], seconds=sum(p["seconds"] for p in group),
                        joined=group[0]["joined"], left=max(p["left"] for p in group)))
    return out


class Zoom(Provider):
    """A Server-to-Server OAuth app on one Zoom account."""

    id, label, host = "zoom", "Zoom", "zoom.us"
    keys = ("ORBIT_ZOOM_ACCOUNT_ID", "ORBIT_ZOOM_CLIENT_ID", "ORBIT_ZOOM_CLIENT_SECRET", "ORBIT_ZOOM_USER")

    def api(self):
        return base(self.label, "ORBIT_ZOOM_API", "https://api.zoom.us/v2")

    def grant(self):
        account, client, secret, _ = self.secrets()
        return send(self.label, "POST", base(self.label, "ORBIT_ZOOM_OAUTH", "https://zoom.us") + "/oauth/token", {
            "Authorization": "Basic " + base64.b64encode(f"{client}:{secret}".encode()).decode(),
            "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
        }, parse.urlencode(dict(grant_type="account_credentials", account_id=account)).encode())

    def create(self, title, start, minutes):
        # Zoom's page on Server-to-Server apps: "you must provide a userId or email address", not "me".
        host = parse.quote(self.secrets()[3], safe="")
        status, reply = self.call("POST", f"{self.api()}/users/{host}/meetings", dict(
            topic=title, type=2, start_time=instant(start).strftime("%Y-%m-%dT%H:%M:%SZ"), duration=minutes))
        if status not in (200, 201):
            self.fail("meeting_refused", detail(status, reply))
        data = read(self.label, reply)
        number = data.get("id")
        if type(number) is not int or not 0 < number < 2**63:
            self.fail("meeting_reply")
        return dict(join_url=link(self.label, data.get("join_url"), self.host), meeting_id=str(number))

    def remove(self, meeting):
        """True once the meeting is gone at Zoom. One that is already gone counts."""
        status, reply = self.call("DELETE", f"{self.api()}/meetings/{parse.quote(meeting, safe='')}")
        if status not in (200, 204, 404):
            self.fail("meeting_refused", detail(status, reply))
        return True

    def participants(self, meeting):
        """One row per person from the latest time this meeting ran. Needs a paid Zoom plan."""
        budget, people = [CALLS], {}
        rows = self.pages(f"{self.api()}/past_meetings/{parse.quote(meeting, safe='')}/participants",
                          "participants", budget, "next_page_token", "next_page_token")
        for r in rows:
            name, seconds = r.get("name"), r.get("duration")
            if type(name) is not str or not name.strip() or r.get("status") == "in_waiting_room":
                continue
            if type(seconds) is not int or not 0 <= seconds <= WEEK:
                self.fail("meeting_reply")
            # Someone who left and came back has one row per visit. Two people can share a display
            # name, so the email or account ID Zoom gives keeps them apart. Neither is kept.
            who = next((r[k] for k in ("user_email", "id") if type(r.get(k)) is str and r[k]), "")
            p = people.setdefault((who.casefold(), name.strip().casefold()),
                                  dict(name=name.strip()[:120], seconds=0, joined=None, left=None))
            joined, left = moment(r.get("join_time")), moment(r.get("leave_time"))
            p["seconds"] += seconds
            p["joined"] = min(filter(None, (p["joined"], joined)), default=None)
            p["left"] = max(filter(None, (p["left"], left)), default=None)
        return self.rows(renamed(people))


class Meet(Provider):
    """One Google account, through an OAuth client and a refresh token from scripts/google_meet_consent.py."""

    id, label, host = "meet", "Google Meet", "meet.google.com"
    keys = ("ORBIT_GOOGLE_CLIENT_ID", "ORBIT_GOOGLE_CLIENT_SECRET", "ORBIT_GOOGLE_REFRESH_TOKEN")
    SCOPE = "https://www.googleapis.com/auth/meetings.space.created"

    def api(self):
        return base(self.label, "ORBIT_GOOGLE_API", "https://meet.googleapis.com") + "/v2"

    def grant(self):
        client, secret, refresh = self.secrets()
        return send(self.label, "POST", base(self.label, "ORBIT_GOOGLE_OAUTH", "https://oauth2.googleapis.com") + "/token", {
            "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
        }, parse.urlencode(dict(client_id=client, client_secret=secret, refresh_token=refresh,
                                grant_type="refresh_token")).encode())

    def create(self, title, start, minutes):
        """A meeting space. Google keeps no title or time for one: it is a room with a link."""
        status, reply = self.call("POST", self.api() + "/spaces", {})
        if status != 200:
            self.fail("meeting_refused", detail(status, reply))
        data = read(self.label, reply)
        name = data.get("name")
        if type(name) is not str or not re.fullmatch(r"spaces/[A-Za-z0-9_-]{1,128}", name):
            self.fail("meeting_reply")
        return dict(join_url=link(self.label, data.get("meetingUri"), self.host, exact=True), meeting_id=name)

    def remove(self, meeting):
        """False: the Meet API has no call that deletes a space, so the link goes on working."""
        return False

    def participants(self, meeting):
        """One row per person across every call held in this class's space, from their own sessions."""
        if not re.fullmatch(r"spaces/[A-Za-z0-9_-]{1,128}", meeting):
            self.fail("meeting_reply")
        budget, people = [CALLS], {}
        records = self.pages(f"{self.api()}/conferenceRecords?pageSize=100&filter="
                             + parse.quote(f'space.name = "{meeting}"', safe=""), "conferenceRecords", budget)
        named = lambda r, shape: type(r.get("name")) is str and re.fullmatch(shape, r["name"])
        for record in records:
            if not named(record, r"conferenceRecords/[A-Za-z0-9_-]{1,200}"):
                self.fail("meeting_reply")
            for r in self.pages(f"{self.api()}/{record['name']}/participants?pageSize=250", "participants", budget):
                if not named(r, r"conferenceRecords/[A-Za-z0-9_-]{1,200}/participants/[A-Za-z0-9_-]{1,200}"):
                    self.fail("meeting_reply")
                user = next((r[k] for k in ("signedinUser", "anonymousUser", "phoneUser") if type(r.get(k)) is dict), {})
                name = user.get("displayName")
                if type(name) is not str or not name.strip():
                    continue
                # A signed-in person keeps one ID across calls. Anyone else is one person per call.
                who = user.get("user") if type(user.get("user")) is str and user["user"] else r["name"]
                p = people.setdefault(who, dict(name=name.strip()[:120], seconds=0, joined=None, left=None))
                for s in self.pages(f"{self.api()}/{r['name']}/participantSessions?pageSize=250",
                                    "participantSessions", budget):
                    joined, left = moment(s.get("startTime")), moment(s.get("endTime"))
                    if not joined or not left:
                        continue  # still in the call
                    if not 0 <= (left - joined).total_seconds() <= WEEK:
                        self.fail("meeting_reply")
                    p["seconds"] += (left - joined).total_seconds()
                    p["joined"] = min(filter(None, (p["joined"], joined)))
                    p["left"] = max(filter(None, (p["left"], left)))
        return self.rows(p for p in people.values() if p["joined"])


PROVIDERS = {p.id: p for p in (Zoom(), Meet())}


def status():
    """Which providers make real meetings on this server. Booleans only."""
    return {key: p.configured() for key, p in PROVIDERS.items()}


def adapter(provider):
    """The provider's adapter when its credentials are set, else None: a placeholder link.

    Credentials that are only partly set are refused, so a half-finished setup cannot pass for a choice.
    """
    p = PROVIDERS.get(provider)
    if p and p.partly():
        p.fail("meeting_setup", status=500)
    return p if p and p.configured() else None
