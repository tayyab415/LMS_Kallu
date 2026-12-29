"""What Zoom's and Google's live servers answer to Orbit's own requests, without an account.

Every credential used here is a made-up word. No meeting is created, nothing is read, and the only
personal-looking value sent is a host address on example.com.

For each call the adapters make, the adapter builds the request itself and sends it to the real
server with a token that is not one. A server that knows the address and the method answers that
the token is bad. The same server answers "not found" to an address it does not know, and that
control is sent beside each call. The pair shows the address and method exist at the provider today.
For the token step, the adapter's own request is refused for its client, while the same request
with a grant type that does not exist is refused for its grant type: the provider knows the grant.

Calls that come second or third in a chain have the earlier steps played from a sample, so each
address is still built by the adapter.

    python -m evals.meetings.probe                  # about 25 requests, a few seconds
    python -m evals.meetings.probe --out FILE       # where to write the result

This cannot show that a meeting is created, that an account's plan or settings allow a call, or
what a real reply holds. Those need an account: research_notes/meeting-integrations.md.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch
from urllib import parse

from learning import meetings

RESULTS = Path(__file__).with_name("results")
FAKE = dict(ORBIT_ZOOM_ACCOUNT_ID="not-an-account", ORBIT_ZOOM_CLIENT_ID="not-a-client", ORBIT_ZOOM_CLIENT_SECRET="not-a-secret",
            ORBIT_ZOOM_USER="nobody@example.com", ORBIT_GOOGLE_CLIENT_ID="not-a-client.apps.googleusercontent.com",
            ORBIT_GOOGLE_CLIENT_SECRET="not-a-secret", ORBIT_GOOGLE_REFRESH_TOKEN="not-a-token", ORBIT_TIMEZONE="Asia/Kolkata")
START = datetime(2031, 1, 8, 11, 30)
RECORD = "conferenceRecords/probe-record"
PERSON = RECORD + "/participants/probe-person"
SAMPLES = {  # earlier steps of the Meet attendance chain, played so the adapter reaches the next address
    r"/v2/conferenceRecords$": dict(conferenceRecords=[dict(name=RECORD)]),
    r"/participants$": dict(participants=[dict(name=PERSON, anonymousUser=dict(displayName="Probe"))]),
}
ZOOM, MEET = meetings.PROVIDERS["zoom"], meetings.PROVIDERS["meet"]
# (provider, step, what the adapter does, sample steps played first, the status and code a known address gives,
#  a neighbouring address that should not exist, what this pair does not show)
LOOSE = ("Zoom answers any GET under /past_meetings/{id}/ this way, whatever the last word is, and 404 to any other "
         "method there. So this shows the start of the address and the method. The last word, participants, rests on "
         "Zoom's published definition alone.")
STEPS = [
    (ZOOM, "new meeting", lambda: ZOOM.create("Probe", START, 60), (), "HTTP 401, 124",
     ("POST", "https://api.zoom.us/v2/users/nobody%40example.com/meetingz"), ""),
    (ZOOM, "cancel meeting", lambda: ZOOM.remove("85746065432"), (), "HTTP 401, 124",
     ("DELETE", "https://api.zoom.us/v2/meetingz/85746065432"), ""),
    (ZOOM, "attendance", lambda: ZOOM.participants("85746065432"), (), "HTTP 401, 124",
     ("GET", "https://api.zoom.us/v2/past_meetingz/85746065432/participants"), LOOSE),
    (MEET, "new space", lambda: MEET.create("Probe", START, 60), (), "HTTP 401, UNAUTHENTICATED",
     ("POST", "https://meet.googleapis.com/v2/spacez"), ""),
    (MEET, "attendance: calls held in the space", lambda: MEET.participants("spaces/probe-space"), (), "HTTP 401, UNAUTHENTICATED",
     ("GET", "https://meet.googleapis.com/v2/conferenceRecordz"), ""),
    (MEET, "attendance: people in a call", lambda: MEET.participants("spaces/probe-space"), (0,), "HTTP 401, UNAUTHENTICATED",
     ("GET", f"https://meet.googleapis.com/v2/{RECORD}/participantz"), ""),
    (MEET, "attendance: one person's visits", lambda: MEET.participants("spaces/probe-space"), (0, 1), "HTTP 401, UNAUTHENTICATED",
     ("GET", f"https://meet.googleapis.com/v2/{PERSON}/participantSessionz"), ""),
]
TOKENS = [  # (provider, the refusal of the adapter's own request, the refusal once the grant type is a made-up one)
    (ZOOM, "HTTP 400, invalid_client", "HTTP 400, unsupported_grant_type"),
    (MEET, "HTTP 401, invalid_client", "HTTP 400, unsupported_grant_type"),
]
live = meetings.send
SILENT = "no answer"  # the server could not be reached, or did not reply in time


def ask(label, method, url, headers, data=None):
    """One live request as a row to keep. A server that does not answer is a row too, never a crash."""
    kept = dict(method=method, address=url.split("?")[0], query=sorted(parse.parse_qs(url.partition("?")[2])), answer=SILENT)
    try:
        status, body = live(label, method, url, headers, data)
    except meetings.ProviderError as failed:
        return kept, failed
    kept["answer"] = meetings.detail(status, body)
    return kept, (status, body)


class Line:
    """Sends through the adapter's own transport and keeps the status and short code of each live reply."""

    def __init__(self, played=(), grant=None):
        self.seen, self.played, self.grant = [], [list(SAMPLES)[i] for i in played], grant

    def __call__(self, label, method, url, headers, data=None):
        address = url.split("?")[0]
        for shape in self.played:
            if re.search(shape, address):
                return 200, json.dumps(SAMPLES[shape]).encode()
        if self.grant and data:
            form = dict(parse.parse_qsl(data.decode()), grant_type=self.grant)
            data = parse.urlencode(form).encode()
        kept, reply = ask(label, method, url, headers, data)
        self.seen.append(kept)
        if isinstance(reply, meetings.ProviderError):
            raise reply  # the adapter words this for the trainer, as it would in the app
        return reply


