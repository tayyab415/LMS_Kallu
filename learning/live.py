"""Live classes: sessions, calendar invites and attendance from the meeting provider's own export.

No meeting account exists, so every join link is a placeholder on a reserved .example domain.
"""
from __future__ import annotations

from contextlib import closing
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import re
import secrets
import sqlite3
import string

from flask import g, jsonify, request

from .learner import require
from .teacher import run

# Header names per export, lower case. Sources and unverified parts: tests/fixtures/attendance/README.md
COLUMNS = {
    "zoom": dict(name=("name (original name)", "name"), joined=("join time",), left=("leave time",),
                 minutes=("duration (minutes)", "total duration (minutes)", "duration")),
    "teams": dict(name=("name", "full name"), joined=("first join", "join time"),
                  left=("last leave", "leave time"), minutes=("in-meeting duration", "duration")),
    "meet": dict(name=("first name",), joined=("time joined",), left=("time exited",),
                 minutes=("duration",)),
}
EMAILS = ("user email", "email", "email address", "participant id (upn)")
LABELS = {"zoom": "Zoom participants report", "teams": "Microsoft Teams attendance report",
          "meet": "Google Meet attendance report"}
FIELDS = "id,title,course,start,minutes,provider,join_url,created,recording"


def join_url(provider):
    pick = lambda chars, n: "".join(secrets.choice(chars) for _ in range(n))
    letters = string.ascii_lowercase
    return {"zoom": f"https://zoom.example/j/{pick(string.digits, 11)}",
            "meet": f"https://meet.example/{pick(letters, 3)}-{pick(letters, 4)}-{pick(letters, 3)}",
            "teams": f"https://teams.example/l/meetup-join/{secrets.token_urlsafe(18)}"}[provider]


def whole_minutes(text):
    """Minutes in a duration cell. An empty cell is 0; anything else unreadable is refused."""
    text = text.strip().lower()
    if not text:
        return 0
    bad = "A duration in that file could not be read.", "attendance_duration"
    require(len(text) <= 40, *bad)
    if re.fullmatch(r"\d+(\.\d+)?", text):
        total = float(text)
    else:
        # "0:30:20", or "1h 2m 3s", "45 min", "1 hr 5 min"
        found = (re.fullmatch(r"(\d+):(\d\d):(\d\d)", text)
                 or re.fullmatch(r"(?:(\d+)\s*h(?:(?:ou)?rs?)?)?[\s,]*(?:(\d+)\s*m(?:in(?:ute)?s?)?)?[\s,]*"
                                 r"(?:(\d+)\s*s(?:ec(?:ond)?s?)?)?", text))
        require(found and any(found.groups()), *bad)
        h, m, s = found.groups()
        # "90 min" is a plain count, but nothing after a larger unit can reach 60.
        require((h is None or int(m or 0) < 60) and (h is None and m is None or int(s or 0) < 60), *bad)
        total = int(h or 0) * 60 + int(m or 0) + int(s or 0) / 60
    # Longer than a week is a damaged file, not a class.
    require(total <= 10080, *bad)
    return round(total)


def columns(provider, row):
    """Where each wanted column is, or None when the row is not a participants header."""
    head = [cell.strip().lower() for cell in row]
    where = {field: next((head.index(n) for n in names if n in head), None)
             for field, names in COLUMNS[provider].items()}
    return where if where["name"] is not None and where["minutes"] is not None else None


def table_end(rows, start):
    """Teams puts an activities table after the participants, under its own heading and header row.

    A numbered line ends the participants when a header row follows it, or when it is the last
    line and carries the number after the participants' own heading ("3." after "2. Participants").
    Any other numbered line is a person: a participant can be named "1. Ravi", and a row with no
    duration is one cell wide too, even as the last row.
    """
    last = start
    alone = lambda i: sum(bool(c.strip()) for c in rows[i]) == 1
    number = lambda i: alone(i) and re.match(r"\s*(\d+)\.\s", rows[i][0])
    above = next((i for i in range(start - 1, -1, -1) if any(c.strip() for c in rows[i])), None)
    heading = int(number(above).group(1)) if above is not None and number(above) else None
    filled = [i for i in range(start + 1, len(rows)) if any(c.strip() for c in rows[i])]
    for at, i in enumerate(filled):
        if columns("teams", rows[i]):
            return last if last > start and alone(last) else i
        follows = filled[at + 1] if at + 1 < len(filled) else None
        if number(i) and (columns("teams", rows[follows]) if follows is not None
                          else heading is not None and int(number(i).group(1)) == heading + 1):
            return i
        last = i
    return len(rows)


