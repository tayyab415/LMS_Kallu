"""Staff view: sign-in, the class in this browser, and which prepared questions learners may see."""
from __future__ import annotations

from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import hmac
import json
import logging
import secrets
import sqlite3
import re
from types import SimpleNamespace

from flask import g, jsonify, request, send_from_directory

from . import answers, learner, materials, mockclass, routing
from .learner import CATALOG, ROOT, SAMPLES, InputError, known_topic, require
from .materials import BANK, FEEDBACK, LATER, RECHECKS

COOKIE = "orbit_teacher"
NO_PRACTICE = "There's no practice for this part yet."
# A teacher-facing item key is "<lesson>.<section>.<kind>". Each kind lives in one prepared bank.
KINDS = {"quiz": (BANK, "quiz"), "recheck": (RECHECKS, "quiz"), "review": (LATER, "quiz"),
         "explain": (BANK, "explain")}
NAMES = {"study": None, "recheck": "recheck", "later": "review"}
SHIFT = 8 * 60 * 60  # a teacher sign-in lasts one working day
TRIES, LOCK = 5, 60  # wrong codes before sign-in pauses, and for how many seconds


def new_code():
    return f"{secrets.randbelow(10**6):06d}"


def run(records, sql, args=(), *, many=False):
    with closing(sqlite3.connect(records.database, timeout=5)) as db, db:
        return (db.executemany if many else db.execute)(sql, args).fetchall()


def iso(when):
    return when and datetime.fromtimestamp(when, timezone.utc).isoformat(timespec="seconds")


REVIEWED = ("question", "choices", "answer", "explanation", "steps", "quote")


def fingerprint(item, fields=REVIEWED):
    """The parts of an item a teacher reviews. A rebuilt item with other content is a new draft."""
    reviewed = [item.get(k) for k in fields]
    return hashlib.sha256(json.dumps(reviewed, ensure_ascii=False).encode()).hexdigest()


def asked(item):
    """Names the wording a learner answered: the question and its choices."""
    return learner.wording(item)


def before_quotes(item):
    """The mark a decision carried when the evidence quote was not yet part of it."""
    return fingerprint(item, REVIEWED[:-1])


# Each shipped item as it stood while decisions were saved without the quote. Those items came
# out in one version only, so this is the quote a teacher saw then.
SHIPPED = json.loads((ROOT / "content" / "reviewed.json").read_text())


def translation(name, key, source):
    """Names one translated item together with the English it stands for. None without both."""
    hindi = materials.HI[name].get(key)
    return None if hindi is None or source is None else materials.pairing(fingerprint(source), hindi)


def translated_notes(key, variant, source):
    """The same for the notes on one question's wrong choices."""
    try:
        return source and materials.pairing(fingerprint(source), FEEDBACK[key][variant], materials.HI["feedback"][key][variant])
    except (LookupError, TypeError):
        return None


def translations():
    """Every translation loaded now, each named together with its English."""
    made, found = Content(None), {}
    for name, kind in NAMES.items():
        for key in materials.HI[name]:
            mark = translation(name, key, made.source(key if kind is None else key.rpartition(".")[0] + "." + kind))
            if mark:
                found[f"{name}/{key}"] = mark
    for key in materials.HI["feedback"]:
        for variant, kind in enumerate(("quiz", "recheck")):
            mark = translated_notes(key, variant, made.source(key.rpartition(".")[0] + "." + kind))
            if mark:
                found[f"feedback/{key}/{variant}"] = mark
    for lid, lesson in learner.LESSONS.items():
        mark = materials.entry_pair(lesson)
        if mark:
            found[f"entry/{lid}"] = mark
    return found


def attempt_key(a):
    """The item an answer was given to. Entry questions belong to the lesson, not to a bank."""
    kind = {"practice": "recheck" if a.get("variant") == 1 else "quiz", "later": "review"}.get(a["kind"])
    return kind and f"{a['lesson']}.{learner.topic_of(a)}.{kind}"