def attempt(act, line):
    """What Orbit would tell the trainer after one adapter call on this line."""
    meetings.tokens.clear()
    with patch.object(meetings, "send", line):
        try:
            act()
            return dict(code="", says="The call went through, which a made-up credential must never do.")
        except meetings.ProviderError as refused:
            return dict(code=refused.code, says=str(refused))


def run():
    rows = []
    for provider, own, other in TOKENS:
        line, control = Line(), Line(grant="no_such_grant")
        orbit = attempt(provider.token, line)
        attempt(provider.token, control)
        got, changed = (tried.seen[-1] if tried.seen else dict(answer="nothing was sent") for tried in (line, control))
        rows.append(dict(provider=provider.label, step="token", sent=got, expected=own, orbit=orbit,
                         control=dict(what="the same request with a grant type that does not exist", sent=changed, expected=other),
                         passed=got["answer"] == own and changed["answer"] == other and orbit["code"] == "meeting_auth"))
    for provider, step, act, played, known, (method, unknown), loose in STEPS:
        line = Line(played)
        with patch.object(meetings.Provider, "token", lambda self, fresh=False: "not-a-token"):
            orbit = attempt(act, line)
        got = line.seen[-1] if line.seen else dict(answer="nothing was sent")
        beside, _ = ask(provider.label, method, unknown, {"Authorization": "Bearer not-a-token", "Accept": "application/json"})
        rows.append(dict(provider=provider.label, step=step, sent=got, expected=known, orbit=orbit, **(dict(limit=loose) if loose else {}),
                         control=dict(what="a neighbouring address that should not exist", sent=beside, expected="HTTP 404"),
                         passed=got["answer"] == known and beside["answer"].startswith("HTTP 404")
                         and orbit["code"] == "meeting_auth"))
    return rows


def line_count(rows):
    """Requests sent: one for each token row and its control; two for each call (a refused token is tried once more) and one for its control."""
    return sum(2 if r["step"] == "token" else 3 for r in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=RESULTS / f"{date.today().isoformat()}.json")
    out = parser.parse_args().out
    clean = {k: v for k, v in os.environ.items() if not k.startswith("ORBIT_")}  # no override, no real credential
    with patch.dict(os.environ, {**clean, **FAKE}, clear=True):
        rows = run()
    for r in rows:
        print(f"{'pass' if r['passed'] else 'FAIL'}  {r['provider']:<12}{r['step']:<36}{r['sent'].get('method', ''):<7}"
              f"{r['sent']['answer']:<28}control: {r['control']['sent']['answer']}{'  (see limit)' if r.get('limit') else ''}")
    passed = sum(r["passed"] for r in rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(run=date.today().isoformat(), credentials="made-up words; no account", passed=passed,
                                   of=len(rows), requests=line_count(rows), rows=rows),
                              indent=1, ensure_ascii=False) + "\n")
    print(f"{passed} of {len(rows)} passed. Wrote {out}")
    sys.exit(0 if passed == len(rows) else 1)


if __name__ == "__main__":
    main()
