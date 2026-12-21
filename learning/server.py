"""Local learner app. Run with python3 -m learning.server. Only web/ and media/ are public."""
from __future__ import annotations

import argparse
import re
import secrets
import subprocess
from threading import Thread
import time
from pathlib import Path

from flask import Flask, g, jsonify, request, send_from_directory

from . import clips, learner, materials, practice, provider, review as reviews, tutor
from .lookup import Library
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


def item_for(lesson, at, topic, kind, engine, *, another):
    fallback = BANK[f"{lesson['id']}.{topic}.{kind}"]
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
    return dict(id=nonce,question=item["question"],choices=item["choices"],counts=counts)


def create_app(storage=None, engine=None, *, clock=time.time, finder=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(MAX_CONTENT_LENGTH=32768)
    folder = Path(storage or ROOT / ".local" / "orbit")
    records = Records(folder)
    app.extensions["records"] = records
    cache = folder / "clips"
    search = Library() if finder is None else finder

    def dashboard(data):
        return learner.dashboard(data,clock())

    @app.before_request
    def local_only():
        if not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::\d{1,5})?", request.host):
            return jsonify(error="Use the local app address."), 403
        origin = request.headers.get("Origin")
        if (request.headers.get("Sec-Fetch-Site") == "cross-site" and request.method != "GET"
                or origin and origin != request.host_url.rstrip("/")):
            return jsonify(error="Open this lesson in the original tab."), 403
        if request.method == "POST" and not request.is_json:
            return jsonify(error="The request could not be read."), 415
        g.token = request.cookies.get(COOKIE)
        g.issue = False

    @app.after_request
    def headers(response):
        if getattr(g, "issue", False):
            response.set_cookie(COOKIE, g.token, httponly=True, samesite="Strict", max_age=60*60*24*90)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        # Lectures play in YouTube's own embed. Allow its player script and that one
        # frame host. Images, media, styles and requests still come from this app only.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; "
            "script-src 'self' https://www.youtube.com/iframe_api https://www.youtube.com/s/player/; "
            "frame-src https://www.youtube-nocookie.com")
        if request.path.startswith(("/api/", "/clips/")):
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.errorhandler(InputError)
    def bad(err):
        return jsonify(error=str(err)), 400

    @app.get("/")
    def home():
        return send_from_directory(ROOT / "web", "index.html")

    @app.get("/assets/<path:file>")
    def assets(file):
        return send_from_directory(ROOT / "web", file)

    @app.get("/media/<lesson>.<extension>")
    def video(lesson, extension):
        if lesson not in LESSONS or extension not in ("mp4", "vtt") or learner.external(LESSONS[lesson]):
            return "", 404
        return send_from_directory(ROOT / "media", f"{lesson}.{extension}", conditional=True,
                                   mimetype="text/vtt" if extension == "vtt" else "video/mp4")

    @app.get("/clips/<key>.mp4")
    def explanation(key):
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            return "", 404
        return send_from_directory(cache, key + ".mp4", mimetype="video/mp4", conditional=True)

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
                "Try a short description of the idea or picture.")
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
                    "Pause again after your progress saves.")
            if learner.external(lesson):
                # Lecture sections are outside the on-device index. The section list still works.
                return jsonify(available=False, hits=[])
            eligible=learner.finished(data,lesson,min(at,reached))
            hits=search.within(phrase.strip(),lid,eligible,**options) if eligible else []
        else:
            hits=search.search(phrase.strip(),**options)
        return jsonify(available=hits is not None, hits=hits or [])

    @app.post("/api/suggestion")
    def suggestions():
        params=body()
        c=find(COURSES,params.get("course"))
        with records.edit(g.token) as data:
            learner.suggestion(data,c["id"],params.get("hidden"))
        return jsonify(dashboard(data))

    @app.post("/api/profile")
    def preferences():
        params = body()
        with records.edit(g.token) as data:
            learner.set_preferences(data, params)
        return jsonify(dashboard(data))

    @app.post("/api/reset")
    def reset():
        require(body().get("confirm") is True)
        with records.edit(g.token) as data:
            signals = data["signals"]
            data.clear()
            data.update(learner.new_record(sample=False), signals=signals, epoch=secrets.token_urlsafe(12))
        return jsonify(dashboard(data))

    @app.get("/api/entry/<course>")
    def entry(course):
        c = find(COURSES, course)
        return jsonify([{"id":l["id"], "title":l["title"],
                         "question":l["diagnostic"]["question"], "choices":l["diagnostic"]["choices"]}
                        for l in c["lessons"]])

    @app.post("/api/path")
    def tailor():
        params = body()
        c = find(COURSES, params.get("course"))
        with records.edit(g.token) as data:
            results = learner.set_path(data, c, params.get("budget"), params.get("answers", {}))
        return jsonify(results=results, state=dashboard(data))

    @app.post("/api/view")
    def view():
        params = body()
        lesson = find(LESSONS, params.get("lesson"))
        lid = lesson["id"]
        events = params.get("events", [])
        require(isinstance(events, list) and len(events) <= 32)
        with records.edit(g.token) as data:
            require(PARENT[lid] in data["enrolled"])
            saved = learner.save_view(data, lesson, params.get("position"), params.get("ranges"), when=clock())
            for event in events:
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
        with records.edit(g.token) as data:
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
        require(type(fresh) is bool and "example" not in params)
        with records.edit(g.token) as data:
            require(PARENT[lid] in data["enrolled"])
            epoch = data["epoch"]
            saved = data["progress"].get(lid,{})
            reached = saved.get("reached",saved.get("position",0))
            require(at <= reached+.05,
                    "Return to the lesson and pause again after your progress saves.")
            # Tolerate small clock differences, but never give a model or a quiz
            # access to an interval beyond the saved position or the actual pause.
            at = min(at,reached)
            previous = {learner.topic_of(a) for a in data["attempts"]
                        if a["lesson"] == lid and a["kind"]=="practice"}
            ready = learner.finished(data, lesson, at)
            if kind == "quiz" and "topic" not in params:
                gaps = [i for (lesson_id,i),a in learner.checks(data).items()
                        if lesson_id==lid and not a["correct"] and i in ready
                        and len(learner.variants_seen(data,lid,i))<2]
                topic = gaps[-1] if gaps else learner.choose_topic(lesson, at, data["activity"], previous, ready)
            ch = tutor.source(lesson, at, topic) if topic in ready else None
            require(ch is not None, "Finish this part of the lesson first.")
            chapter = lesson["chapters"][topic]
            if kind == "explain":
                learner.record_event(data, lid, "explain", chapter["start"])
            else:
                learner.record_event(data, lid, "help", at)
            seen = learner.variants_seen(data,lid,topic)
            needs_check = not learner.checks(data).get((lid,topic), {}).get("correct")
        # The first question has an edited, checked answer key. An on-demand
        # variant is extra practice and cannot steer the learner's path.
        item, live = item_for(lesson, at, topic, kind, engine if fresh else None,
                              another=topic in previous)
        common = dict(topic=topic, title=chapter["title"], start=chapter["start"], live=live,
                      canCreate=engine is not None and (not fresh or live))
        if kind == "explain":
            try:
                # Orbit never copies frames from a creator's lecture. Its steps are read as text.
                key = None if learner.external(lesson) else clips.clip(lesson, topic, item["steps"], cache, live=live)
                video = key and f"/clips/{key}.mp4"
            except (OSError, subprocess.SubprocessError, ValueError):
                # The same three steps are readable when the encoder is unavailable.
                video = None
            return jsonify(**common, steps=item["steps"], quote=item["quote"], video=video,
                           fallback=fresh and not live)
        variant = 0
        if seen == {0} and not fresh and needs_check:
            variant = 1
            item = RECHECKS[f"{lid}.{topic}.quiz"]
        with records.edit(g.token) as data:
            require(PARENT[lid] in data["enrolled"])
            require(data["epoch"] == epoch, "Your profile changed. Start a new check.")
            counts = not fresh and variant not in learner.variants_seen(data,lid,topic)
            q=issue(data,lid,item,variant,counts,fallback=fresh and not live)
        return jsonify(**common,**q,followUp=bool(variant))

    @app.post("/api/later")
    def later():
        params=body()
        lesson=find(LESSONS,params.get("lesson"))
        lid=lesson["id"]
        i=params.get("topic")
        action=params.get("action","start")
        require(type(i) is int and 0<=i<len(lesson["chapters"]) and action in ("start","hint","snooze"))
        chapter=lesson["chapters"][i]
        ref=reviews.topic_id(lid,i)
        with records.edit(g.token) as data:
            now=clock()
            due=reviews.schedule(data,now).get((lid,i))
            require(PARENT[lid] in data["enrolled"] and due,
                    "This review is no longer due. Refresh to see what’s ready.")
            if action=="hint":
                data.setdefault("hints",{})[ref]=True
                return jsonify(text=chapter["text"],start=chapter["start"],end=chapter["end"])
            if action=="start":
                item=LATER[ref+".quiz"]
                q=issue(data,lid,item,2,True,due=list(due))
                return jsonify(**q,topic=i,title=chapter["title"],start=chapter["start"],
                               hint=chapter["text"] if data.get("hints",{}).get(ref) else None)
            data.setdefault("snooze",{})[ref]=now+reviews.DELAY
        return jsonify(dashboard(data))

    @app.post("/api/review")
    def review():
        params = body()
        lesson = find(LESSONS, params.get("lesson"))
        with records.edit(g.token) as data:
            learner.close_review(data,lesson["id"],params.get("topic"))
        return jsonify(dashboard(data))

    @app.post("/api/check")
    def submit():
        params = body()
        choice = params.get("choice")
        require(type(choice) is int and choice in range(3))
        with records.edit(g.token) as data:
            pending = data["pending"]
            key = params.get("id")
            require(type(key) is str and key in pending, "This check has closed. Start a new one.")
            task = pending.pop(key)
            lesson, item = LESSONS[task["lesson"]], task["item"]
            ok = item["answer"] == choice
            lid=lesson["id"]
            topic=item["topic"]
            ch=lesson["chapters"][topic]
            now=clock()
            ref=reviews.topic_id(lid,topic)
            variant = task.get("variant")
            seen=learner.variants_seen(data,lid,topic)
            counts = (task.get("counts") is True and type(variant) is int
                      and variant in (0,1) and variant not in seen)
            feedback=None
            used_hint=False
            if variant==2:
                due=reviews.schedule(data,now).get((lid,topic))
                require(due and list(due)==task.get("due"), "This review has closed. Refresh your profile.")
                used_hint=data.get("hints",{}).pop(ref,False)
                data.get("snooze",{}).pop(ref,None)
                counts=True
                learner.record_answer(data,lesson,ok,"later",topic=topic,variant=2,when=now,
                                      choice=choice,hint=used_hint)
            elif counts:
                learner.record_answer(data,lesson,ok,"practice",topic=topic,variant=variant,
                                      when=now,choice=choice)
                if not ok:
                    feedback=materials.note(lid,topic,variant,choice)
            elif task.get("fallback") and not seen:
                # A fallback requested before the first check has now shown its
                # key. A different question is still available for credit.
                data.setdefault("revealed", []).append(f"{lesson['id']}.{item['topic']}")
        return jsonify(correct=ok, answer=item["answer"], explanation=item["explanation"],
                       choiceFeedback=feedback, hintUsed=used_hint,
                       evidence=dict(lesson=lid,start=ch["start"],end=ch["end"]),
                       quote=item["quote"],counts=counts,
                       canRetry=len(learner.variants_seen(data,lid,topic))<2,
                       state=dashboard(data))
    return app


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--storage", type=Path)
    p.add_argument("--live", action="store_true", help="Generate new help on demand with a finite call allowance.")
    p.add_argument("--opencode", action="store_true", help="Also look for the local OpenCode API key.")
    p.add_argument("--limit", type=int, default=40, help="Maximum model requests for this server process.")
    args = p.parse_args()
    engine = None
    if args.live and args.limit > 0:
        try:
            engine = provider.Luna(provider.credential(opencode=args.opencode), limit=args.limit, timeout=18)
        except provider.ModelError:
            print("No API key available. Using the prepared study set.")
    finder = Library()
    app = create_app(args.storage, engine, finder=finder)
    # Avoid a multi-second model load on the first search. Browsing stays available
    # during startup and no recording or learner data is needed to initialise it.
    if (ROOT / ".local/gemma/onnx/model_q4.onnx_data").is_file():
        Thread(target=finder.warm, name="local-search", daemon=True).start()
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
