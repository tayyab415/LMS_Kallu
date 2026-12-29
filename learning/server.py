"""Local learner app. Run with python3 -m learning.server. Only web/ and media/ are public."""
from __future__ import annotations

import argparse
import base64
import binascii
from collections import deque
import hashlib
import hmac
import json
import logging
import re
import secrets
import subprocess
import tempfile
from threading import Thread
import time
from pathlib import Path

from flask import Flask, g, jsonify, request, send_file, send_from_directory

from . import (ask, clips, learner, live, materials, mockclass, practice, provider, review as reviews, speech,
               teacher, tutor, voice)
from .gloss import Search as Library, gloss
from . import archive, archive_routes
from .lectures import load as load_lectures
from .materials import BANK, LATER, RECHECKS
from .storage import Records
from .learner import COURSES, LESSONS, PARENT, ROOT, InputError, require

COOKIE = "orbit_learner"


def body():
    data = request.get_json(silent=True)
    require(isinstance(data, dict))
    return data


def find(index, key):
    require(type(key) is str and key in index)
    return index[key]


NO_PRACTICE = "There's no practice for this part yet."
STALE = "The student was changed in another tab. Reload to continue."
CHANGED = "Something was saved in another tab. Nothing was restored."
REWORDED = "This course check was updated. Start it again."


def language(data):
    # Rows saved before languages existed are English.
    return data.get("lang", "en") if data else "en"


def still(lesson, topic, cache, src):
    """One cached frame from late in the section, where the picture shows the finished idea."""
    ch = lesson["chapters"][topic]
    at = ch["start"] + .72 * (ch["end"] - ch["start"])
    stat = src.stat()
    key = hashlib.sha256(repr((src.name, stat.st_size, stat.st_mtime_ns, at)).encode()).hexdigest()
    dest = cache / (key + ".jpg")
    if not dest.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            output = Path(temp) / "still.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", str(at), "-i", str(src),
                            "-frames:v", "1", "-q:v", "4", str(output)],
                           capture_output=True, check=True, timeout=20)
            output.replace(dest)
    return f"/clips/{key}.jpg"


def paused(src, at, cache):
    """The frame a learner paused on, as JPEG bytes, cached to the half second."""
    at = round(at * 2) / 2
    stat = src.stat()
    key = hashlib.sha256(repr(("paused", src.name, stat.st_size, stat.st_mtime_ns, at)).encode()).hexdigest()
    dest = cache / (key + ".jpg")
    if not dest.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            output = Path(temp) / "paused.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", str(at), "-i", str(src), "-frames:v", "1",
                            "-vf", "scale=960:-2", "-q:v", "5", str(output)],
                           capture_output=True, check=True, timeout=20)
            output.replace(dest)
    return dest.read_bytes()


class Pace:
    """How often one learner may call an outside service: a count within a stretch of seconds."""

    def __init__(self, clock, count, seconds):
        self.clock, self.count, self.seconds, self.seen = clock, count, seconds, {}

    def wait(self, who):
        """0 and the call is counted, or the whole seconds until the next one is allowed."""
        now = self.clock()
        if len(self.seen) > 4096:
            # Forget learners with nothing recent, so the table cannot grow without end.
            self.seen = {k: v for k, v in self.seen.items() if v and now - v[-1] < self.seconds}
        times = self.seen.setdefault(who, deque())
        while times and now - times[0] >= self.seconds:
            times.popleft()
        if len(times) >= self.count:
            return max(1, int(self.seconds - (now - times[0])) + 1)
        times.append(now)
        return 0


def item_for(lesson, at, topic, kind, engine, *, another):
    fallback = BANK.get(f"{lesson['id']}.{topic}.{kind}")
    if engine:
        try:
            result = practice.extra(lesson, at, topic, kind, engine, retry=another)
            if result:
                return result, True
        except provider.ModelError:
            pass
    return fallback, False


def issue(data, lid, item, variant, counts, **details):
    pending=data["pending"]
    nonce=secrets.token_urlsafe(18)
    pending[nonce]=dict(lesson=lid,item=item,variant=variant,counts=counts,**details)
    while len(pending)>8:
        del pending[next(iter(pending))]
    return dict(id=nonce,question=item["question"],choices=item["choices"],counts=counts,
                lang=item.get("lang","en"),edited=item.get("edited",False))


def warm(finder, pack=None):
    """Load the search model before the first question, for the short films and for each lecture."""
    finder.warm()
    for lesson in (l for c in pack.courses for l in c["lessons"]) if pack else ():
        try:
            pack.search(lesson["id"], "warm", until=lesson["duration"], k=1)
        except Exception as exc:
            logging.getLogger(__name__).warning("Lecture search unavailable (%s)", type(exc).__name__)


def meaning(finder):
    """Matching by meaning for the class archive, or None when the encoder's files are not on this machine.

    The lesson search loads the same encoder. It is loaded once and lent, so it is in memory once.
    """
    if not (ROOT / ".local/gemma/onnx/model_q4.onnx_data").is_file():
        return None
    try:
        from .encoding import Encoder, REVISION
    except ImportError:
        return None

    def load():
        with finder.lock:
            if finder.encoder is None and not finder.disabled:
                finder._load()
            if finder.encoder is not None:
                return finder.encoder
        return Encoder()  # the lesson index is not here, but the encoder is
    return archive.Meaning(load, REVISION[:12])