def parse(provider, text):
    """One row per person: name, minutes, joined, left. Email and other columns are not kept."""
    unreadable = f"This doesn't look like a {LABELS[provider]}.", "attendance_format"
    text = text.lstrip("\ufeff")
    try:
        text.encode()  # half a character pair cannot be stored
        # Strict, so an unclosed quote is refused instead of swallowing the rows after it.
        rows = list(csv.reader(io.StringIO(text), strict=True,
                               delimiter="\t" if text.count("\t") > text.count(",") else ","))
    except (csv.Error, UnicodeEncodeError):
        require(False, *unreadable)
    start = next((i for i, row in enumerate(rows) if columns(provider, row)), None)
    require(start is not None, *unreadable)
    where = columns(provider, rows[start])
    head = [cell.strip().lower() for cell in rows[start]]
    # Zoom's summary comes before the table and Meet has none, so there the table runs to the end of the file.
    end = table_end(rows, start) if provider == "teams" else len(rows)
    cell = lambda row, i: row[i].strip() if i is not None and i < len(row) else ""
    people = {}
    for row in rows[start + 1:end]:
        name = cell(row, where["name"])
        if provider == "meet" and "last name" in head:
            name = f"{name} {cell(row, head.index('last name'))}".strip()
        if not name or "in waiting room" in head and cell(row, head.index("in waiting room")).lower() == "yes":
            continue
        # Someone who left and came back has several rows in a Zoom report. Two people can share a
        # display name, so the first identity column this row fills in keeps them apart. It is not kept.
        email = next((cell(row, head.index(c)) for c in EMAILS if c in head and cell(row, head.index(c))), "")
        p = people.setdefault((name.casefold(), email.casefold()),
                              dict(name=name[:120], minutes=0, joined=cell(row, where["joined"])[:40], left=""))
        p["minutes"] += whole_minutes(cell(row, where["minutes"]))
        p["left"] = cell(row, where["left"])[:40]
    return list(people.values())


def match(people, roster):
    """Add each person's student id or None.

    A name shared by several students identifies none of them. A first name counts only when
    one person in the file and one student in the class share it, and only when one of the two
    names is a first name alone: "Asha Kapoor" is not the class's "Asha Rao".
    """
    norm = lambda s: " ".join(s.casefold().split())
    alike = lambda a, b: a.split(" ")[:1] == b.split(" ")[:1] and 1 in (len(a.split(" ")), len(b.split(" ")))
    names = {pid: norm(name) for pid, name in roster.items()}
    first, claimed = {}, {}
    for p in people:
        # Zoom shows a renamed participant as "Shown name (Original name)".
        options = [norm(o) for o in [re.sub(r"\(.*?\)", "", p["name"])] + re.findall(r"\((.*?)\)", p["name"])]
        exact = [pid for pid, n in names.items() if n in options]
        p["student"] = exact[0] if len(exact) == 1 else None
        for pid, n in names.items():
            if p["student"] is None and any(alike(o, n) for o in options if o):
                first.setdefault(pid, []).append(p)
                claimed.setdefault(id(p), []).append(pid)
    # Two people in the file with one student's exact name: the file cannot say which is the student.
    exact = Counter(p["student"] for p in people)
    # Nor can a looser match: that student stays unmatched for this file.
    taken = {pid for pid, n in exact.items() if n > 1}
    for p in people:
        if p["student"] in taken:
            p["student"] = None
    taken |= {p["student"] for p in people}
    for pid, claims in first.items():
        if len(claims) == 1 and pid not in taken and len(claimed[id(claims[0])]) == 1:
            claims[0]["student"] = pid


