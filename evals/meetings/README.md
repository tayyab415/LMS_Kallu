# Zoom and Google Meet without an account

Orbit's meeting code had only met a stand-in on this machine. This folder checks it against the providers themselves as far as that goes with no account and no credential.

## What is here

| File | What it does |
|---|---|
| `contract.py` | Downloads Zoom's OpenAPI file for the Meetings API, Google's discovery document for the Meet API and both OAuth metadata documents. Cuts them down to the calls Orbit makes. |
| `contract.json` | The cut-down result, 20 KB. Names, types, limits, scopes, documented refusals and the providers' own example values. Each source has its address and a SHA-256. |
| `probe.py` | Sends Orbit's own requests to the live servers with made-up credentials and records what comes back. |
| `results/` | One probe result per day it was run. Status codes and short error codes only. |

The offline check is `tests/test_meetings_contract.py`. It runs in the normal test suite and reads `contract.json`.

## Run it

```
python -m evals.meetings.contract --fetch    # refresh contract.json from the providers (about 1.3 MB down)
python -m pytest tests/test_meetings_contract.py
python -m evals.meetings.probe               # 25 requests to zoom.us and googleapis.com, a few seconds
```

The downloads land in the ignored `.local/meeting-specs/`. Rerun the first command before a pitch or after a provider announces an API change. If the providers changed a call Orbit uses, the test fails and says which field.

## Sources, read 30 Dec 2026

| Document | Address | SHA-256 |
|---|---|---|
| Zoom Meetings API, OpenAPI 3.0, version 2 | https://developers.zoom.us/api/zoap/meetings/methods | `16948b18…d629af03` |
| Zoom OAuth metadata | https://zoom.us/.well-known/oauth-authorization-server | `876e9e5c…baa35d51` |
| Google Meet REST API v2, discovery revision 20261217 | https://meet.googleapis.com/$discovery/rest?version=v2 | `21f3d73e…e4b94e24` |
| Google OpenID configuration | https://accounts.google.com/.well-known/openid-configuration | `3034a531…45886e88` |

The Zoom file is the one behind the "Download OpenAPI" link on https://developers.zoom.us/docs/api/meetings/. Each SHA-256 is of the document with its keys sorted, because Google serves the same content in a different key order on each download. The full values are in `contract.json`. A second download on the same day rebuilt an identical `contract.json`.

## What the contract test shows

19 tests and 26 subtests. Each runs the adapter itself with its transport replaced by a recorder, so the request checked is the one a provider would receive.

- **Token.** Zoom: `POST https://zoom.us/oauth/token`, client ID and secret in a Basic header, which is the one method Zoom's metadata lists. Google: `POST https://oauth2.googleapis.com/token` with the `refresh_token` grant and the client in the form, both listed in Google's metadata.
- **Requests.** Address, method, path and query parameters, body fields, types and limits for all seven calls: Zoom create, cancel and past participants; Meet create space, list conference records, list participants, list participant sessions.
- **Orbit's limits fit inside the providers'.** A 120 character title against Zoom's 200. 5 to 480 minutes against Zoom's 1 to 1,440. Meeting type 2 is in Zoom's list. Page sizes are the providers' maximums: 300, 100, 250 and 250.
- **Replies.** A reply built from the published fields alone is read correctly, including Zoom's own example participant (259 seconds, read as 4 minutes) and the largest meeting number a 64-bit field allows. An adapter that read an unpublished field would fail.
- **Refusals.** All 16 refusals Zoom documents for its three calls reach the trainer with the status and Zoom's code, and none of Zoom's wording.
- **Scopes.** The scopes the README and the research note tell the operator to add are scopes the definitions list for these calls. One Google scope covers all four Meet calls, and the sign-in script asks for that scope.
- **No delete on Meet.** Google's `spaces` resource has four methods: create, get, patch and endActiveConference. None deletes a space, which is what the README says.

To show the test can fail, I broke the adapter 17 ways, one at a time: a wrong path, host, method name, meeting type, date form, page size, paging name, grant type, filter field, scope, an unpublished body field, a read-only field, and three reads of fields the providers do not publish. The test failed all 17 times.

## What the live probe shows

9 of 9 rows passed on 30 Dec 2026 ([result](results/2026-12-30.json)).

| Provider | Step | Orbit's request got | Control got |
|---|---|---|---|
| Zoom | token | 400 `invalid_client` | 400 `unsupported_grant_type` |
| Google | token | 401 `invalid_client` | 400 `unsupported_grant_type` |
| Zoom | new meeting | 401, code 124 | 404, code 2300 |
| Zoom | cancel meeting | 401, code 124 | 404, code 2300 |
| Zoom | attendance | 401, code 124 | 404, code 2300 (see below) |
| Google | new space | 401 `UNAUTHENTICATED` | 404 |
| Google | attendance, three calls | 401 `UNAUTHENTICATED` each | 404 each |

Reading it:

- **Token rows.** The servers refuse the made-up client. The same request with a grant type that does not exist is refused for its grant type instead. So both servers know the grant type Orbit sends. This matters for Zoom, whose `account_credentials` grant is its own and is missing from its metadata.
- **Call rows.** A known address and method gets "bad token". A misspelt neighbour gets "not found". So each address and method exists at the provider today.
- **In every row** Orbit turned the refusal into the trainer message "did not accept the saved credentials" with the status and code, and changed nothing.

A server that cannot be reached, or does not answer in 8 seconds, is written as a failed row that says "no answer". The run still finishes and saves its result. Two offline tests run the probe against a stand-in for both providers: one that knows the contract's calls and no others, and one that goes silent.

One row is weaker than the rest. Zoom answers "bad token" to any GET under `/past_meetings/{id}/`, whatever the last word is. So the live result shows the start of that address and the method. The last word, `participants`, rests on Zoom's definition alone.

## What this cannot show

- That a meeting is created and its link opens. Nothing here holds a real token.
- What a given account allows: its plan, the scopes on its app, the consent screen, whether a personal Gmail account can use the Meet API.
- What real replies hold beyond the published shape. One example: the host name of a real Zoom join link for this account.
- Anything about attendance data from a real class.

Those need one free Zoom account or one Google account, and about ten minutes of setup in the README.

## What the definitions changed in the code

Reading Zoom's definition of the past participants call led to three changes in `learning/meetings.py`, each with a test:

- Pages of 300 rows, Zoom's maximum, where Orbit used the default of 30. A class of 200 people now takes one call. The earlier research note said the page gave no maximum.
- Zoom's refusal for a free account (400, code 200, "Only available for paid account") now tells the trainer that attendance needs a paid plan. A meeting Zoom has no record of (404, code 3001) now reads as "no attendance yet". Both used to show as a refused request with a number.
- Zoom's page says durations can come back as 0 until a large meeting is processed. A list in which nobody has a second is not saved, and the trainer is told there is no attendance yet.