class Content:
    """Prepared items with the teacher's decisions applied. Learners get approved items only."""

    def __init__(self, records, drafts=None):
        self.records = records
        self.drafts = drafts or {}

    def upgrade(self):
        """Carry over decisions saved before the evidence quote was part of the mark.

        Run when the app starts. Only a shipped item is carried over, and it is tied to the
        content it shipped with then, never to what is loaded now. If that content has since
        changed, the decision no longer holds. For anything else, such as a lecture pack that
        can be rebuilt on disk, the quote the teacher saw cannot be shown: look() keeps a
        rejection and turns an approval back into a draft.
        """
        try:
            with closing(sqlite3.connect(self.records.database, timeout=5)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                for key, changes in db.execute("SELECT key,changes FROM reviews").fetchall():
                    src, edits = self.source(key), json.loads(changes)
                    if src and key in SHIPPED and edits.get("_of") == before_quotes(src):
                        edits["_of"] = SHIPPED[key]
                        db.execute("UPDATE reviews SET changes=? WHERE key=?",
                                   (json.dumps(edits, ensure_ascii=False), key))
        except sqlite3.OperationalError as exc:
            # Another process is writing. Until a later start gets through, earlier approvals
            # show as drafts, which withholds a question and never serves an unseen one.
            logging.getLogger(__name__).warning("Earlier decisions not carried over yet (%s)", exc)

    def source(self, key):
        stem, _, kind = key.rpartition(".") if type(key) is str else ("", "", "")
        if kind not in KINDS:
            return None
        bank, suffix = KINDS[kind]
        return bank.get(f"{stem}.{suffix}") or (self.drafts.get(key) if bank is BANK else None)

    def saved(self):
        """Every stored decision in one read, for a view that looks at many items."""
        return {key: (status, changes) for key, status, changes in run(
            self.records, "SELECT key,status,changes FROM reviews")}

    def look(self, key, saved=None):
        """(item as edited, status, the edits) or None for an unknown key."""
        src = self.source(key)
        if src is None:
            return None
        row = saved.get(key) if saved is not None else next(iter(run(
            self.records, "SELECT status,changes FROM reviews WHERE key=?", (key,))), None)
        status, changes = "draft" if src.get("origin") == "ai-draft" else "approved", {}
        if row:
            edits = json.loads(row[1])
            mark = edits.pop("_of", None)
            if mark == fingerprint(src):
                # A decision holds for the content it was made on.
                status, changes = row[0], edits
            elif mark in (None, before_quotes(src)):
                # Saved before the quote was part of the mark and not carried over by upgrade():
                # the quote the teacher saw cannot be shown to be this one. A rejection holds. An
                # approval is a draft again, with the teacher's wording kept for a second look.
                status, changes = "rejected" if row[0] == "rejected" else "draft", edits
            else:
                # Decided on other content. A teacher has taken this item in hand, so the rebuilt
                # one waits for them, even where it ships approved.
                status = "draft"
        return {**src, **changes}, status, changes

    def approved(self, key, saved=None):
        found = self.look(key, saved)
        return bool(found and found[1] == "approved")

    def stamp(self, key):
        """Identifies the approved item as served now. None once it is rejected or unknown."""
        found = self.look(key)
        return fingerprint(found[0]) if found and found[1] == "approved" else None

    def single(self, lid, topic, saved=None):
        """One question to serve for this section: a lecture, or a follow-up the teacher has withdrawn."""
        return lid not in learner.LESSONS or not self.approved(f"{lid}.{topic}.recheck", saved)

    def sections(self, lesson, saved):
        """Per section, whether an approved question and an approved explanation exist. No content."""
        return [dict(quiz=self.approved(f"{lesson['id']}.{i}.quiz", saved),
                     explain=self.approved(f"{lesson['id']}.{i}.explain", saved))
                for i in range(len(lesson["chapters"]))]

    def served(self, name, key, lang):
        """(what a learner is served, its stamp): approved only, in one language, from one read.

        A teacher's edit is written in English, so an edited item is served whole in English
        instead of mixing the edit into a translation it no longer matches. So is an item whose
        translation is not the one checked against this English (see materials.TRANSLATED). "lang" says which,
        and "edited" says whether an edit is the reason. The stamp names the approved wording
        that was read, so a later rejection or edit can be told apart from it.
        """
        mine = key if NAMES[name] is None else key.rpartition(".")[0] + "." + NAMES[name]
        found = self.look(mine)
        require(found and found[1] == "approved", NO_PRACTICE, "no_practice")
        stamp = fingerprint(found[0])
        if (found[2] or lang != "hi"
                or not materials.checked(f"{name}/{key}", translation(name, key, self.source(mine)))):
            return {**found[0], "lang": "en", "edited": bool(found[2])}, stamp
        return {**materials.item(name, key, self.source(mine), lang), "lang": "hi", "edited": False}, stamp

    def item(self, name, key, lang):
        return self.served(name, key, lang)[0]

    def note(self, lid, topic, variant, choice, lang):
        # A wrong-choice note describes the original wording of that choice.
        found = self.look(f"{lid}.{topic}." + ("recheck" if variant == 1 else "quiz"))
        if f"{lid}.{topic}.quiz" not in FEEDBACK or found and "choices" in found[2]:
            return None
        key = f"{lid}.{topic}.quiz"
        checked = materials.checked(f"feedback/{key}/{variant}", translated_notes(
            key, variant, self.source(f"{lid}.{topic}." + ("recheck" if variant == 1 else "quiz"))))
        return materials.note(lid, topic, variant, choice, lang if checked and not (found and found[2]) else "en")

    def decide(self, key, action, changes, reason, now):
        """Apply one decision. The read and the write share a transaction, so two decisions made
        at once land one after the other and an edit cannot bring back what a rejection removed."""
        with closing(sqlite3.connect(self.records.database, timeout=5)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status,changes FROM reviews WHERE key=?", (key,)).fetchone()
            found = self.look(key, {key: row} if row else {})
            require(found is not None and action in ("approve", "reject", "edit"))
            item, status, saved = found
            require(reason is None or type(reason) is str and len(reason) <= 300)
            if action == "edit":
                text = lambda s: type(s) is str and 0 < len(s.strip()) <= 600
                require("question" in item and type(changes) is dict and changes
                        and changes.keys() <= {"question", "choices", "explanation"},
                        "Only the question, its three choices and the explanation can be edited.", "edit_fields")
                for field, value in changes.items():
                    if field == "choices":
                        require(type(value) is list and len(value) == 3 and all(map(text, value))
                                and len({v.strip().casefold() for v in value}) == 3,
                                "Give three different choices.", "edit_choices")
                        changes[field] = [v.strip() for v in value]
                    else:
                        require(text(value), "Write between 1 and 600 characters.", "edit_length")
                        changes[field] = value.strip()
                saved = {**saved, **changes}
            else:
                require(changes is None)
                status = "approved" if action == "approve" else "rejected"
            db.execute("INSERT OR REPLACE INTO reviews VALUES (?,?,?,?,?)",
                       (key, status, json.dumps({**saved, "_of": fingerprint(self.source(key))}, ensure_ascii=False),
                        reason or "", now))


def next_step(view, course):
    """The first lesson on the course path and the fact that put it there."""
    path = course["path"] or course["fullPath"]
    if not path:
        return None
    lesson = next(l for l in course["lessons"] if l["id"] == path[0])
    missed = [r for r in view["review"]["open"] if r["lesson"] == lesson["id"]]
    if missed:
        why, reason = "missed", f"Missed the practice check on “{missed[0]['title']}”."
    elif lesson["seconds"] and not lesson["watched"]:
        why = "resume"
        reason = f"Stopped {int(lesson['seconds'])} s into this {int(lesson['duration'])} s lesson."
    else:
        why, reason = "path", "Next lesson on the course path."
    return dict(lesson=lesson["id"], title=lesson["title"], course=course["id"], why=why, reason=reason)


def summary(pid, data, now, single=None):
    view = learner.dashboard(data, now, single)
    enrolled = [c for c in view["courses"] if c["enrolled"]]
    lessons = [l for c in enrolled for l in c["lessons"]]
    steps = [s for s in (next_step(view, c) for c in enrolled) if s]
    resume = learner.PARENT.get(view["resume"])
    return view, dict(
        id=pid, name=data["name"] or SAMPLES[pid]["name"], lang=view["lang"],
        # False once "Start fresh" has replaced the sample student in this row.
        sample=view["persona"] == pid,
        # A classmate written by learning.mockclass, not a person.
        simulated=bool(data.get("simulated")),
        enrolled=[{k: c[k] for k in ("id", "title", "viewed")} for c in enrolled],
        lessons=dict(watched=sum(l["watched"] for l in lessons), total=len(lessons)),
        # The same count the learner sees: latest result per idea, hinted reviews as helped.
        **view["summary"],
        revisit=[{k: r[k] for k in ("lesson", "topic", "title")} for r in view["review"]["open"]],
        next=next((s for s in steps if s["why"] == "missed"),
                  next((s for s in steps if s["course"] == resume), steps[0] if steps else None)),
        lastActive=iso(max((a.get("when") or 0 for a in data["attempts"]), default=0)) or None)


def register(app, records, code, clock, *, courses=(), drafts=None, classmates=0):
    """Teacher routes. Extra catalogue-shaped courses and their draft items are optional.

    classmates adds that many simulated students to each browser's class.
    """
    require(type(classmates) is int and 0 <= classmates <= mockclass.LIMIT)
    code = code or new_code()
    content = Content(records, drafts)
    content.upgrade()
    catalog = list(CATALOG) + list(courses)
    lessons = {l["id"]: l for c in catalog for l in c["lessons"]}
    parent = {l["id"]: c for c in catalog for l in c["lessons"]}
    tokens = {}  # sign-in token -> when it expires
    fails = [0, 0]  # wrong codes in a row, sign-in paused until
    staff = SimpleNamespace(content=content, code=code, lessons=lessons,
                            courses={c["id"]: c for c in catalog}, sessions=lambda: [])

    def roster():
        """This browser's class as (id, record): its two students, then any simulated classmates.

        Row keys stay on the server.
        """
        base = (g.token or "").split("~")[0]
        if not base or records.get(base) is None:
            base = g.token = secrets.token_urlsafe(32)
            g.issue = True
        rows = []
        for index, pid in enumerate([*SAMPLES, *map(mockclass.slug, range(classmates))]):
            key = base if pid == "asha" else f"{base}~{pid}"
            data = records.get(key)
            if data is None:
                try:
                    with records.edit(key, create=True, sample=pid in SAMPLES and pid) as data:
                        if pid not in SAMPLES:
                            data.update(mockclass.build(index - len(SAMPLES), clock()))
                except InputError:
                    # Another request made the row first.
                    data = records.get(key)
            rows.append((pid, data))
        return rows
    staff.roster = roster
    app.extensions["staff"] = staff

    def choice_text(key, index, saved=None):
        found = content.look(key, saved) if key else None
        return found[0]["choices"][index] if found and type(index) is int and 0 <= index < 3 else None

    def as_now(a, key, saved):
        """Whether an answer was given to the item's wording as it stands in this snapshot."""
        item = content.look(key, saved)[0]
        if "asked" in a:
            return a["asked"] == asked(item)
        # Answers from before the wording was recorded: told apart by the words chosen.
        return a.get("choiceText") in (None, item["choices"][a["choice"]])

    def here(a):
        return known_topic(lessons, a["lesson"], learner.topic_of(a) if a["lesson"] in lessons else None)

    def answered(a):
        """The item an answer belongs to. A lecture section's one question is also its review."""
        key = attempt_key(a)
        if key and not content.source(key):
            key = f"{a['lesson']}.{learner.topic_of(a)}.quiz"
        return key if key and content.source(key) else None

    @app.before_request
    def staff_only():
        if (request.path.startswith("/api/teacher/")
                and request.path not in ("/api/teacher/enter", "/api/teacher/leave")
                and tokens.get(request.cookies.get(COOKIE), 0) <= clock()):
            return jsonify(error="Enter the teacher code first.", code="teacher_code"), 403

    @app.get("/teacher")
    def teacher_page():
        if not (ROOT / "web" / "teacher.html").is_file():
            return "", 404
        return send_from_directory(ROOT / "web", "teacher.html")

    @app.post("/api/teacher/enter")
    def enter():
        given = request.get_json(silent=True)
        given = given.get("code") if type(given) is dict else None
        now = clock()
        if now < fails[1]:
            return jsonify(error="Too many wrong codes. Wait a minute, then try again.", code="locked",
                           wait=int(fails[1] - now) + 1), 429
        if type(given) is not str or not hmac.compare_digest(given.encode(), code.encode()):
            # Only a six-digit guess could have been the code, so only those count.
            if type(given) is str and re.fullmatch(r"\d{6}", given):
                fails[0] += 1
                if fails[0] >= TRIES:
                    fails[:] = [0, now + LOCK]
            return jsonify(error="That code didn't match.", code="wrong_code"), 403
        fails[0] = 0
        for old in [t for t, until in tokens.items() if until <= now] + list(tokens)[:-31]:
            tokens.pop(old, None)
        token = secrets.token_urlsafe(32)
        tokens[token] = now + SHIFT
        response = jsonify(ok=True)
        response.set_cookie(COOKIE, token, httponly=True, samesite="Strict", max_age=SHIFT)
        return response

    @app.post("/api/teacher/leave")
    def leave():
        tokens.pop(request.cookies.get(COOKIE), None)
        response = jsonify(ok=True)
        response.delete_cookie(COOKIE, httponly=True, samesite="Strict")
        return response

    @app.get("/api/teacher/class")
    def school_class():
        students, topics, saved = [], {}, content.saved()
        single = lambda lid, topic: content.single(lid, topic, saved)
        for pid, data in roster():
            students.append(summary(pid, data, clock(), single)[1])
            latest = learner.checks(data)
            for key in {(a["lesson"], learner.topic_of(a)) for a in data["attempts"] if here(a)}:
                t = topics.setdefault(key, dict(attempted=0, passed=0, missed=0, wrong=Counter()))
                t["attempted"] += 1
                if key in latest:
                    t["passed" if latest[key]["correct"] else "missed"] += 1
            for a in data["attempts"]:
                if not a["correct"] and "choice" in a and here(a) and answered(a):
                    # Counted by the words chosen and the wording they answered: the same position,
                    # or the same words, under another wording is another answer.
                    words = a.get("choiceText") or choice_text(answered(a), a["choice"], saved)
                    topics[a["lesson"], learner.topic_of(a)]["wrong"][a["choice"], words, a.get("asked")] += 1
        rows = []
        for (lid, i), t in topics.items():
            top = t.pop("wrong").most_common(1)
            rows.append(dict(lesson=lid, topic=i, title=lessons[lid]["chapters"][i]["title"],
                             course=parent[lid]["id"], **t,
                             # The wording the student answered, when the answer recorded it.
                             commonWrong=dict(choice=top[0][0][0], count=top[0][1],
                                              text=top[0][0][1]) if top else None))
        rows.sort(key=lambda r: (-r["missed"], r["lesson"], r["topic"]))
        return jsonify(students=students, topics=rows, sessions=staff.sessions())

    @app.get("/api/teacher/student/<pid>")
    def student(pid):
        data = dict(roster()).get(pid)
        require(data is not None)
        attempts, saved = [], content.saved()
        view, card = summary(pid, data, clock(), lambda lid, topic: content.single(lid, topic, saved))
        ctx = learner.routing_state(data)
        status = lambda l: "watched" if l["watched"] else "started" if l["seconds"] else "new"
        for a in data["attempts"]:
            if not here(a):
                # Lecture history from a run that had the lecture library, or a section since removed.
                continue
            lesson, i, key = lessons[a["lesson"]], learner.topic_of(a), answered(a)
            item = content.look(key, saved)[0] if key else lesson["diagnostic"]
            attempts.append(dict(
                lesson=lesson["id"], lessonTitle=lesson["title"], topic=i,
                chapterTitle=lesson["chapters"][i]["title"],
                kind={"diagnostic": "entry", "later": "review"}.get(a["kind"], "practice"),
                variant=a.get("variant", 0), choice=a.get("choice"),
                choiceText=a.get("choiceText") or choice_text(key, a.get("choice"), saved), correct=a["correct"],
                correctText=a.get("correctText") or item["choices"][item["answer"]], hint=a.get("hint", False),
                when=iso(a.get("when"))))
        # Timing is the learner's activity. A learner who switched it off gets no estimate.
        estimate = None
        if data["signals"]:
            mine = {**data, "attempts": [a for a in data["attempts"] if here(a)]}
            # From this student's own answers alone. The class here is two sample students and simulated
            # classmates, and made-up answers are not evidence of how hard a question is.
            odds = answers.estimates(mine, sorted({(a["lesson"], learner.topic_of(a)) for a in mine["attempts"]}),
                                     clock(), reused=learner.reused)
            # Shown to the nearest tenth, never as certain, with how many answers it rests on.
            topics = [dict(lesson=lid, topic=i, title=lessons[lid]["chapters"][i]["title"],
                           inTen=min(9, max(1, round(10 * p)))) for (lid, i), p in odds.items()]
            estimate = dict(answers=len(answers.rows(mine)), topics=sorted(topics, key=lambda r: r["inTen"]))
        return jsonify(**card, attempts=attempts, estimate=estimate, courses=[
            dict(id=c["id"], title=c["title"], viewed=c["viewed"], next=next_step(view, c),
                 # The sentence the learner is shown for this course, in the learner's voice.
                 learnerReason="" if c.get("kind") == "lecture" else
                 routing.reason(staff.courses[c["id"]], ctx, catalog=CATALOG),
                 lessons=[dict(id=l["id"], title=l["title"], seconds=l["seconds"],
                               duration=l["duration"], status=status(l)) for l in c["lessons"]])
            for c in view["courses"] if c["enrolled"]])

    def describe(key, kind, stats, saved):
        item, status, changes = content.look(key, saved)
        notes = FEEDBACK.get(key.rpartition(".")[0] + ".quiz") if kind in ("quiz", "recheck") else None
        return dict(key=key, kind=kind, question=item.get("question"), choices=item.get("choices"),
                    answer=item.get("answer"), explanation=item.get("explanation"),
                    feedback=notes[kind == "recheck"] if notes else None, quote=item.get("quote"),
                    steps=item.get("steps"), status=status, origin=item.get("origin", "reviewed"),
                    edited=bool(changes),
                    stats=stats.get(key) or dict(answered=0, correct=0, byChoice=[0, 0, 0], earlierWording=0))

    @app.get("/api/teacher/questions")
    def questions():
        lesson = lessons.get(request.args.get("lesson"))
        require(lesson is not None)
        # One read of the teacher's decisions for the whole answer: the counts and the wording
        # they are shown under cannot come from two different moments.
        lid, stats, saved = lesson["id"], {}, content.saved()
        for _, data in roster():
            for a in data["attempts"]:
                key = answered(a) if a["lesson"] == lid and here(a) else None
                if key:
                    s = stats.setdefault(key, dict(answered=0, correct=0, byChoice=[0, 0, 0], earlierWording=0))
                    s["answered"] += 1
                    s["correct"] += a["correct"]
                    if a.get("choice") in (0, 1, 2):
                        # A choice counts under today's wording only if that is what was answered.
                        if as_now(a, key, saved):
                            s["byChoice"][a["choice"]] += 1
                        else:
                            s["earlierWording"] += 1
        return jsonify(
            lesson=dict(id=lid, title=lesson["title"], duration=lesson["duration"],
                        course=parent[lid]["id"],
                        # A YouTube lecture has no local film to replay: the creator's video and channel.
                        source=lesson.get("source")),
            chapters=[dict(index=i, **{k: ch[k] for k in ("title", "start", "end", "text")},
                           items=[describe(f"{lid}.{i}.{kind}", kind, stats, saved) for kind in KINDS
                                  if content.source(f"{lid}.{i}.{kind}")])
                      for i, ch in enumerate(lesson["chapters"])])

    @app.post("/api/teacher/review")
    def decide_item():
        params = request.get_json(silent=True)
        require(type(params) is dict)
        key = params.get("key")
        content.decide(key, params.get("action"), params.get("changes"), params.get("reason"), clock())
        return jsonify(describe(key, key.rpartition(".")[2], {}, None))

    return staff