def invite(s):
    """An RFC 5545 calendar with one event in floating local time, as the teacher entered it."""
    start = datetime.fromisoformat(s["start"])
    stamp = lambda d: d.strftime("%Y%m%dT%H%M%S")
    esc = lambda t: t.replace("\\", "\\\\").replace(";", "\;").replace(",", "\\,").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Orbit//Live classes//EN", "METHOD:PUBLISH",
             "BEGIN:VEVENT", f"UID:{s['id']}@orbit.invalid",
             f"DTSTAMP:{stamp(datetime.fromtimestamp(s['created'], timezone.utc))}Z",
             f"DTSTART:{stamp(start)}", f"DTEND:{stamp(start + timedelta(minutes=s['minutes']))}",
             "SUMMARY:" + esc(s["title"]),
             "DESCRIPTION:" + esc(f"Join: {s['joinUrl']}\nPractice setup: this meeting link is simulated."),
             "LOCATION:" + esc(s["joinUrl"]), "END:VEVENT", "END:VCALENDAR"]
    out = []
    for line in lines:
        raw = line.encode()
        while len(raw) > 75:
            cut = 75
            while raw[cut] & 0xC0 == 0x80:  # never split a UTF-8 character
                cut -= 1
            out.append(raw[:cut])
            raw = b" " + raw[cut:]
        out.append(raw)
    return b"\r\n".join(out) + b"\r\n"


def ended(s, now):
    """Starts are local wall-clock times, as the teacher typed them."""
    return datetime.fromisoformat(s["start"]) + timedelta(minutes=s["minutes"]) <= datetime.fromtimestamp(now)


