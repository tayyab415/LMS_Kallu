"""A stand-in for a meeting provider's HTTP API on this machine, for tests and the browser suites."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
import time
from urllib import parse

MEETING = dict(id=85746065432, join_url="https://us05web.zoom.us/j/85746065432?pwd=aBc.1", topic="x", type=2)


class Fake:
    """One provider's HTTP API. Each planned path answers in turn; its last answer repeats."""

    def __init__(self):
        self.seen, self.plan = [], {}
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def answer(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                path, _, query = self.path.partition("?")
                fake.seen.append(dict(method=self.command, path=path, query=parse.parse_qs(query), body=body,
                                      headers={k.lower(): v for k, v in self.headers.items()}))
                replies = fake.plan.get((self.command, path)) or [(404, dict(code=3001, message="Not planned"))]
                reply = replies.pop(0) if len(replies) > 1 else replies[0]
                if callable(reply):
                    return reply(self)
                status, payload, *wait = reply
                raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                time.sleep(wait[0] if wait else 0)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = do_DELETE = answer

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.handle_error = lambda *_: None  # a caller that gave up waiting
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def on(self, method, path, *replies):
        self.plan[method, path] = list(replies)

    def calls(self, method, path=None):
        return [r for r in self.seen if r["method"] == method and path in (None, r["path"])]


def browser_stand_in():
    """A Zoom the browser suites can switch: POST /control/on, /control/free, /control/down or /control/off.

    The app under test runs in this process and reads its credentials when it calls out, so
    the switch sets or clears them here. "down" keeps the account connected and fails every
    new meeting and every cancellation. "free" is an account on Zoom's free plan: meetings
    work and attendance is refused the way Zoom documents.
    """
    for key in [k for k in os.environ if k.startswith(("ORBIT_ZOOM", "ORBIT_GOOGLE"))]:
        del os.environ[key]  # a browser suite never reaches a real account
    fake = Fake()
    account = dict(ORBIT_ZOOM_ACCOUNT_ID="browser-account", ORBIT_ZOOM_CLIENT_ID="browser-client",
                   ORBIT_ZOOM_CLIENT_SECRET="browser-secret", ORBIT_ZOOM_USER="host@school.example",
                   ORBIT_ZOOM_API=fake.url + "/v2", ORBIT_ZOOM_OAUTH=fake.url)
    person = lambda name, seconds: dict(name=name, duration=seconds, status="in_meeting", user_email="",
                                        join_time="2031-01-08T11:31:00Z", leave_time="2031-01-08T12:10:00Z")
    fake.on("POST", "/oauth/token", (200, dict(access_token="browser-token", token_type="bearer", expires_in=3599)))
    listed = (200, dict(participants=[person("Asha Verma", 2340), person("Ravi K", 1800), person("Priya Iyer", 600)]))
    unpaid = (400, dict(code=200, message="Only available for paid account: browser-account"))
    fake.on("GET", f"/v2/past_meetings/{MEETING['id']}/participants", listed)

    def switch(mode):
        def reply(handler):
            for key in account:
                os.environ.pop(key, None)
            if mode != "off":
                os.environ.update(account)
            working = mode in ("on", "free")
            fake.on("GET", f"/v2/past_meetings/{MEETING['id']}/participants", unpaid if mode == "free" else listed)
            fake.on("POST", "/v2/users/host%40school.example/meetings", (201, MEETING) if working else (500, b"down"))
            fake.on("DELETE", f"/v2/meetings/{MEETING['id']}", (204, b"") if working else (500, b"down"))
            handler.send_response(204)
            handler.end_headers()
        return reply
    for mode in ("on", "free", "down", "off"):
        fake.on("POST", "/control/" + mode, switch(mode))
    return fake