def create_app(storage=None, engine=None, *, clock=time.time, finder=None, teacher_code=None,
               lectures=None, classmates=0, speaker=None, beyond=True, scribe=None, shelf=None):
    """lectures is an optional learning.lectures.Pack. Its courses exist for this app only.

    classmates adds that many simulated students to the teacher's class view.
    speaker is an optional speech.Sarvam: it answers questions in Ask, turns a spoken
    question into words and reads answers and explanations aloud. Without it Ask answers
    from the course's own words and only the shipped explanation clips can be played.
    beyond=False keeps the tutor to the course material: it may not add a paragraph of its own.
    scribe is an optional speech.Sarvam used only to put uploaded class recordings into words.
    shelf holds the class archive's limits: file_mb, total_mb, minutes of transcription and its price,
    and meaning, the encoder its search matches by meaning with (see meaning()).
    """
    library = lectures.courses if lectures else []
    # This app's catalogue: the shared one plus its own lecture courses.
    COURSES = {**learner.COURSES, **{c["id"]: c for c in library}}
    LESSONS = {**learner.LESSONS, **{l["id"]: l for c in library for l in c["lessons"]}}
    PARENT = {**learner.PARENT, **{l["id"]: c["id"] for c in library for l in c["lessons"]}}
    app = Flask(__name__, static_folder=None)
    app.config.update(MAX_CONTENT_LENGTH=32768)
    folder = Path(storage or ROOT / ".local" / "orbit")
    records = Records(folder)
    app.extensions["records"] = records
    cache = folder / "clips"
    store = archive.Store(records.database, folder / "archive", **(shelf or {}))
    app.extensions["archive"] = store
    voices = folder / "voice"
    search = Library() if finder is None else finder
    # Signs the words this server offers to read aloud, so the speech service reads nothing else.
    seal = secrets.token_bytes(32)
    asking, hearing, saying = Pace(clock, 15, 300), Pace(clock, 20, 300), Pace(clock, 40, 300)

    def sealed(text, lang):
        return hmac.new(seal, f"{lang}\0{text}".encode(), hashlib.sha256).hexdigest()

    def aloud(text, lang):
        """What the page needs to play these words, or None when they cannot be read aloud.

        src lists clips that already exist, one for each piece of the text. Otherwise the page
        asks for each piece with the words and this server's signature on them.
        """
        if not text or lang not in speech.Sarvam.VOICES or len(text) > voice.LONGEST:
            return None
        parts = voice.pieces(text)
        made = [voice.ready(part, lang, voices) for part in parts]
        if parts and all(made):
            return dict(src=[f"/voice/{key}.mp3" for key in made], pieces=len(parts))
        if speaker is None or not parts:
            return None
        return dict(text=text, lang=lang, token=sealed(text, lang), pieces=len(parts))

    def paced(pace, code):
        wait = pace.wait(g.token)
        if wait:
            err = InputError("You have asked a lot in a short time. Try again in a moment.", code, 429)
            err.extra = dict(wait=wait)
            raise err

    def outside(call, *args):
        """One call to the outside service, with its failures in the learner's terms."""
        try:
            return call(*args)
        except provider.ModelError as err:
            logging.getLogger(__name__).warning("Outside service: %s", err)
            reason = getattr(err, "reason", "down")
            if reason == "limit":
                raise InputError("This server has used up its AI allowance. Ask your teacher.", "ask_limit", 503) from None
            if reason == "busy":
                raise InputError("The service is busy. Try again in a moment.", "ask_busy", 503) from None
            raise InputError("The service did not answer. Try again.", "ask_down", 503) from None

    def row(base, persona):
        return base if persona == "asha" else f"{base}~{persona}"

    def persona_of(data):
        # Rows saved before personas existed: a sample row was always Asha.
        return data.get("persona", "asha" if data["sample"] else "")

    def marker(token, data):
        """Names one student's record as it is now, without giving away its key.

        It changes when the browser moves to its other student and when a record is
        started fresh or restored, so two cleared records never look alike.
        """
        return hashlib.sha256(f"{token}:{data.get('epoch', '')}".encode()).hexdigest()[:16]

    def version(token, data):
        """Names everything saved for one student as it is now. Any saved change gives another."""
        saved = json.dumps([token, data], sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(saved.encode()).hexdigest()[:16]

    def same_student(data):
        # Runs inside the write transaction, so a reset or a switch that lands between this
        # request's first check and its write is still caught.
        shown = g.get("shown")
        require(shown is None or shown == marker(g.token, data), STALE, "persona_changed", 409)

    def timed(data):
        """When a question is served, kept only while the learner's activity switch is on."""
        return dict(shown=clock()) if data["signals"] else {}

    def edit():
        """This request's own record, open for writing."""
        return records.edit(g.token, guard=same_student)

    def dashboard(data):
        decided = content.saved()
        view = learner.dashboard(data,clock(),lambda lid,topic:content.single(lid,topic,decided))
        view["shown"] = marker(g.token, data)
        view["sessions"] = sessions([c["id"] for c in view["courses"] if c["enrolled"]])
        # What Ask can do on this server: answers written by a model, and spoken questions and answers.
        view["ask"] = dict(ai=speaker is not None, voice=speaker is not None, beyond=bool(beyond))
        # How many archive items this learner can open, for the link to the archive.
        view["archive"] = len(store.items(live.owner(), [c["id"] for c in view["courses"] if c["enrolled"]], archive.OPEN))
        base = g.token.split("~")[0]
        for p in view["personas"]:
            # Which of the two this page is, also after "Start fresh" has taken the sample away.
            p["here"] = row(base, p["id"]) == g.token
            saved = records.get(row(base, p["id"]))
            if saved:
                # The language that student uses, and whether "Start fresh" has replaced them.
                p.update(name=saved["name"] or p["name"], lang=language(saved),
                         sample=persona_of(saved) == p["id"], version=version(row(base, p["id"]), saved))
        for c in view["courses"]:
            for l in c["lessons"]:
                # What the learner can open per section. Nothing about the items themselves.
                l["sections"] = content.sections(LESSONS[l["id"]], decided)
        # A review whose question the teacher has withdrawn cannot be started, so it is not due.
        view["review"]["due"] = [r for r in view["review"]["due"] if content.approved(
            f"{r['lesson']}.{r['topic']}." + ("review" if r["lesson"] in learner.LESSONS else "quiz"), decided)]
        return materials.state_text(view, view["lang"])

    @app.before_request
    def local_only():
        g.library = learner.EXTRA.set(library)
        if not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::\d{1,5})?", request.host):
            return jsonify(error="Use the local app address.", code="local_address"), 403
        if re.fullmatch(r"/api/teacher/sessions/[^/]+/attendance", request.path):
            # An attendance export is the one upload larger than a form.
            request.max_content_length = 262144
        if request.path in ("/api/ask", "/api/listen"):
            # A question may carry a picture, and a spoken one is a short recording.
            request.max_content_length = 1_100_000
        origin = request.headers.get("Origin")
        if (request.headers.get("Sec-Fetch-Site") == "cross-site" and request.method != "GET"
                or origin and origin != request.host_url.rstrip("/")):
            return jsonify(error="Open this lesson in the original tab.", code="original_tab"), 403
        if request.method == "POST" and not request.is_json:
            return jsonify(error="The request could not be read.", code="unreadable"), 415
        g.token = request.cookies.get(COOKIE)
        # A learner's cookie names this browser's first student or its second. Any other row
        # of the browser, such as a simulated classmate, is the teacher's to read.
        if g.token and "~" in g.token and g.token.partition("~")[2] not in learner.SAMPLES:
            g.token = None
        g.issue = False
        g.shown = None
        # A tab says which student record it is showing. If another tab switched student
        # or started that record afresh since, a change from this one would land on the wrong one.
        shown = request.headers.get("X-Orbit-Shown")
        if (shown is not None and request.method != "GET" and request.path.startswith("/api/")
                and not request.path.startswith(("/api/teacher/", "/api/persona"))):
            # Checked here to refuse early, and again inside each write (see edit below).
            g.shown = shown
            current = records.get(g.token)
            if current is not None and shown != marker(g.token, current):
                return jsonify(error=STALE, code="persona_changed"), 409

    @app.after_request
    def headers(response):
        if getattr(g, "issue", False):
            response.set_cookie(COOKIE, g.token, httponly=True, samesite="Strict", max_age=60*60*24*90)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        # Lectures play in YouTube's own embed. Allow its player script and that one
        # frame host. Images, media, styles and requests still come from this app only.
        # An uploaded file sets its own, tighter rule.
        response.headers.setdefault("Content-Security-Policy", (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; "
            "script-src 'self' https://www.youtube.com/iframe_api https://www.youtube.com/s/player/; "
            "frame-src https://www.youtube-nocookie.com"))
        if request.path.startswith(("/api/", "/clips/", "/voice/", "/archive/")):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.teardown_request
    def forget_library(_):
        if "library" in g:
            learner.EXTRA.reset(g.pop("library"))

    @app.errorhandler(InputError)
    def bad(err):
        # A refusal from a meeting provider also names the provider, for the browser's own wording.
        return jsonify(error=str(err), code=err.code, **getattr(err, "extra", {})), err.status

    # Registered after the guards above, so they apply to every teacher route.
    # Lecture questions are drafts until a teacher approves them.
    staff = teacher.register(app, records, teacher_code, clock, courses=library,
                             drafts=lectures.items if lectures else None, classmates=classmates)
    sessions = live.register(app, staff, records, clock, store.material)
    archive_routes.register(app, staff, records, clock, store, scribe, gloss)
    content = staff.content

    @app.get("/")
    def home():
        return send_from_directory(ROOT / "web", "index.html")

    @app.get("/assets/<path:file>")
    def assets(file):
        return send_from_directory(ROOT / "web", file)

    @app.get("/media/<lesson>.<extension>")
    def video(lesson, extension):
        # Hindi captions are optional files named <lesson>.hi.vtt. A YouTube lecture has no local media.
        lid, _, tag = lesson.partition(".")
        if (lid not in LESSONS or (tag, extension) not in (("", "mp4"), ("", "vtt"), ("hi", "vtt"))
                or learner.external(LESSONS[lid])):
            return "", 404
        return send_from_directory(ROOT / "media", f"{lesson}.{extension}", conditional=True,
                                   mimetype="text/vtt" if extension == "vtt" else "video/mp4")

    @app.get("/lectures/<lesson>/<name>")
    def lecture_file(lesson, name):
        # Only the video and caption files the pack lists for that lesson.
        try:
            path = lectures.file(lesson, name)
        except (AttributeError, FileNotFoundError):
            return "", 404
        return send_file(path, conditional=True,
                         mimetype="text/vtt" if name.endswith(".vtt") else "video/mp4")

    @app.get("/clips/<key>.<extension>")
    def explanation(key, extension):
        if not re.fullmatch(r"[a-f0-9]{64}", key) or extension not in ("mp4", "jpg"):
            return "", 404
        return send_from_directory(cache, f"{key}.{extension}", conditional=True,
                                   mimetype="video/mp4" if extension == "mp4" else "image/jpeg")

    @app.get("/voice/<key>.mp3")
    def spoken_clip(key):
        path = voice.find(key, voices)
        if path is None:
            return "", 404
        return send_file(path, conditional=True, mimetype="audio/mpeg")

    @app.get("/api/state")
    def state():
        data = records.get(g.token)
        if data is None:
            g.token = secrets.token_urlsafe(32)
            g.issue = True
            with records.edit(g.token, create=True) as data:
                pass
        return jsonify(dashboard(data))

    @app.post("/api/find")
    def find_chapter():
        # Queries stay out of URLs, SQLite, analytics and model requests.
        params=body()
        phrase=params.get("q")
        preview=params.get("preview",False)
        require(type(preview) is bool)
        options={"preview":True} if preview else {}
        require(isinstance(phrase,str) and 2<=len(phrase.strip()) and len(phrase)<=180
                and all(ch.isprintable() or ch.isspace() or ch in "\u200c\u200d" for ch in phrase),
                "Try a short description of the idea or picture.", "search_input")
        if "lesson" in params or "at" in params:
            lesson=find(LESSONS,params.get("lesson"))
            lid=lesson["id"]
            at=params.get("at")
            require(learner.numeric(at) and 0<=at<=learner.length(lesson)+.05)
            data=records.get(g.token)
            require(data and PARENT[lid] in data["enrolled"])
            saved=data["progress"].get(lid,{})
            reached=saved.get("reached",saved.get("position",0))
            require(at<=reached+.001,
                    "Pause again after your progress saves.", "save_first")
            if learner.external(lesson):
                # YouTube lecture sections are outside the on-device index. The section list still works.
                return jsonify(available=False, hits=[])
            eligible=learner.finished(data,lesson,min(at,reached))
            if lid not in learner.LESSONS:
                # A library lecture is searched by caption passage, and only up to the pause.
                until=min(at,reached)
                try:
                    # Captions are English, so a Roman-Hindi question is searched by its English words.
                    found=lectures.search(lid,gloss(phrase)or phrase.strip(),until=until)
                except Exception as exc:
                    # As in lookup.py: an encoder error can carry the phrase, so log its type only.
                    logging.getLogger(__name__).warning("Lecture search unavailable (%s)",type(exc).__name__)
                    found=None
                hits=found and [
                    dict(lesson=lid,start=h["start"],end=h["end"],text=h["text"],lang="en",
                         topic=next(i for i,ch in enumerate(lesson["chapters"])
                                    if h["start"]<ch["end"] or ch is lesson["chapters"][-1]))
                    for h in found if h["end"]<=until]
            else:
                hits=search.within(phrase.strip(),lid,eligible,**options) if eligible else []
        else:
            hits=search.search(phrase.strip(),**options)
        lang=language(records.get(g.token))
        for h in hits or []:
            if "preview" in h:
                h["preview"]=materials.preview_text(LESSONS[h["lesson"]],h["topic"],h["preview"],lang)
        return jsonify(available=hits is not None, hits=hits or [])

    @app.post("/api/suggestion")
    def suggestions():
        params=body()
        c=find(COURSES,params.get("course"))
        with edit() as data:
            learner.suggestion(data,c["id"],params.get("hidden"))
        return jsonify(dashboard(data))

    @app.post("/api/profile")
    def preferences():
        params = body()
        with edit() as data:
            learner.set_preferences(data, params)
        return jsonify(dashboard(data))

    @app.post("/api/persona")
    def persona():
        params = body()
        chosen, restore = params.get("id"), params.get("restore", False)
        require(type(chosen) is str and chosen in learner.SAMPLES and type(restore) is bool)
        current = records.get(g.token)
        require(current is not None, "Refresh this page to start a new session.", "session_missing")
        base = g.token.split("~")[0]
        target = row(base, chosen)
        if restore:
            # Bring sample students back after "Start fresh". Their history is replaced, so the
            # tab asking must say what it means to replace: the student it is showing, and what is
            # saved for every student it restores, None for one with nothing saved yet. All of them
            # are restored in one write or none is, so no save made in another tab after the page
            # read them can be wiped, whichever student it was made for.
            shown, was = request.headers.get("X-Orbit-Shown"), params.get("was")
            require(type(was) is dict and chosen in was and was.keys() <= learner.SAMPLES.keys()
                    and all(v is None or type(v) is str for v in was.values()))
            rows = {row(base, student): student for student in was}

            def fresh(found):
                # Runs once the write lock is held. No other write can land after that.
                own = found[g.token] if g.token in found else records.get(g.token)
                require(own is not None and shown == marker(g.token, own), STALE, "persona_changed", 409)
                require(all((data and version(token, data)) == was[rows[token]] for token, data in found.items()),
                        CHANGED, "samples_changed", 409)
            records.replace({token: dict(learner.new_record(student), epoch=secrets.token_urlsafe(12))
                             for token, student in rows.items()}, fresh)
        elif target != g.token:
            # A switch is saved on the student it goes to. A restore that read what is saved before
            # the switch then names an older record, and is refused even if it was already on its way.
            with records.edit(target, start=True, sample=chosen) as data:
                data["switches"] = data.get("switches", 0) + 1
        g.token = target
        g.issue = True
        return jsonify(dashboard(records.get(target)))

    @app.post("/api/mark")
    def mark():
        """Saves a change on the record the page is showing, and nothing else.

        For a page whose restore got no answer: once this is saved, that restore names an older
        record and is refused even if it is still on its way. The page must name the record it
        means, checked again inside the write, and the browser stays on the student it is on.
        """
        body()
        require(g.shown is not None)
        with edit() as data:
            data["switches"] = data.get("switches", 0) + 1
        return jsonify(dashboard(data))

    @app.post("/api/language")
    def set_language():
        lang = body().get("lang")
        require(lang in ("en", "hi"))
        with edit() as data:
            data["lang"] = lang
        return jsonify(dashboard(data))

    @app.post("/api/reset")
    def reset():
        require(body().get("confirm") is True)
        # Only this row. The other seeded student keeps their history.
        with edit() as data:
            kept = dict(signals=data["signals"], lang=language(data))
            data.clear()
            data.update(learner.new_record(sample=False), **kept, epoch=secrets.token_urlsafe(12))
        return jsonify(dashboard(data))

    def entry_stamp(lesson, lang):
        """Names an entry question as one learner reads it: its words and the order of its
        choices, as shown and in English. An answer is a choice number, so it counts only for these.

        The answer key is left out, or the page could find it by trying each number. A key
        corrected under the same choices marks the same words the learner chose.
        """
        key, shown = lesson["diagnostic"], materials.lesson_text(lesson, lang)["diagnostic"]
        return materials.pairing(shown["question"], shown["choices"], key["question"], key["choices"])

    @app.get("/api/entry/<course>")
    def entry(course):
        c = find(COURSES, course)
        lang = language(records.get(g.token))
        return jsonify([{"id":l["id"], "title":shown["title"], "stamp":entry_stamp(l, lang),
                         "question":shown["diagnostic"]["question"], "choices":shown["diagnostic"]["choices"]}
                        for l, shown in ((l, materials.lesson_text(l, lang)) for l in c["lessons"])
                        if "diagnostic" in l])

    @app.post("/api/path")
    def tailor():
        params = body()
        c = find(COURSES, params.get("course"))
        answers, seen = params.get("answers", {}), params.get("seen", {})
        asked = {l["id"]: l for l in c["lessons"] if "diagnostic" in l}
        require(isinstance(answers, dict) and isinstance(seen, dict) and answers.keys() <= asked.keys())
        with edit() as data:
            # Before anything is saved: a question rebuilt since it was read is not marked. The
            # choice number would be read against other words, and the first answer is the one kept.
            lang = language(data)
            marks = {lid: entry_stamp(asked[lid], lang) for lid in answers}
            require(all(mark is not None and seen.get(lid) == mark for lid, mark in marks.items()),
                    REWORDED, "entry_changed", 409)
            results = learner.set_path(data, c, params.get("budget"), answers, clock())
            for r in results:
                r["explanation"] = materials.lesson_text(
                    LESSONS[r["lesson"]], language(data))["diagnostic"]["explanation"]
        return jsonify(results=results, state=dashboard(data))

    @app.post("/api/view")
    def view():
        params = body()
        lesson = find(LESSONS, params.get("lesson"))
        lid = lesson["id"]
        events = params.get("events", [])
        require(isinstance(events, list) and len(events) <= 32)
        # The player numbers its saves within one opening of a lesson, so a save that arrives
        # twice or late is told apart from the learner playing the same stretch again.
        play, count = params.get("play"), params.get("n")
        require(play is None and count is None
                or type(play) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,40}", play)
                and type(count) is int and 0 < count < 10**9)
        playing = params.get("playing", False)
        require(type(playing) is bool)
        with edit() as data:
            require(PARENT[lid] in data["enrolled"])
            saved = learner.save_view(data, lesson, params.get("position"), params.get("ranges"), when=clock(),
                                      save=play and (play, count), playing=playing)
            for event in () if saved.pop("repeat", False) else events:
                require(type(event) is dict and event.get("type") != "watch")
                learner.record_event(data, lid, event.get("type"), event.get("value"))
            if learner.external(lesson):
                saved["done"] = learner.sections(data, lesson)
            return jsonify(**saved, watched=learner.watched(data, lid),
                           **learner.path(data, COURSES[PARENT[lid]]))

    @app.post("/api/section")
    def section():
        # Only for a lecture whose embed could not play. The mark opens that section's
        # practice. Watch time still comes from played seconds alone.
        params = body()
        lesson = find(LESSONS, params.get("lesson"))
        with edit() as data:
            require(PARENT[lesson["id"]] in data["enrolled"])
            learner.mark_section(data, lesson, params.get("topic"))
            return jsonify(done=learner.sections(data, lesson))

    @app.post("/api/study")
    def study():
        params = body()
        lesson = find(LESSONS, params.get("lesson"))
        lid = lesson["id"]
        at, kind = params.get("at"), params.get("kind")
        require(kind in ("quiz", "explain") and learner.numeric(at) and 0 <= at <= learner.length(lesson)+.5)
        topic = params.get("topic")
        fresh = params.get("fresh", False)
        wants_video = params.get("video", True)
        require(type(fresh) is bool and type(wants_video) is bool and "example" not in params)
        with edit() as data:
            require(PARENT[lid] in data["enrolled"])
            epoch = data["epoch"]
            saved = data["progress"].get(lid,{})
            reached = saved.get("reached",saved.get("position",0))
            require(at <= reached+.05,
                    "Return to the lesson and pause again after your progress saves.", "save_first")
            # Tolerate small clock differences, but never give a model or a quiz
            # access to an interval beyond the saved position or the actual pause.
            at = min(at,reached)
            previous = {learner.topic_of(a) for a in data["attempts"]
                        if a["lesson"] == lid and a["kind"]=="practice"}
            # A film opens a section at its end. A YouTube lecture also needs that section played.
            finished = learner.finished(data, lesson, at)
            def follow_up(i):
                # The first question was missed and its follow-up is still approved. This holds
                # even after the teacher withdraws the first question.
                return (learner.variants_seen(data,lid,i) == {0} and not fresh
                        and not learner.checks(data).get((lid,i), {}).get("correct")
                        and content.approved(f"{lid}.{i}.recheck"))
            if kind == "quiz" and "topic" not in params:
                # Choose among the finished sections that have an approved question to serve.
                ready = [i for i in finished if content.approved(f"{lid}.{i}.quiz") or follow_up(i)]
                gaps = [i for (lesson_id,i),a in learner.checks(data).items()
                        if lesson_id==lid and not a["correct"] and i in ready
                        and len(learner.variants_seen(data,lid,i))<2]
                topic = gaps[-1] if gaps else learner.choose_topic(lesson, at, data["activity"], previous, finished)
                if topic not in ready and ready:
                    topic = ready[-1]
            ch = tutor.source(lesson, at, topic) if topic in finished else None
            require(ch is not None, "Finish this part of the lesson first.", "not_reached")
            lang = language(data)
            # Approved items only, with the teacher's edits. The follow-up is fetched further down.
            second = kind == "quiz" and lid in learner.LESSONS and follow_up(topic)
            prepared, stamp = (None, None) if second else content.served("study", f"{lid}.{topic}.{kind}", lang)
            chapter = materials.lesson_text(lesson, lang)["chapters"][topic]
            if kind == "explain":
                learner.record_event(data, lid, "explain", chapter["start"])
            else:
                learner.record_event(data, lid, "help", at)
            seen = learner.variants_seen(data,lid,topic)
            needs_check = not learner.checks(data).get((lid,topic), {}).get("correct")
            # One question to serve: a lecture section, or a follow-up the teacher has withdrawn.
            single = content.single(lid, topic)
        # The first question has an edited, checked answer key. An on-demand
        # variant is extra practice and cannot steer the learner's path.
        # Lecture sections serve their teacher-approved item only, never one made on demand.
        lecture = lid not in learner.LESSONS
        # Orbit never copies frames from a creator's YouTube lecture. Its steps are read as text.
        foreign = learner.external(lesson)
        item, live = item_for(lesson, at, topic, kind, engine if fresh and not lecture else None,
                              another=topic in previous)
        common = dict(topic=topic, title=chapter["title"], start=chapter["start"], live=live,
                      canCreate=engine is not None and not lecture and (not fresh or live))
        if not live:
            item = prepared
        if kind == "explain":
            video = image = None
            # The rendered clip cannot draw Devanagari, so Hindi gets the step cards alone.
            if wants_video and lang != "hi" and not lecture and not foreign:
                try:
                    key = clips.clip(lesson, topic, item["steps"], cache, live=live)
                    video = f"/clips/{key}.mp4"
                except (OSError, subprocess.SubprocessError, ValueError):
                    # The same three steps are readable when the encoder is unavailable.
                    pass
            try:
                if not foreign:
                    image = still(lesson, topic, cache, lectures.file(lid, lesson["media"]) if lecture
                                  else ROOT / "media" / (lid + ".mp4"))
            except (OSError, subprocess.SubprocessError):
                pass
            return jsonify(**common, end=chapter["end"], visual=chapter["visual"], image=image,
                           steps=item["steps"], quote=item["quote"], video=video,
                           voice=aloud(voice.narration(chapter["title"], item["steps"]), item.get("lang", "en")),
                           lang=item.get("lang","en"), edited=item.get("edited",False),
                           fallback=fresh and not live)
        variant = 0
        # With one question, a second request repeats it without credit.
        if seen == {0} and not fresh and needs_check and not single:
            variant = 1
            item, stamp = content.served("recheck", f"{lid}.{topic}.quiz", lang)
        # The stamp names the wording read above, in the same read. If the teacher rejects or
        # rewords the item at any time after that read, the answer is refused.
        key = f"{lid}.{topic}." + ("recheck" if variant else "quiz")
        require(item is not None, NO_PRACTICE, "no_practice")
        served = {} if live else dict(key=key, stamp=stamp)
        with edit() as data:
            require(PARENT[lid] in data["enrolled"])
            require(data["epoch"] == epoch, "Your profile changed. Start a new check.", "profile_changed")
            counts = not fresh and variant not in learner.variants_seen(data,lid,topic)
            q=issue(data,lid,item,variant,counts,fallback=fresh and not live,**timed(data),**served)
        return jsonify(**common,**q,followUp=bool(variant),single=single)

    @app.post("/api/ask")
    def ask_course():
        """One message to the tutor, asked beside an open lesson and answered from its whole course.

        The message, the picture and the earlier exchanges are used for this answer and then
        dropped: they are not saved, logged or put in a clip's name.
        """
        params = body()
        entry = lesson = lid = None
        if params.get("item") is not None:
            # Asked beside an open archive item: a page of a document or a moment of a class recording.
            entry = store.item(live.owner(), params["item"])
            require(entry and entry["state"] in archive.OPEN and entry["course"] in COURSES,
                    "That item is not in your archive.", "archive_missing", 404)
            course, here = COURSES[entry["course"]], "archive:" + entry["id"]
        else:
            lesson = find(LESSONS, params.get("lesson"))
            lid = here = lesson["id"]
            course = COURSES[PARENT[lid]]
        at, question, frame, sent = params.get("at"), params.get("q"), params.get("frame", False), params.get("picture")
        if entry and entry["kind"] == "document":
            require(type(at) is int and 1 <= at <= max(1, int(entry["size"] or 1)))
        else:
            require(learner.numeric(at) and 0 <= at <= (entry["size"] if entry else learner.length(lesson)) + .5)
        require(type(frame) is bool and not (frame and sent is not None))
        require(type(question) is str and 2 <= len(question.strip()) and len(question) <= ask.QUESTION
                and all(ch.isprintable() or ch.isspace() or ch in "\u200c\u200d" for ch in question),
                "Ask in a sentence or two.", "ask_input")
        question = "\n".join(" ".join(line.split()) for line in question.strip().splitlines() if line.strip())
        try:
            before = ask.earlier(params.get("earlier"))
        except ValueError:
            require(False)
        data = records.get(g.token)
        require(data and course["id"] in data["enrolled"])
        # Counted before the frame is cut, the picture decoded or the lecture searched:
        # a learner over the limit costs this server no more than the checks above.
        paced(asking, "ask_wait")
        foreign, lecture = bool(lesson) and learner.external(lesson), bool(lesson) and lid not in learner.LESSONS
        picture, kind = None, None
        if frame or sent is not None:
            require(speaker is not None, "Pictures need the AI service, which is not connected here.", "ask_picture_off")
            if frame:
                require(not foreign, "This lecture plays from YouTube, so Orbit has no picture of it.", "ask_no_frame")
                require(not entry or entry["ext"] in ("mp4", "webm"), "This item has no picture to send.", "ask_no_frame")
                try:
                    film = (store.path(entry) if entry else lectures.file(lid, lesson["media"]) if lecture
                            else ROOT / "media" / (lid + ".mp4"))
                    picture, kind = paused(film, min(at, entry["size"] if entry else learner.length(lesson)), cache), "frame"
                except (OSError, subprocess.SubprocessError, AttributeError):
                    require(False, "The picture of this moment could not be read. Ask without it.", "ask_no_frame")
            else:
                try:
                    picture, kind = ask.picture(sent), "own"
                except ValueError:
                    require(False, "That picture could not be read. Use a JPEG or PNG photo.", "ask_picture")
        lang = language(data)
        # The whole course, lesson by lesson, in the words this learner reads it in.
        sources, shown = [], {}
        for l in course["lessons"]:
            shown[l["id"]] = text = materials.lesson_text(l, lang)
            for i, ch in enumerate(text["chapters"]):
                sources.append(ask.source(len(sources) + 1, l["id"], text["title"], i, ch["title"],
                                          ch["start"], ch["end"], ch["text"], ch.get("visual", "")))
        english = gloss(question) or ""
        if lecture and not foreign:
            # A long lecture's sections are summaries. Its own captions are quotable too.
            try:
                for h in lectures.search(lid, english or question, until=learner.length(lesson), k=4):
                    topic = next(i for i, ch in enumerate(lesson["chapters"])
                                 if h["start"] < ch["end"] or ch is lesson["chapters"][-1])
                    sources.append(ask.source(len(sources) + 1, lid, shown[lid]["title"], topic,
                                              shown[lid]["chapters"][topic]["title"], h["start"], h["end"], h["text"]))
            except Exception as exc:
                logging.getLogger(__name__).warning("Lecture search unavailable (%s)", type(exc).__name__)
        # The class archive of this course: the passages beside the place the learner has open,
        # then the ones its own search finds for the question. Each is quoted with its page or its time.
        filed, taken = {}, set()
        near = [dict(p, item=entry) for p in store.around(entry, at)] if entry and entry["state"] == archive.READY else []
        for p in near + store.find(live.owner(), [course["id"]], question, english, k=8):
            if (p["item"]["id"], p["n"]) in taken:
                continue
            taken.add((p["item"]["id"], p["n"]))
            recorded = p["item"]["kind"] == "recording"
            sources.append(ask.passage(len(sources) + 1, p["item"]["id"], p["item"]["title"], p["n"],
                                       ask.clock(p["place"]) if recorded else archive_routes.label(p["item"], p["place"]),
                                       p["place"], p["upto"], p["text"], p["item"]["kind"]))
            filed[sources[-1]["n"]] = p["item"]
        if entry and entry["kind"] == "document":
            place = f'The learner has the document "{entry["title"]}" open at {archive_routes.label(entry, at).lower()}.'
        elif entry:
            place = f'The learner has the class recording "{entry["title"]}" open, paused at {ask.clock(at)}.'
        else:
            current = next((ch for ch in shown[lid]["chapters"] if at < ch["end"]), shown[lid]["chapters"][-1])
            place = (f'The learner has the lesson "{shown[lid]["title"]}" open, paused at {ask.clock(at)}, '
                     f'in the section "{current["title"]}".')
        answer, receipt = outside(lambda: ask.reply(
            speaker, course["title"], sources, question, here=here, place=place, before=before, image=picture, kind=kind, extra=english,
            beyond=beyond))
        logging.getLogger(__name__).info("Ask: %s", {k: v for k, v in receipt.items() if k != "model"})
        hinted = []
        cited = {(s["lesson"], s["topic"]) for s in answer["sources"] if "kind" not in s}
        if cited and any(key in cited for key in reviews.schedule(data, clock())):
            # Help on a topic whose review is due is the same help as opening that review's hint.
            with edit() as data:
                for key in sorted(cited & set(reviews.schedule(data, clock()))):
                    data.setdefault("hints", {})[reviews.topic_id(*key)] = True
                    hinted.append(shown[key[0]]["chapters"][key[1]]["title"])
        stills = {}
        for s in [s for s in answer["sources"] if "kind" not in s][:3]:
            source_lesson = LESSONS[s["lesson"]]
            if learner.external(source_lesson):
                continue
            try:
                stills[s["n"]] = still(source_lesson, s["topic"], cache,
                                       lectures.file(s["lesson"], source_lesson["media"]) if s["lesson"] not in learner.LESSONS
                                       else ROOT / "media" / (s["lesson"] + ".mp4"))
            except (OSError, subprocess.SubprocessError, AttributeError):
                pass
        said = "\n".join([p["text"] for p in answer["parts"]] + ([answer["check"]] if answer["check"] else []))
        tongue = voice.spoken(answer["language"]) if answer["mode"] == "ai" else None
        return jsonify(mode=answer["mode"], why=answer["why"], lang=answer["language"] or lang,
                       parts=answer["parts"], check=answer["check"],
                       sources=[dict(n=s["n"], kind=s["kind"], item=s["item"], unit=archive_routes.unit(filed[s["n"]]),
                                     name=s["name"], here=s["lesson"] == here, topic=s["topic"], title=s["title"],
                                     start=s["start"], end=s["end"], image=None, visual="") if "kind" in s else
                                dict(n=s["n"], lesson=s["lesson"], name=s["name"], here=s["lesson"] == here,
                                     topic=s["topic"], title=s["title"], start=s["start"], end=s["end"],
                                     image=stills.get(s["n"]),
                                     visual=shown[s["lesson"]]["chapters"][s["topic"]].get("visual", ""))
                                for s in answer["sources"]],
                       hinted=hinted, voice=aloud(said, tongue) if tongue else None)

    @app.post("/api/listen")
    def listen():
        """A spoken question as words, for the learner to read and send. The recording is not kept."""
        params = body()
        require(speaker is not None, "Voice is not connected on this server.", "voice_off", 404)
        sound, kind = params.get("audio"), params.get("type")
        kind = kind.split(";")[0].strip().lower() if type(kind) is str else ""
        require(kind in ("audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/mpeg")
                and type(sound) is str and 0 < len(sound) <= 1_000_000,
                "That recording could not be read. Try again.", "voice_input")
        try:
            raw = base64.b64decode(sound, validate=True)
        except (binascii.Error, ValueError):
            require(False, "That recording could not be read. Try again.", "voice_input")
        require(records.get(g.token) is not None)
        paced(hearing, "ask_wait")
        heard, tongue = outside(speaker.hear, raw, kind)
        heard = " ".join(heard.split())[:ask.QUESTION]
        require(len(heard) >= 2, "No words were heard. Try again, a little closer to the microphone.", "voice_unclear", 422)
        return jsonify(text=heard, lang=tongue)

    @app.post("/api/speak")
    def speak():
        """Reads aloud words this server offered, and no others: the page sends them back signed.

        A long text is read a piece at a time. The page names the piece it wants next.
        """
        params = body()
        text, tongue, token, piece = params.get("text"), params.get("lang"), params.get("token"), params.get("piece", 0)
        require(type(text) is str and type(tongue) is str and type(token) is str and len(token) == 64
                and tongue in speech.Sarvam.VOICES
                and hmac.compare_digest(token.encode(), sealed(text, tongue).encode()),
                "That can no longer be read aloud. Ask again.", "voice_closed")
        parts = voice.pieces(text)
        require(type(piece) is int and 0 <= piece < len(parts))
        require(speaker is not None, "Voice is not connected on this server.", "voice_off", 404)
        require(records.get(g.token) is not None)
        words = parts[piece]
        key = voice.name(words, tongue)
        # Two requests for the same words, from two tabs, are made once: the second waits and finds the clip.
        with voice.making(key):
            made = voice.ready(words, tongue, voices)
            if not made:
                paced(saying, "ask_wait")
                # A formula is put into words first. The clip is kept under the words on the page.
                said = outside(ask.spoken, speaker, words)
                require(said and len(said) <= 2400, "This answer cannot be read aloud. Read it on the page.", "voice_unreadable", 422)
                made = outside(voice.clip, speaker, said, tongue, voices, key)
        return jsonify(src=f"/voice/{made}.mp3", pieces=len(parts))

    @app.post("/api/later")
    def later():
        params=body()
        lesson=find(LESSONS,params.get("lesson"))
        lid=lesson["id"]
        i=params.get("topic")
        action=params.get("action","start")
        require(type(i) is int and 0<=i<len(lesson["chapters"]) and action in ("start","hint","snooze"))
        ref=reviews.topic_id(lid,i)
        with edit() as data:
            now=clock()
            lang=language(data)
            chapter=materials.lesson_text(lesson,lang)["chapters"][i]
            due=reviews.schedule(data,now).get((lid,i))
            require(PARENT[lid] in data["enrolled"] and due,
                    "This review is no longer due. Refresh to see what’s ready.", "review_closed")
            if action=="hint":
                data.setdefault("hints",{})[ref]=True
                return jsonify(text=chapter["text"],start=chapter["start"],end=chapter["end"])
            if action=="start":
                # A lecture section's one approved question also serves as its review.
                item,stamp=content.served("later" if lid in learner.LESSONS else "study",ref+".quiz",lang)
                key=ref+(".review" if lid in learner.LESSONS else ".quiz")
                q=issue(data,lid,item,2,True,due=list(due),key=key,stamp=stamp,**timed(data))
                return jsonify(**q,topic=i,title=chapter["title"],start=chapter["start"],
                               hint=chapter["text"] if data.get("hints",{}).get(ref) else None)
            data.setdefault("snooze",{})[ref]=now+reviews.DELAY
        return jsonify(dashboard(data))

    @app.post("/api/review")
    def review():
        params = body()
        lesson = find(LESSONS, params.get("lesson"))
        with edit() as data:
            topic = params.get("topic")
            learner.close_review(data,lesson["id"],topic,content.single(lesson["id"],topic))
        return jsonify(dashboard(data))

    @app.post("/api/check")
    def submit():
        params = body()
        choice = params.get("choice")
        require(type(choice) is int and choice in range(3))
        with edit() as data:
            pending = data["pending"]
            key = params.get("id")
            require(type(key) is str and key in pending, "This check has closed. Start a new one.", "check_closed")
            task = pending.pop(key)
            lesson, item = find(LESSONS, task["lesson"]), task["item"]
            # A question the teacher rejected or reworded after it was read for this learner earns
            # nothing. Only an extra question made on demand carries no stamp, and it never counts;
            # a stampless question that would count was issued before stamps existed.
            credit = task.get("counts") is True or task.get("variant") == 2
            current = (task.get("stamp") is not None and content.stamp(task["key"]) == task["stamp"]
                       if "key" in task else not credit)
            if current and item.get("lang") == "hi":
                # A Hindi question is marked by the English choice number. It counts only while
                # the same Hindi words would be served for it now, so a translation rebuilt since,
                # or one an earlier build served without checking the pair, is not marked.
                variant = task.get("variant")
                name = ("recheck" if variant == 1 else "study" if variant != 2 or lesson["id"] not in learner.LESSONS
                        else "later")
                try:
                    again = content.served(name, f"{lesson['id']}.{item.get('topic')}.quiz", "hi")[0]
                except learner.InputError:
                    again = {}
                current = all(again.get(k) == item.get(k) for k in ("lang", "question", "choices"))
            # A refused question stays closed: the removal above is saved, and nothing else is.
            if current:
                # The answer is kept with its wording in the teacher's language.
                wording = content.look(task["key"])[0] if "key" in task else item
                ok = item["answer"] == choice
                lid=lesson["id"]
                topic=item["topic"]
                ch=lesson["chapters"][topic]
                now=clock()
                ref=reviews.topic_id(lid,topic)
                variant = task.get("variant")
                seen=learner.variants_seen(data,lid,topic)
                # How long the answer took, by this server's clock. Over an hour is a tab left open.
                took = now-task["shown"] if type(task.get("shown")) in (int,float) else -1
                took = round(took,1) if 0<=took<=3600 else None
                counts = (task.get("counts") is True and type(variant) is int
                          and variant in (0,1) and variant not in seen)
                feedback=None
                used_hint=False
                if variant==2:
                    due=reviews.schedule(data,now).get((lid,topic))
                    require(due and list(due)==task.get("due"), "This review has closed. Refresh your profile.",
                            "review_closed")
                    used_hint=data.get("hints",{}).pop(ref,False)
                    data.get("snooze",{}).pop(ref,None)
                    counts=True
                    learner.record_answer(data,lesson,ok,"later",topic=topic,variant=2,when=now,
                                          choice=choice,hint=used_hint,item=wording,
                                          asked=teacher.asked(wording),took=took)
                elif counts:
                    learner.record_answer(data,lesson,ok,"practice",topic=topic,variant=variant,
                                          when=now,choice=choice,item=wording,
                                          asked=teacher.asked(wording),took=took)
                    if not ok:
                        feedback=content.note(lid,topic,variant,choice,language(data))
                elif task.get("fallback") and not seen:
                    # A fallback requested before the first check has now shown its
                    # key. A different question is still available for credit.
                    data.setdefault("revealed", []).append(f"{lesson['id']}.{item['topic']}")
        require(current, "Your teacher has changed this question. Start a new check.", "item_withdrawn")
        return jsonify(correct=ok, answer=item["answer"], explanation=item["explanation"],
                       choiceFeedback=feedback, hintUsed=used_hint,
                       evidence=dict(lesson=lid,start=ch["start"],end=ch["end"]),
                       quote=item["quote"],counts=counts,lang=item.get("lang","en"),
                       edited=item.get("edited",False),
                       # Another question exists only when the follow-up is there to serve.
                       canRetry=len(learner.variants_seen(data,lid,topic))<2 and not content.single(lid,topic),
                       state=dashboard(data))
    return app


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--storage", type=Path)
    p.add_argument("--live", action="store_true", help="Generate new help on demand with a finite call allowance.")
    p.add_argument("--opencode", action="store_true", help="Also look for the local OpenCode API key.")
    p.add_argument("--teacher-code", type=lambda s: re.fullmatch(r"\d{6}", s)[0],
                   help="Six digits for the teacher view. Random when omitted.")
    p.add_argument("--classmates", type=int, default=0, choices=range(mockclass.LIMIT + 1), metavar="N",
                   help=f"Add N simulated classmates (up to {mockclass.LIMIT}) to the teacher's class view.")
    p.add_argument("--no-lectures", action="store_true",
                   help="Leave out the local lecture library in .local/lectures.")
    p.add_argument("--limit", type=int, default=40, help="Maximum model requests for this server process.")
    p.add_argument("--questions", type=int, default=300,
                   help="With --live and SARVAM_API_KEY: maximum Ask answers, and spoken questions, for this process.")
    p.add_argument("--course-only", action="store_true",
                   help="Keep the tutor to the course material. It may not add explanation of its own.")
    p.add_argument("--speech", type=int, default=60000,
                   help="With --live and SARVAM_API_KEY: maximum characters read aloud for this process.")
    p.add_argument("--archive-mb", type=int, nargs=2, default=(200, 2000), metavar=("FILE", "TOTAL"),
                   help="Largest file a trainer may upload to the class archive, and the archive's size in all, in MB.")
    p.add_argument("--transcribe", type=int, default=0, metavar="MINUTES",
                   help="With --live and SARVAM_API_KEY: minutes of uploaded class recordings this process may "
                        "put into words. 0 leaves transcripts to captions files.")
    args = p.parse_args()
    engine = None
    if args.live and args.limit > 0:
        try:
            engine = provider.Luna(provider.credential(opencode=args.opencode), limit=args.limit, timeout=18)
        except provider.ModelError:
            print("No API key available. Using the prepared study set.")
    speaker = None
    if args.live and args.questions > 0:
        try:
            speaker = speech.Sarvam(speech.credential(), questions=args.questions, clips=args.questions,
                                      characters=args.speech)
        except provider.ModelError:
            print("No SARVAM_API_KEY. Ask answers from the lesson text, and only the prepared clips play.")
    scribe = None
    if args.live and args.transcribe > 0:
        try:
            # Its own allowance, so a long recording cannot use up the trainees' spoken questions.
            scribe = speech.Sarvam(speech.credential(), questions=0, clips=args.transcribe * 60 // archive.SHORTEST + 10,
                                   characters=0, timeout=40)
        except provider.ModelError:
            print("No SARVAM_API_KEY. Class recordings get their words from a captions file.")
    finder = Library()
    code = args.teacher_code or teacher.new_code()
    pack = None if args.no_lectures else load_lectures(ROOT / ".local" / "lectures")
    app = create_app(args.storage, engine, finder=finder, teacher_code=code, lectures=pack,
                     classmates=args.classmates, speaker=speaker, beyond=not args.course_only, scribe=scribe,
                     shelf=dict(file_mb=args.archive_mb[0], total_mb=args.archive_mb[1],
                                minutes=args.transcribe if scribe else 0, price=speech.Sarvam.HEAR_PRICE,
                                meaning=meaning(finder)))
    print("Archive search: by words and by meaning" if app.extensions["archive"].meaning
          else "Archive search: by words. The on-device encoder is not installed.")
    if speaker:
        print(f"Ask and voice: connected ({args.questions} answers, {args.speech} spoken characters)")
    if scribe:
        print(f"Class recordings: up to {args.transcribe} minutes can be transcribed")
    if pack:
        print(f"Lecture library: {sum(len(c['lessons']) for c in pack.courses)} lectures")
    print(f"Teacher view: http://127.0.0.1:{args.port}/teacher  (code {code})")
    # Avoid a multi-second model load on the first search. Browsing stays available
    # during startup and no recording or learner data is needed to initialise it.
    if (ROOT / ".local/gemma/onnx/model_q4.onnx_data").is_file():
        Thread(target=warm, args=(finder, pack), name="local-search", daemon=True).start()
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