def register(app, staff, records, clock):
    def owner():
        """The class a live session belongs to: a hash of this browser's base key, never the key."""
        base = (g.token or "").split("~")[0]
        return base and hashlib.sha256(base.encode()).hexdigest()

    def sessions(where="", args=()):
        # A class or recording from a run with other courses (the lecture library) is left out.
        return [dict(id=i, title=title, course=course, start=start, minutes=minutes, provider=provider,
                     joinUrl=url, simulated=True, created=created,
                     recordingLesson=recording if recording in staff.lessons else None)
                for i, title, course, start, minutes, provider, url, created, recording in run(
                    records, f"SELECT {FIELDS} FROM sessions WHERE owner=? {where} ORDER BY start,created",
                    (owner(), *args)) if course in staff.courses]

    def one(sid):
        staff.roster()
        found = sessions("AND id=?", (sid,))
        require(found, "That class no longer exists.", "class_missing")
        return found[0]

    def listing():
        roster = {pid for pid, _ in staff.roster()}
        # Classes saved before they had an owner join the first class a teacher opens.
        run(records, "UPDATE sessions SET owner=? WHERE owner IS NULL", (owner(),))
        out = []
        for s in sessions():
            # A student who has left the class list becomes an unmatched name. The stored row stays.
            rows = [dict(name=n, student=st if st in roster else None, minutes=m, joined=j, left=l)
                    for n, st, m, j, l in run(records, "SELECT name,student,minutes,joined,left "
                                              "FROM attendance WHERE session=? ORDER BY rowid", (s["id"],))]
            del s["created"]
            out.append(dict(s, courseTitle=staff.courses[s["course"]]["title"], attendance=dict(
                present=len({r["student"] for r in rows if r["student"]}), roster=len(roster),
                unmatched=sum(not r["student"] for r in rows), rows=[r for r in rows if r["student"]])))
        return out
    staff.sessions = listing

    @app.get("/api/teacher/sessions")
    def all_sessions():
        return jsonify(sessions=listing())

    @app.post("/api/teacher/sessions")
    def create():
        p = request.get_json(silent=True)
        require(type(p) is dict)
        title, start, minutes, provider = (p.get(k) for k in ("title", "start", "minutes", "provider"))
        require(type(title) is str and 0 < len(title.strip()) <= 120, "Give the class a title.", "class_title")
        require(type(p.get("course")) is str and p["course"] in staff.courses, "Choose a course.", "class_course")
        require(type(minutes) is int and 5 <= minutes <= 480, "Length must be 5 to 480 minutes.", "class_length")
        require(type(provider) is str and provider in COLUMNS, "Choose Zoom, Google Meet or Microsoft Teams.",
                "class_provider")
        try:
            when = datetime.fromisoformat(start) if type(start) is str and len(start) <= 25 else None
        except ValueError:
            when = None
        require(when and when.tzinfo is None, "Give the start as a local date and time.", "class_start")
        staff.roster()
        sid = secrets.token_hex(6)
        run(records, f"INSERT INTO sessions({FIELDS},owner) VALUES (?,?,?,?,?,?,?,?,NULL,?)",
            (sid, " ".join(title.split()), p["course"], when.isoformat(timespec="minutes"), minutes, provider,
             join_url(provider), clock(), owner()))
        return jsonify(next(s for s in listing() if s["id"] == sid))

    @app.get("/api/teacher/sessions/<sid>/invite.ics")
    def calendar(sid):
        s = one(sid)
        return app.response_class(invite(s), mimetype="text/calendar", headers={
            "Content-Disposition": f'attachment; filename="orbit-class-{s["id"]}.ics"'})

    @app.post("/api/teacher/sessions/<sid>/attendance")
    def attendance(sid):
        p = request.get_json(silent=True)
        s = one(sid)
        require(type(p) is dict and type(p.get("provider")) is str and p["provider"] in COLUMNS
                and type(p.get("csv")) is str, "Choose the export file and where it came from.", "attendance_input")
        people = parse(p["provider"], p["csv"])
        require(people, "No participants were found in that file.", "attendance_empty")
        match(people, {pid: data["name"] or pid for pid, data in staff.roster()})
        # A new upload replaces the earlier one for this class, in one step: a failed insert keeps the old one.
        with closing(sqlite3.connect(records.database, timeout=5)) as db, db:
            db.execute("DELETE FROM attendance WHERE session=?", (s["id"],))
            db.executemany("INSERT INTO attendance VALUES (?,?,?,?,?,?)", [
                (s["id"], q["name"], q["student"], q["minutes"], q["joined"], q["left"]) for q in people])
        return jsonify(format=p["provider"], simulated=True,
                       matched=[q for q in people if q["student"]],
                       unmatched=[q["name"] for q in people if not q["student"]])

    @app.post("/api/teacher/sessions/<sid>/recording")
    def recording(sid):
        p = request.get_json(silent=True)
        s = one(sid)
        lesson = p.get("lesson") if type(p) is dict else ""
        require(lesson is None or type(lesson) is str and lesson in staff.lessons, "Choose a lesson.",
                "class_lesson")
        run(records, "UPDATE sessions SET recording=? WHERE id=?", (lesson, s["id"]))
        return jsonify(next(x for x in listing() if x["id"] == s["id"]))

    @app.delete("/api/teacher/sessions/<sid>")
    def remove(sid):
        s = one(sid)
        with closing(sqlite3.connect(records.database, timeout=5)) as db, db:
            db.execute("DELETE FROM attendance WHERE session=?", (s["id"],))
            db.execute("DELETE FROM sessions WHERE id=?", (s["id"],))
        return jsonify(sessions=listing())

    def for_learner(enrolled):
        """Classes still to come, then finished ones that have a recording to watch.

        A finished class without a recording has nothing to offer and is left out.
        No attendance, nothing about other students.
        """
        now = clock()
        rows = [dict({k: v for k, v in s.items() if k != "created"}, ended=ended(s, now))
                for s in sessions() if s["course"] in enrolled]
        return ([s for s in rows if not s["ended"]]
                + [s for s in reversed(rows) if s["ended"] and s["recordingLesson"]])
    return for_learner
