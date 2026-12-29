# Zoom and Google Meet: can Orbit make real meetings?

Internal note. Read from the providers' own pages on 29 Dec 2026. Every claim has its page beside it. "Unverified" marks what a page did not say or what I could not open.

**No real meeting has been made.** No account or credential exists on the build machine. The code follows the pages below, and `tests/test_meetings.py` checks it against a stand-in for each provider on the local machine.

On 30 Dec 2026 the code was checked against the providers as far as that goes without an account: against Zoom's and Google's machine-readable API definitions, and against the live servers with made-up credentials. See [Checked without an account](#checked-without-an-account).

## Short answer

| | Zoom | Google Meet |
|---|---|---|
| Create a real meeting from the server | Yes, on a free Basic account, per Zoom's reference and a Zoom staff answer | Yes with a Workspace account. A personal Gmail account is unverified |
| What the free tier costs you | 40 minutes per meeting, 100 people | Unverified for the API |
| Read attendance by API | Needs Pro or higher | The API has it. Which account types get records is unverified |
| Cancel the meeting by API | Yes | No. The API has no delete for a meeting space |
| Sign-in | None. Three values from a Zoom app | One browser consent, then a refresh token |
| In Orbit | Built: create, cancel, fetch attendance | Built: create, fetch attendance. Deleting a class leaves the link working |

Microsoft Teams is out of scope. Its links stay simulated and labelled.

## Zoom

### App type

Use a Server-to-Server OAuth app. Zoom describes it as two-legged OAuth that "does not require user interaction for authentication or authorization". One Zoom account owns the app, and the server asks for a token with the app's own credentials. [Server-to-Server OAuth](https://developers.zoom.us/docs/internal-apps/s2s-oauth/)

The other app types need a person to click through a consent page for each Zoom user. That fits a marketplace app. It does not fit one institute running its own classes.

### Token call

`POST https://zoom.us/oauth/token` with `grant_type=account_credentials` and `account_id`. The header is `Authorization: Basic base64(client_id:client_secret)`. The reply holds `access_token` and `expires_in`. The token lasts one hour. There is no refresh token, so the server asks again. [Server-to-Server OAuth](https://developers.zoom.us/docs/internal-apps/s2s-oauth/)

### Create a meeting

`POST https://api.zoom.us/v2/users/{userId}/meetings` with a JSON body. Orbit sends `topic`, `type: 2` (a scheduled meeting), `start_time` and `duration` in minutes. A success is HTTP 201 with `id` (an int64 meeting number) and `join_url`. [Meetings API](https://developers.zoom.us/docs/api/meetings/), same text as [markdown](https://developers.zoom.us/docs/api/meetings.md)

- Scope: `meeting:write:meeting:admin` (granular), or the older `meeting:write:admin`. Same page.
- Limit: 100 create requests a day per host. Same page.
- `start_time` takes GMT as `yyyy-MM-ddTHH:mm:ssZ`, or local time with a `timezone` field. A start in the past becomes "now". Same page. Orbit sends GMT.
- `{userId}`: the page on API use says of Server-to-Server apps, "You wouldn't use the me keyword with this app type; you must provide a userId or email address." [Using Zoom APIs](https://developers.zoom.us/docs/api/using-zoom-apis/) Orbit therefore requires `ORBIT_ZOOM_USER` and never sends `me`.
- Base URL: `https://api.zoom.us/v2` works for every region. [Using Zoom APIs](https://developers.zoom.us/docs/api/using-zoom-apis/)

### Free Basic account

- Create by API: the create page lists no plan under Prerequisites. A Zoom staff member wrote on the developer forum in December 2022 that "the endpoints that do not have prerequisites, can be called by users with free basic plans". [Forum thread](https://devforum.zoom.us/t/available-oauth-scopes-for-basic-account/80288) That is a forum answer, four years old. Not tested here.
- 40 minutes per meeting, up to 100 people. [Zoom, free video conferencing](https://www.zoom.com/en/products/virtual-meetings/features/free-video-conferencing/), [Zoom, small business meetings](https://www.zoom.com/en/small-business/meetings/)
- Attendance by API: no. See the next section.
- Cloud recording: paid plans only. "All plans offer local recording on your computer, while paid plans offer the additional option of cloud recording." [Zoom, small business meetings](https://www.zoom.com/en/small-business/meetings/) The free-plan page also lists cloud recording with 5 GB in a general feature list, which reads as a paid feature but does not say so. Treat free cloud recording as unverified.
- The recordings API was not read for this note. Orbit does not call it. Unverified.
- Zoom's Help Center pages (support.zoom.com) would not load without a browser. Nothing here rests on them.

### Past meeting participants

`GET /past_meetings/{meetingId}/participants`. Prerequisite: "A paid account with a Pro plan or higher." Scope `meeting:read:list_past_participants:admin`. Each row has `name`, `user_email`, `join_time`, `leave_time`, `duration` in seconds and `status`. A person who leaves and returns gets a new row. Pages hold 30 rows by default, 300 at most, and chain through `next_page_token`. A free account gets HTTP 400 with error code 200, "Only available for paid account". A meeting ID returns the latest time that meeting ran. [Meetings API](https://developers.zoom.us/docs/api/meetings/)

Correction, 30 Dec 2026: this note first said the page gave no maximum page size. Zoom's OpenAPI file gives `page_size` a maximum of 300, and Orbit now asks for 300.

Three more points from the same definition. The `next_page_token` expires after 15 minutes. "By default, this endpoint does not return participant data for meetings with only one participant", so a trainer testing alone sees no attendance unless the account setting "Show one person meetings and webinars on Dashboard and Reports" is on. And "If participant durations are returned as `0`, the request may have been made before processing completed. Wait briefly and retry." Source: the `GET /past_meetings/{meetingId}/participants` operation in [Zoom's OpenAPI file](https://developers.zoom.us/api/zoap/meetings/methods).

There is a second call, `GET /report/meetings/{meetingId}/participants`, with scope `report:read:list_meeting_participants:admin`. It also needs "A Pro or a higher plan" and carries Zoom's heaviest rate limit label. Orbit uses the first call. Same page.

### Delete a meeting

`DELETE /meetings/{meetingId}`. HTTP 204 on success, 404 if it is already gone. Scope `meeting:delete:meeting:admin`. [Meetings API](https://developers.zoom.us/docs/api/meetings/)

### What the operator creates and pastes

Steps from [Create a Server-to-Server OAuth app](https://developers.zoom.us/docs/internal-apps/create/):

1. Sign in at marketplace.zoom.us with the Zoom account that will host the classes. It must be the account owner or an admin.
2. Open **Develop**, then **Build App**, and choose **Server-to-Server OAuth app**. Give it a name.
3. On **App credentials**, copy three values: Account ID, Client ID and Client Secret.
4. On **Information**, fill in the company name and a developer contact. Zoom will not activate the app without them.
5. On **Scopes**, add `meeting:write:meeting:admin` and `meeting:delete:meeting:admin`. On a Pro plan or higher, also add `meeting:read:list_past_participants:admin` for attendance.
6. On **Activation**, activate the app. A token cannot be issued before this.
7. Where Orbit runs, set `ORBIT_ZOOM_ACCOUNT_ID`, `ORBIT_ZOOM_CLIENT_ID` and `ORBIT_ZOOM_CLIENT_SECRET` to the three values, and `ORBIT_ZOOM_USER` to the host's Zoom sign-in email. Restart Orbit.

## Google Meet

### Two ways to get a link

**Meet REST API, `spaces.create`.** `POST https://meet.googleapis.com/v2/spaces` with an empty JSON object. The reply is a Space with `name` (`spaces/{id}`), `meetingUri` (`https://meet.google.com/abc-mnop-xyz`) and `meetingCode`. Scope `https://www.googleapis.com/auth/meetings.space.created`. [spaces.create](https://developers.google.com/workspace/meet/api/reference/rest/v2/spaces/create), [Space](https://developers.google.com/workspace/meet/api/reference/rest/v2/spaces)

A space is a room with a link. It has no title and no start time. Its methods are create, get, patch and endActiveConference. There is no delete. [Space](https://developers.google.com/workspace/meet/api/reference/rest/v2/spaces) A meeting code generally expires 365 days after its last use. [Meet REST API overview](https://developers.google.com/workspace/meet/api/guides/overview)

**Calendar API, `events.insert`.** Send an event with `conferenceData.createRequest` and the query parameter `conferenceDataVersion=1`. The Meet link is made in the background, so the first reply can say `pending` and the caller reads the event again. [Create events](https://developers.google.com/workspace/calendar/api/guides/create-events), [events.insert](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert) This puts the class on the host's calendar at the right time, and deleting the event removes it. It needs a calendar scope, and attendance would still come from the Meet API.

Orbit uses `spaces.create`. One call returns the link at once, and the same scope reads attendance for the spaces Orbit made.

### Personal Gmail or Workspace

- Meet REST API: Google's quickstart lists "A Google Workspace account with Google Meet enabled" as a prerequisite. [Python quickstart](https://developers.google.com/workspace/meet/api/guides/quickstart/python) No page I read says a personal Gmail account is refused, and none says it works. **Unverified. Plan on Workspace.**
- Calendar API: the guide names three conference types, with `eventHangout` for consumers and `hangoutsMeet` for Google Meet, and says to read `allowedConferenceSolutionTypes` for the calendar. [Create events](https://developers.google.com/workspace/calendar/api/guides/create-events) Whether a personal Gmail calendar allows `hangoutsMeet` today is unverified.

### OAuth client, scopes and service accounts

- "For Meet REST API, you can only authenticate using user authentication." A service account works only through domain-wide delegation, where a Workspace admin lets it act as a user. A service account on its own cannot create a space. [Authenticate and authorize](https://developers.google.com/workspace/meet/api/guides/authenticate-authorize)
- Scope: `meetings.space.created`, which Google classes as sensitive. It covers creating spaces and reading the spaces, conference records and participants of spaces this app created. Same page, and [Work with conferences](https://developers.google.com/workspace/meet/api/guides/conferences).
- Client type: **Desktop app**, as in Google's quickstart. The consent runs once in a browser with a loopback redirect to `http://127.0.0.1:port` and PKCE. Google always returns a refresh token to an installed app. [OAuth for desktop apps](https://developers.google.com/identity/protocols/oauth2/native-app)
- Each later token: `POST https://oauth2.googleapis.com/token` with `client_id`, `client_secret`, `refresh_token` and `grant_type=refresh_token`. [OAuth for web server apps, refreshing a token](https://developers.google.com/identity/protocols/oauth2/web-server)

### How long the refresh token lasts

- A project whose consent screen is External and in "Testing" gets "a refresh token expiring in 7 days". [Using OAuth 2.0](https://developers.google.com/identity/protocols/oauth2) Testing also limits the app to 100 listed test users. [Manage app audience](https://support.google.com/cloud/answer/15549945)
- An Internal audience (a Workspace organisation's own project) has no publishing status and no 7-day limit. Same page.
- A Personal audience is limited to the one Google account that made the app. It is "not subject to the OAuth user cap or 7-day test user token expiration". It cannot be changed later. Same page.
- Any refresh token stops working if it is unused for six months or the user revokes it. [Using OAuth 2.0](https://developers.google.com/identity/protocols/oauth2)

So for a demo that must keep working past a week, use Internal on Workspace, or Personal. An External app in Testing needs the consent script run again every 7 days.

### Attendance

1. `GET /v2/conferenceRecords?filter=space.name = "spaces/{id}"` lists each call held in the space. An app with only `meetings.space.created` sees calls in the spaces it created. [conferenceRecords.list](https://developers.google.com/workspace/meet/api/reference/rest/v2/conferenceRecords/list), [Work with conferences](https://developers.google.com/workspace/meet/api/guides/conferences)
2. `GET /v2/{conferenceRecord}/participants` lists people. Each has `signedinUser`, `anonymousUser` or `phoneUser` with a `displayName`, plus `earliestStartTime` and `latestEndTime`. Up to 250 a page. [participants.list](https://developers.google.com/workspace/meet/api/reference/rest/v2/conferenceRecords.participants/list), [Participant](https://developers.google.com/workspace/meet/api/reference/rest/v2/conferenceRecords.participants)
3. `GET /v2/{participant}/participantSessions` lists each join with `startTime` and `endTime`. Orbit adds these up, so time away between two joins does not count. [participantSessions.list](https://developers.google.com/workspace/meet/api/reference/rest/v2/conferenceRecords.participants.participantSessions/list)

Google deletes a conference record 30 days after the call ends. [ConferenceRecord](https://developers.google.com/workspace/meet/api/reference/rest/v2/conferenceRecords) Fetch attendance within that month.

Account type: the reference pages name no edition for these calls. Meet's own emailed attendance report is a different feature and needs editions such as Business Plus or Education Plus. [Track attendance in Google Meet](https://support.google.com/meet/answer/10090454) Whether the API returns records for a personal account is unverified.

Google's overview says the API "isn't intended for performance tracking or user evaluation within your domain". [Meet REST API overview](https://developers.google.com/workspace/meet/api/guides/overview) Attendance at a class is a fair reading. Grading people on it would not be.

### Recordings

Recording needs a paid edition: Business Standard or Plus, Essentials, the Enterprise editions, Education Plus, the Teaching and Learning Upgrade, Workspace Individual, or Google One with 2 TB or more. [Record a video meeting](https://support.google.com/meet/answer/9308681) Files land in the organiser's Drive. The API lists them, and downloading needs a restricted Drive scope. [Authenticate and authorize](https://developers.google.com/workspace/meet/api/guides/authenticate-authorize), [Work with artifacts](https://developers.google.com/workspace/meet/api/guides/artifacts) Orbit does not call any of this.

### Quota

`spaces.create` allows 10 calls a minute per user and 100 per project. [Usage limits](https://developers.google.com/workspace/meet/api/guides/limits)

### What the operator creates and pastes

Steps from the [Python quickstart](https://developers.google.com/workspace/meet/api/guides/quickstart/python) and [Configure OAuth consent](https://developers.google.com/workspace/guides/configure-oauth-consent):

1. Sign in to console.cloud.google.com with the Google account that will host the classes. Create a project.
2. Open **APIs & Services**, then **Library**. Enable **Google Meet REST API**.
3. Open **Google Auth Platform**, then **Branding**. Enter an app name and a support email.
4. Under **Audience**, choose **Internal** on a Workspace account. Otherwise choose **Personal** if the console offers it. If you must choose **External**, add your own address under **Test users** and expect to repeat step 7 every 7 days.
5. Under **Data Access**, add the scope `https://www.googleapis.com/auth/meetings.space.created`.
6. Open **Clients**, click **Create Client**, choose **Desktop app** and create it. Copy the Client ID and Client secret.
7. On a machine with a browser, run `python3 -m scripts.google_meet_consent` with `ORBIT_GOOGLE_CLIENT_ID` and `ORBIT_GOOGLE_CLIENT_SECRET` set. Sign in, allow the Google Meet permission, and copy the refresh token it prints.
8. Where Orbit runs, set `ORBIT_GOOGLE_CLIENT_ID`, `ORBIT_GOOGLE_CLIENT_SECRET` and `ORBIT_GOOGLE_REFRESH_TOKEN`. Restart Orbit.

The Personal option and its one-step setup page are described on Google's audience page. I have not seen the console screen, so the exact labels in steps 3 to 6 are unverified.

## What Orbit does with this

Code in `learning/meetings.py`, routes in `learning/live.py`.

- **Credentials** come from environment variables, read when a call is made. Tokens stay in memory. Nothing a provider sends is copied into an error, a log or the database, apart from the join link and the meeting ID.
- **Connected provider.** Creating a class makes the meeting first. If the token call or the create call fails, times out, or returns something unusable, the class is refused with a code and nothing is saved. A placeholder is never used in its place.
- **Half-set credentials** count as a mistake. The class is refused with `meeting_setup`.
- **Join links** must be `https` on `zoom.us` or a subdomain, or exactly `meet.google.com`. Anything else is refused. A Zoom for Government account, on `zoomgov.com`, would be refused.
- **Every call** has an 8 second socket timeout, an 8 second limit on reading the reply, a 256 KB cap, no redirects and no proxy. An attendance fetch makes at most 150 calls, then tells the teacher to import the report file.
- **Deleting a class** always removes Orbit's row. For Zoom it first tries to cancel the meeting. If that fails, or for Meet where no delete exists, the answer says `meeting: "kept"` and the teacher reads that the link still works. I chose this so a provider outage cannot trap a class in the list.
- **If saving the class fails** after Zoom made the meeting, Orbit tries once to cancel it.
- **Attendance** from either provider goes through the same name matching and the same table as the report import. On Zoom, every visit under one email or account ID is one person, whatever name it used, shown as "First name (Later name)". Time on two devices at once counts once. A class deleted while its attendance was being read saves no list. Emails and account IDs tell two people apart during the fetch and are not kept.

### Time zones

The teacher types a wall-clock time with no zone. Orbit already compares it with the server's own clock in `ended()`, and the calendar file carries it as floating local time. So the assumption was already "the server sits in the teachers' zone".

Zoom needs a real moment. Orbit converts the typed time to GMT using the server's zone and sends `yyyy-MM-ddTHH:mm:ssZ`, one of the two forms Zoom documents. A server in another zone, such as a cloud machine on UTC, should set `ORBIT_TIMEZONE=Asia/Kolkata`. Then both the Zoom start and `ended()` use that zone. An unknown zone name refuses real meetings with `meeting_zone` and leaves `ended()` on the server's clock.

I did not default to `Asia/Kolkata`. On the Mac the server's zone is already the teacher's, and a default that differs from `ended()` would make the two disagree.

Two limits. The browser decides "is this start in the future" with its own clock, which `ORBIT_TIMEZONE` does not change. A typed time that falls in a daylight-saving gap or overlap is taken as Python resolves it. India has no daylight saving.

Google Meet takes no time at all. The space exists from the moment it is made.

## Checked without an account

Done on 30 Dec 2026. The method, the numbers and the limits are in [evals/meetings/README.md](../evals/meetings/README.md).

- **Against the published definitions.** Zoom publishes its Meetings API as an [OpenAPI file](https://developers.zoom.us/api/zoap/meetings/methods). Google publishes the Meet API as a [discovery document](https://meet.googleapis.com/$discovery/rest?version=v2), revision 20261217. `tests/test_meetings_contract.py` holds every request Orbit sends against them: address, method, parameters, body fields, types, limits and scopes, for all seven calls and both token calls. It passes, and it failed on each of 17 deliberate breaks of the adapter.
- **Against the live servers.** `python -m evals.meetings.probe` sends Orbit's own requests with made-up credentials. 9 of 9 rows passed: both token addresses know the grant type Orbit sends, and each call's address and method is known to the provider, while a misspelt neighbour is not. One row is weaker: Zoom treats any GET under `/past_meetings/{id}/` alike, so the last word of the attendance address rests on the definition.
- **Still open.** A meeting actually created, a link actually opened, and what a given account's plan, scopes and consent allow.

Reading the definitions changed three things in the code: pages of 300 rows on Zoom attendance; Zoom's paid-plan refusal (400, code 200) and its unknown-meeting refusal (404, code 3001) now reach the trainer in words; and a Zoom list in which every duration is 0 is not saved.

Two things the definitions show that Orbit does not use. Google has `spaces.endActiveConference`, which ends a call in progress under the scope Orbit already holds; it does not delete the space. And a space has a `config.accessType` of `OPEN`, `TRUSTED` or `RESTRICTED`, which decides who joins without knocking. Orbit sends no `config`, so the space takes "the user's default access settings", which the definition says an admin controls for enterprise users. Under `TRUSTED`, a trainee outside the host's organisation has to knock and be let in. Asking for `OPEN` is a product choice Orbit has not made, and what a real account's default is stays unverified.

## Known gaps

- No real meeting has been made on either service. Requests are checked against the providers' definitions and the live servers' routing, as above.
- Zoom attendance needs more than a paid plan to be useful in a test: a meeting with one participant returns nothing by default, and a large meeting can return durations of 0 for a while. Orbit says "no attendance yet" in both cases.
- Zoom's page on Server-to-Server apps says "You wouldn't use the `me` keyword with this app type; you must provide a `userId` or email address." So `ORBIT_ZOOM_USER` is required, and Zoom without it counts as half set up. Source as under `{userId}` above.
- Zoom Basic creating meetings by API rests on the reference page plus a 2022 forum answer.
- Meet REST API on a personal Gmail account: unverified.
- A Meet link cannot be deleted. It works until Google expires the code.
- Two students who join on one Zoom account become one row with both names, matched to neither. The teacher sees it under "Not on the class list".
- Zoom attendance covers the latest time the meeting ran. If a teacher restarts the same meeting, earlier runs are not added.
- Meet attendance covers every call in the space, including a test call the teacher made alone.
- Changing a class is not supported in Orbit, so there is no update call to either provider.
- Orbit's interface has English and Hindi string tables only. Hinglish exists for search, not for the interface, so the new strings are in those two languages.
