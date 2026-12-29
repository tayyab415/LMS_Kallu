"""The class archive over HTTP: a trainer uploads and manages, a trainee browses, searches and opens.

An item belongs to the class of the browser that uploaded it, the same way a live session does.
A trainee sees the items of courses they have joined, once the item can be opened.
"""
from __future__ import annotations

import re

from flask import g, jsonify, request, send_file

from . import archive
from .archive import Refused
from .learner import InputError, require
from .live import owner
from .teacher import run

QUERY = 200  # characters in one search
FILE = re.compile(r"/api/teacher/archive/[a-f0-9]{16}/(file|captions)")
UNITS = {"pdf": "page", "pptx": "slide", "docx": "part", "txt": "part", "md": "part"}


def unit(item):
    """How a place in the item is named: a page, a slide, a part of running text, or a time."""
    return "time" if item["kind"] == "recording" else UNITS[item["ext"]]


def label(item, place):
    """The place in English, for the tutor's material. The page writes its own in the trainee's language."""
    return {"page": "Page", "slide": "Slide", "part": "Part"}[unit(item)] + f" {int(place)}"


def register(app, staff, records, clock, store, scribe, gloss):
    """scribe is the speech service used for transcripts, or None. gloss reads Roman Hindi as English."""

    def refuse(err):
        return InputError(str(err), err.code, 413 if err.code in ("archive_large", "archive_full") else 400)

    def classes():
        return {sid: title for sid, title, course in run(
            records, "SELECT id,title,course FROM sessions WHERE owner=?", (owner(),)) if course in staff.courses}

    def counts():
        """{item: (its passages, the pages or slides that hold them)}"""
        return {key: (parts, places) for key, parts, places in run(
            records, "SELECT item,COUNT(*),COUNT(DISTINCT place) FROM archive_parts GROUP BY item")}

    def view(item, held, passages, staffed):
        """One item as a page gets it. A trainer also sees its state, and what a transcript would cost."""
        out = dict(id=item["id"], course=item["course"], courseTitle=staff.courses[item["course"]]["title"],
                   kind=item["kind"], unit=unit(item), title=item["title"], ext=item["ext"], bytes=item["bytes"],
                   created=item["created"], size=item["size"], lang=item["lang"], words=item["words"],
                   searchable=item["state"] == archive.READY, passages=passages.get(item["id"], (0, 0))[0],
                   # Pages with no text at all (a scan, a picture), and pages some text was left out of
                   # because the file did not give it back readably.
                   blank=max(0, int(item["size"] or 0) - passages.get(item["id"], (0, 0))[1])
                   if item["ext"] in ("pdf", "pptx") and item["state"] in archive.OPEN else 0,
                   lost=item["lost"],
                   # The file is longer than the archive reads: size is how far the reading went.
                   cut=item["cut"],
                   session=item["session"] if item["session"] in held else None,
                   sessionTitle=held.get(item["session"]), inline=item["ext"] in archive.INLINE,
                   video=item["ext"] in ("mp4", "webm"))
        if staffed:
            cost = store.cost(item) if item["kind"] == "recording" and item["state"] in (archive.KEPT, archive.FAILED) else None
            out.update(state=item["state"], note=item["note"],
                       cost=dict(minutes=cost[0], rupees=cost[1]) if cost and scribe is not None else None)
        return out

    def listing():
        store.sweep(clock())
        held, passages = classes(), counts()
        return dict(items=[view(i, held, passages, True) for i in store.items(owner()) if i["course"] in staff.courses],
                    limits=dict(fileBytes=store.file_bytes, totalBytes=store.total_bytes, usedBytes=store.used()),
                    types=dict(recording=sorted(archive.RECORDINGS), document=sorted(archive.DOCUMENTS)),
                    transcribe=dict(on=scribe is not None, minutes=round(store.sound / 60, 1), price=store.price))

    def mine(key):
        staff.roster()
        item = store.item(owner(), key)
        require(item and item["course"] in staff.courses, "That item is no longer in the archive.", "archive_missing", 404)
        return item

    def one(key):
        return next(i for i in listing()["items"] if i["id"] == key)

    def placed(p, item=None):
        """The course and class an item is filed under, checked: (course, class id or None)."""
        course = p.get("course", item and item["course"])
        require(type(course) is str and course in staff.courses, "Choose a course.", "archive_course")
        session = p.get("session", item and item["session"])
        if session is not None:
            found = run(records, "SELECT course FROM sessions WHERE id=? AND owner=?", (session, owner())) \
                if type(session) is str else []
            require(found and found[0][0] == course, "Choose a class of this course.", "archive_class")
        return course, session

    @app.before_request
    def room():
        # A recording is far larger than any form. Only its own route may take one.
        found = FILE.fullmatch(request.path)
        if found and request.method == "PUT":
            request.max_content_length = store.file_bytes if found[1] == "file" else archive.CAPTIONS

    # The trainer

    @app.get("/api/teacher/archive")
    def archive_everything():
        staff.roster()
        return jsonify(listing())

    @app.post("/api/teacher/archive")
    def archive_create():
        """Makes room for one file. The file itself follows, to this item's own address."""
        p = request.get_json(silent=True)
        require(type(p) is dict)
        staff.roster()
        course, session = placed(p)
        try:
            key = store.add(owner(), course, p.get("title"), p.get("name"), p.get("size"), session, clock())
        except Refused as err:
            raise refuse(err) from None
        return jsonify(one(key))

    @app.put("/api/teacher/archive/<key>/file")
    def archive_upload(key):
        item = mine(key)
        declared = request.content_length
        require(declared, "That file is empty.", "archive_empty")
        try:
            if declared > store.file_bytes:
                # Refused before a byte is read, so its row goes here. take() clears up after itself.
                if item["state"] == archive.EMPTY:
                    store.remove(key)
                raise Refused(f"One file can be {store.file_bytes // 1_000_000} MB at most.", "archive_large")
            store.take(item, request.stream)
        except Refused as err:
            raise refuse(err) from None
        return jsonify(one(key))

    @app.put("/api/teacher/archive/<key>/captions")
    def archive_captions(key):
        item = mine(key)
        try:
            store.caption(item, request.get_data())
        except Refused as err:
            raise refuse(err) from None
        return jsonify(one(key))

    @app.post("/api/teacher/archive/<key>/transcribe")
    def archive_transcribe(key):
        """Starts the speech service on a recording. The page has shown the minutes and the price."""
        item = mine(key)
        require(scribe is not None, "Transcription is not connected on this server. Attach a captions file instead.",
                "archive_scribe_off", 404)
        try:
            store.transcribe(item, scribe)
        except Refused as err:
            raise refuse(err) from None
        return jsonify(one(key))

    @app.post("/api/teacher/archive/<key>/read")
    def archive_again(key):
        """Reads a document again after a failure."""
        item = mine(key)
        require(item["state"] == archive.FAILED and item["kind"] == "document", "This item cannot be read again.",
                "archive_state")
        store.reread(key)
        return jsonify(one(key))

    @app.post("/api/teacher/archive/<key>")
    def archive_edit(key):
        item = mine(key)
        p = request.get_json(silent=True)
        require(type(p) is dict and set(p) <= {"title", "course", "session"})
        title = p.get("title", item["title"])
        title = " ".join(title.split()) if type(title) is str else ""
        require(0 < len(title) <= archive.TITLE and all(ch.isprintable() for ch in title),
                "Give the item a title.", "archive_title")
        if "course" in p and p["course"] != item["course"] and "session" not in p:
            p = dict(p, session=None)  # a class belongs to one course
        course, session = placed(p, item)
        store.edit(key, title=title, course=course, session=session)
        return jsonify(one(key))

    @app.delete("/api/teacher/archive/<key>")
    def archive_remove(key):
        mine(key)
        store.remove(key)
        return jsonify(listing())

    @app.get("/api/teacher/archive/<key>")
    def archive_inspect(key):
        """What was read from an item, so a trainer can check a transcript before trainees rely on it."""
        mine(key)
        return jsonify(item=one(key), parts=store.parts(key))

    @app.get("/api/teacher/archive/<key>/file")
    def archive_original(key):
        return served(mine(key))

    # The trainee

    def served(item):
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", item["title"]).strip(". ")[:80] or "file"
        response = send_file(store.path(item), mimetype=archive.TYPES[item["ext"]], conditional=True,
                             as_attachment=item["ext"] not in archive.INLINE, download_name=f"{name}.{item['ext']}")
        # An uploaded file is shown or played as itself. It can never run as a page of this app.
        response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        return response

    def joined():
        data = records.get(g.token)
        require(data is not None)
        return [c for c in data["enrolled"] if c in staff.courses]

    def open_item(key):
        item = store.item(owner(), key)
        require(item and item["state"] in archive.OPEN and item["course"] in joined(),
                "That item is not in your archive.", "archive_missing", 404)
        return item

    @app.get("/api/archive")
    def archive_shelf():
        held, passages = classes(), counts()
        return jsonify(items=[view(i, held, passages, False) for i in store.items(owner(), joined(), archive.OPEN)])

    @app.post("/api/archive/find")
    def archive_find():
        p = request.get_json(silent=True)
        require(type(p) is dict)
        query, only = p.get("q"), p.get("item")
        require(type(query) is str and 2 <= len(query.strip()) and len(query) <= QUERY, "Type a word or two to search for.",
                "archive_query")
        courses = joined()
        if p.get("course") is not None:
            require(p["course"] in courses)
            courses = [p["course"]]
        if only is not None:
            only = open_item(only)["id"]
        held, passages = classes(), counts()
        hits = store.find(owner(), courses, query, gloss(query) or "", k=12, only=only)
        return jsonify(hits=[dict(item=view(h["item"], held, passages, False), n=h["n"], place=h["place"], upto=h["upto"],
                                  text=h["text"], marks=h["marks"]) for h in hits])

    @app.get("/api/archive/<key>")
    def archive_opened(key):
        item = open_item(key)
        return jsonify(item=view(item, classes(), counts(), False), parts=store.parts(key),
                       captions=store.track(item) is not None)

    @app.get("/archive/<key>/file")
    def archive_file(key):
        return served(open_item(key))

    @app.get("/archive/<key>/captions.vtt")
    def archive_track(key):
        text = store.track(open_item(key))
        require(text is not None, status=404)
        return app.response_class(text, mimetype="text/vtt")
