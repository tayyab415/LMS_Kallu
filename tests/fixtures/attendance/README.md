# Attendance export fixtures

Invented people, real layouts. Each file follows the columns the provider documents for its own
export. Anything marked UNVERIFIED could not be confirmed from the vendor's documentation on
2026-12-20 and is a best reconstruction; `learning/live.py` finds columns by header name, so a
different column order, extra columns or different date text does not break it.

## zoom_participants.csv (Zoom: Reports > Usage > Participants > Export, "Export with meeting data" ticked)

- Verified columns: `Name (original name)`, `Email`, `Join time`, `Leave time`, `Duration (minutes)`,
  `Guest`, `In waiting room`; one row per join, so a person who is admitted from the waiting room or
  rejoins has several rows. Older exports use `Name (Original Name)` and `User Email`; the parser
  ignores case. Sources (the support.zoom.com article is script-rendered and could not be read
  directly, so these are institution guides that show the Zoom report):
  https://campus.collegeforcreativestudies.edu/ed-tech/?p=948,
  https://it.cornell.edu/zoom/use-zoom-reports,
  https://it.umn.edu/services-technologies/how-tos/zoom-get-list-meeting-participants
- UNVERIFIED: the exact column names and order of the meeting-data block above the table
  (Cornell confirms only that it adds meeting ID, topic, duration, start and end times).
- UNVERIFIED: the timestamp text (`MM/DD/YYYY hh:mm:ss AM`). Times are kept as text, never parsed.
- UNVERIFIED: a renamed participant shown as `Shown name (Original name)` in the name cell
  (described on the Zoom developer forum, not in a help article).
- UNVERIFIED and not in the fixture: a `Recording consent` / disclaimer column, and
  `Total duration (minutes)` when "Show unique users" is ticked (accepted by the parser if present).

## teams_attendance.csv (Microsoft Teams: Attendance tab > Download)

- Verified: it downloads as a .csv (support.microsoft.com "Manage meeting attendance reports in
  Microsoft Teams") and the participants table header is
  `Name, First Join, Last Leave, In-Meeting Duration, Email, Participant ID (UPN), Role`. Microsoft
  has changed the wording several times (`Full Name, Join Time, Leave Time, Duration, Email, Role,
  Participant ID (UPN)`; `First join`, `Last leave`, `In-meeting duration`); all are accepted.
  Source for the headers: https://techcommunity.microsoft.com/discussions/microsoftteams/ms-teams-attendance-report-changes-/3932490
  (a Microsoft community post quoting four real exports, not a schema published by Microsoft).
- UNVERIFIED: the section headings `1. Summary`, `2. Participants`, `3. In-Meeting Activities` and
  the summary row labels; the tab delimiter; the duration text (`1h 2m 3s`); the date text.
- UNVERIFIED: real files are believed to be UTF-16 with tabs. The fixture is UTF-8 because the
  route takes text; the browser must decode the file before sending it.

## meet_attendance.csv (Google Meet: attendance report Sheet > File > Download > CSV)

- Verified columns: `First name`, `Last name`, `Email`, `Time joined`, `Time exited`, `Duration`;
  one row per person even after a rejoin. Source: https://support.google.com/meet/answer/10090454
- UNVERIFIED: the column order, and the text of the duration and time cells (the help page gives no
  example). The parser reads `42 min`, `1 hr 2 min`, `0:30:20` and a bare number of minutes.
- Not handled: the separate breakout-room tabs (`Breakout room`, `Room opened`, `Room closed`,
  `Room duration`), which export as their own CSV files.
