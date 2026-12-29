"""One-time Google sign-in that lets Orbit make Google Meet links for one account.

Run it on the machine where you can open a browser:

    ORBIT_GOOGLE_CLIENT_ID=... ORBIT_GOOGLE_CLIENT_SECRET=... python3 -m scripts.google_meet_consent

It opens Google's consent page, waits on a loopback address of this machine for the answer,
swaps the code for tokens and prints the refresh token to this terminal. Nothing is written to
a file. Put the printed value in ORBIT_GOOGLE_REFRESH_TOKEN where Orbit runs.

The flow is Google's "OAuth 2.0 for desktop apps" with a loopback redirect and PKCE:
https://developers.google.com/identity/protocols/oauth2/native-app
"""
import base64
import getpass
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import secrets
import sys
from urllib import error, parse, request
import webbrowser

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
# Create meeting spaces, and read the spaces and attendance of the ones this app created.
SCOPE = "https://www.googleapis.com/auth/meetings.space.created"
WAIT = 300  # seconds to finish the sign-in


def pkce():
    """(verifier, challenge): the challenge is the URL-safe SHA-256 of the verifier, unpadded."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def consent_url(client, redirect, state, challenge):
    return AUTH + "?" + parse.urlencode(dict(
        client_id=client, redirect_uri=redirect, response_type="code", scope=SCOPE, state=state,
        code_challenge=challenge, code_challenge_method="S256"))


def wait_for_code(server, state):
    """The code Google sends back to this machine, or the reason there is none."""
    found = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # the request line holds the code

        def do_GET(self):
            query = parse.parse_qs(parse.urlsplit(self.path).query)
            if query.get("state") != [state]:
                self.send_error(400)
                return
            found.update(code=query.get("code", [""])[0], error=query.get("error", [""])[0])
            page = "You can close this tab and go back to the terminal.".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

    server.RequestHandlerClass = Handler
    server.timeout = WAIT
    while not found and not server.timeout_hit:
        server.handle_request()
    if not found:
        return None, "no answer within five minutes"
    return found["code"] or None, found["error"]


class Listener(HTTPServer):
    timeout_hit = False

    def handle_timeout(self):
        self.timeout_hit = True


def exchange(client, secret, code, verifier, redirect):
    body = parse.urlencode(dict(client_id=client, client_secret=secret, code=code, code_verifier=verifier,
                                grant_type="authorization_code", redirect_uri=redirect)).encode()
    try:
        with request.urlopen(request.Request(TOKEN, data=body), timeout=10) as reply:
            return json.loads(reply.read(65536))
    except error.HTTPError as refused:
        try:
            said = json.loads(refused.read(65536))
        except ValueError:
            said = {}
        sys.exit(f"Google refused the code (HTTP {refused.code}, {said.get('error', 'no reason given')}).")
    except (OSError, ValueError):
        sys.exit("Google could not be reached, or sent an answer that could not be read.")


def main():
    client = os.environ.get("ORBIT_GOOGLE_CLIENT_ID", "").strip() or input("OAuth client ID: ").strip()
    secret = os.environ.get("ORBIT_GOOGLE_CLIENT_SECRET", "").strip() or getpass.getpass("OAuth client secret: ").strip()
    if not client or not secret:
        sys.exit("Both the client ID and the client secret are needed.")
    server = Listener(("127.0.0.1", 0), BaseHTTPRequestHandler)
    redirect = f"http://127.0.0.1:{server.server_port}"
    verifier, challenge = pkce()
    state = secrets.token_urlsafe(24)
    url = consent_url(client, redirect, state, challenge)
    print("Sign in with the Google account that will host the classes.\nIf no browser opens, open this address yourself:\n\n"
          + url + "\n", file=sys.stderr)
    webbrowser.open(url)
    try:
        code, problem = wait_for_code(server, state)
    finally:
        server.server_close()
    if not code:
        sys.exit(f"No sign-in was completed ({problem or 'no code came back'}).")
    tokens = exchange(client, secret, code, verifier, redirect)
    refresh = tokens.get("refresh_token")
    if not refresh:
        sys.exit("Google sent no refresh token. Remove Orbit's access at myaccount.google.com/permissions and run this again.")
    if SCOPE not in str(tokens.get("scope", "")).split():
        sys.exit("The sign-in did not grant the Google Meet permission. Run this again and leave its box ticked.")
    life = tokens.get("refresh_token_expires_in")
    if isinstance(life, int):
        # Seven days when the consent screen is External and still in Testing.
        print(f"This refresh token stops working in {life // 86400} days ({life} seconds).", file=sys.stderr)
    print("Set this where Orbit runs. It is shown once and saved nowhere:\n", file=sys.stderr)
    print("ORBIT_GOOGLE_REFRESH_TOKEN=" + refresh)


if __name__ == "__main__":
    main()
