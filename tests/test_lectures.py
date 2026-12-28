"""Real lectures: a second player source, its content, its evidence rules and its fallback."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from evals.lectures import check
from learning import learner, materials, nextstep, tutor
from learning.server import COOKIE, create_app

ROOT = Path(__file__).resolve().parents[1]
LECTURES = json.loads((ROOT / "content/lectures.json").read_text())
BANK = json.loads((ROOT / "content/lecture-bank.json").read_text())
LESSONS = [l for c in LECTURES for l in c["lessons"]]


class Content(unittest.TestCase):
    def test_two_courses_of_six_lectures_join_the_six_film_courses(self):
        self.assertEqual([c["id"] for c in LECTURES], ["laplace", "linalg"])
        self.assertEqual([len(c["lessons"]) for c in LECTURES], [6, 6])
        self.assertEqual(len(learner.CATALOG), 8)
        films = [l for l in learner.LESSONS.values() if not learner.external(l)]
        self.assertEqual(len(films), 18)
        self.assertEqual(len({l["source"]["video"] for l in LESSONS}), 12)

    def test_old_catalogue_and_its_indexes_are_untouched(self):
        # The lesson vectors and the search index name the exact bytes of catalog.json.
        digest = hashlib.sha256((ROOT / "content/catalog.json").read_bytes()).hexdigest()
        self.assertEqual(json.loads((ROOT / "content/vectors.json").read_text())["catalog_sha256"], digest)
        self.assertNotIn("source", (ROOT / "content/catalog.json").read_text())
        result = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "content/catalog.json", "content/study.json",
                                 "content/recheck.json", "content/later.json", "content/feedback.json",
                                 "content/moments.json", "content/vectors.json"], cwd=ROOT)
        self.assertEqual(result.returncode, 0, "an original content file changed")

    def test_film_evidence_can_replay_without_the_lecture_courses(self):
        # evals/verify.py and evals/develop.py set this, so dated receipts see the catalogue they recorded.
        code = ("from learning import learner, materials; from learning.server import create_app; "
                "print(len(learner.CATALOG), len(learner.LESSONS), len(materials.BANK), len(materials.LATER), "
                "'maths' in learner.TOPICS)")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                             env=dict(os.environ, ORBIT_LECTURES="off"))
        self.assertEqual(run.stdout.split(), ["6", "18", "108", "54", "False"], run.stderr)

    def test_every_lesson_names_its_source_and_creator(self):
        skills = set()
        for course in LECTURES:
            credit = course["credit"]
            self.assertTrue(credit["playlist"].startswith("https://www.youtube.com/playlist?list="))
            self.assertIn(credit["channel"], course["description"])
            for l in course["lessons"]:
                source = l["source"]
                self.assertEqual(source["kind"], "youtube")
                self.assertRegex(source["video"], r"^[\w-]{11}$")
                self.assertEqual(source["channel"], credit["channel"])
                self.assertTrue(source["title"] and source["language"])
                self.assertEqual(set(source), {"kind", "video", "channel", "title", "language", "length"})
                self.assertNotIn(l["skill"], skills)
                skills.add(l["skill"])
                self.assertTrue(set(l["requires"]) <= skills - {l["skill"]})
                self.assertGreaterEqual(len(l["summary"].split()), 25)

    def test_sections_are_real_stretches_of_the_lecture(self):
        for l in LESSONS:
            last = 0
            self.assertEqual(len(l["chapters"]), 3)
            for ch in l["chapters"]:
                self.assertEqual(set(ch), {"title", "text", "visual", "start", "end"})
                self.assertTrue(last <= ch["start"] < ch["end"] <= l["source"]["length"], l["id"])
                self.assertGreaterEqual(ch["end"] - ch["start"], 30)
                self.assertTrue(ch["title"] and len(ch["text"]) >= 80 and len(ch["visual"]) >= 30)
                last = ch["end"]
            loaded = learner.LESSONS[l["id"]]
            self.assertEqual(loaded["length"], l["source"]["length"])
            self.assertEqual(loaded["duration"], sum(ch["end"] - ch["start"] for ch in l["chapters"]))
            self.assertLess(loaded["duration"], loaded["length"])

    def test_every_section_has_the_whole_bank(self):
        keys = {f"{l['id']}.{i}.quiz" for l in LESSONS for i in range(3)}
        self.assertEqual(set(BANK["recheck"]), keys)
        self.assertEqual(set(BANK["later"]), keys)
        self.assertEqual(set(BANK["feedback"]), keys)
        self.assertEqual(set(BANK["study"]), keys | {k.replace(".quiz", ".explain") for k in keys})
        for l in LESSONS:
            for i, ch in enumerate(l["chapters"]):
                key = f"{l['id']}.{i}.quiz"
                items = [BANK[name][key] for name in ("study", "recheck", "later")]
                self.assertEqual(len({q["question"] for q in items}), 3, key)
                for q in items:
                    self.assertEqual(q["topic"], i)
                    self.assertEqual(len(set(q["choices"])), 3)
                    self.assertIn(q["answer"], (0, 1, 2))
                    # The same reading load as the film bank.
                    self.assertLessEqual(len(q["question"].split()), 32, key)
                    self.assertLessEqual(max(len(c.split()) for c in q["choices"]), 16, key)
                    self.assertLessEqual(len(q["explanation"].split()), 36, key)
                    plain = {k: v for k, v in q.items() if k != "topic"}
                    self.assertTrue(tutor.valid(dict(supported=True, **plain), "quiz", ch), key)
                steps = {k: v for k, v in BANK["study"][key.replace(".quiz", ".explain")].items() if k != "topic"}
                self.assertTrue(tutor.valid(dict(supported=True, **steps), "explain", ch), key)
                # One specific note for each wrong choice of the first question and the follow-up.
                for version, q in enumerate(items[:2]):
                    notes = BANK["feedback"][key][version]
                    self.assertIsNone(notes[q["answer"]])
                    wrong = [n for n in notes if n]
                    self.assertEqual(len(set(wrong)), 2, key)
                    self.assertTrue(all(8 <= len(n.split()) <= 22 for n in wrong), key)
                    self.assertEqual(materials.note(l["id"], i, version, (q["answer"] + 1) % 3),
                                     notes[(q["answer"] + 1) % 3])
            entry = l["diagnostic"]
            self.assertEqual(len(set(entry["choices"])), 3)
            self.assertIn(entry["topic"], (0, 1, 2))

    def test_correct_answers_are_spread_over_the_three_positions(self):
        for name in ("study", "recheck", "later"):
            places = [q["answer"] for k, q in BANK[name].items() if k.endswith(".quiz")]
            self.assertEqual({places.count(i) for i in range(3)}, {12}, name)
        entries = [l["diagnostic"]["answer"] for l in LESSONS]
        self.assertEqual({entries.count(i) for i in range(3)}, {4})

    def test_every_key_is_recomputed_and_exactly_one_choice_is_right(self):
        problems, computed, judged = check.run()
        self.assertEqual(problems, [])
        self.assertEqual(computed + judged, 120)
        self.assertGreaterEqual(computed, 100)

    def test_the_checker_notices_a_wrong_key_and_an_edited_question(self):
        original = check.items

        def moved():
            found = original()
            found["lt-times.2.later"] = {**found["lt-times.2.later"], "answer": 0}
            found["la-det.diag"] = {**found["la-det.diag"], "question": "Changed"}
            return found
        check.items = moved
        self.addCleanup(setattr, check, "items", original)
        problems = check.run()[0]
        self.assertEqual(len(problems), 2)
        self.assertIn("lt-times.2.later: stored answer 0, recomputed 1", problems)
        self.assertTrue(any(p.startswith("la-det.diag: text changed") for p in problems))

    def test_no_media_or_caption_text_is_stored(self):
        tracked = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                                 capture_output=True, text=True).stdout.split("\n")
        ids = {l["source"]["video"] for l in LESSONS}
        media = re.compile(r"\.(mp4|webm|mkv|m4a|mp3|wav|opus|vtt|srt|ttml|jpg|jpeg|png|webp)$", re.I)
        for path in tracked:
            self.assertFalse(any(v in path for v in ids), path)
            if path.startswith(("content/", "evals/lectures/", "web/art/")):
                self.assertFalse(media.search(path) and path != "web/art/moon.jpg", path)
        for page in ("web/youtube.js", "web/player.js", "web/controls.js"):
            text = (ROOT / page).read_text()
            self.assertNotIn("googlevideo", text)
            self.assertNotIn("timedtext", text)
            self.assertNotIn("ytimg", text)


class Server(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.app = create_app(Path(work.name), engine=Mock(side_effect=AssertionError("Unexpected model use")))
        self.app.testing = True
        self.client = self.app.test_client()
        self.client.get("/api/state")
        self.token = self.client.get_cookie(COOKIE).value
        self.post("reset", confirm=True)
        self.post("path", course="linalg")
        self.lesson = learner.LESSONS["la-vectors"]      # sections 172–275, 285–412, 414–488 of 591 s

    def post(self, path, status=200, **body):
        reply = self.client.post("/api/" + path, json=body)
        self.assertEqual(status, reply.status_code, (path, reply.json))
        return reply.json

    def record(self):
        return self.app.extensions["records"].get(self.token)

    def view(self, position, ranges):
        return self.post("view", lesson="la-vectors", position=position, ranges=ranges)

    def public(self, lid="la-vectors"):
        state = self.client.get("/api/state").json
        return next(l for c in state["courses"] for l in c["lessons"] if l["id"] == lid)

    def test_csp_allows_only_the_youtube_frame_and_its_player_script(self):
        with self.client.get("/") as response:
            policy = response.headers["Content-Security-Policy"]
        rules = dict(part.strip().split(" ", 1) for part in policy.split(";"))
        self.assertEqual(rules["frame-src"], "https://www.youtube-nocookie.com")
        self.assertEqual(rules["script-src"],
                         "'self' https://www.youtube.com/iframe_api https://www.youtube.com/s/player/")
        self.assertEqual(rules["default-src"], "'self'")
        self.assertEqual(rules["media-src"], "'self'")
        self.assertEqual(rules["img-src"], "'self' data:")
        self.assertEqual(rules["frame-ancestors"], "'none'")
        # Everything that names an outside host is one of those three entries.
        self.assertEqual(re.findall(r"https?://[^\s;]+", policy),
                         ["https://www.youtube.com/iframe_api", "https://www.youtube.com/s/player/",
                          "https://www.youtube-nocookie.com"])
        self.assertNotIn("*", policy)
        self.assertNotIn("unsafe-eval", policy)
        self.assertNotIn("connect-src", rules)

    def test_state_describes_a_lecture_without_any_answer(self):
        l = self.public()
        self.assertEqual(l["source"], {"video": "fNk_zzaMoSs", "channel": "3Blue1Brown", "language": "English",
                                       "title": "Vectors | Chapter 1, Essence of linear algebra"})
        self.assertEqual((l["length"], l["duration"], l["done"]), (591, 304, [False] * 3))
        course = next(c for c in self.client.get("/api/state").json["courses"] if c["id"] == "linalg")
        self.assertEqual(course["credit"]["channel"], "3Blue1Brown")
        self.assertEqual(course["duration"], sum(l["duration"] for l in course["lessons"]))
        self.assertNotIn('"answer"', json.dumps(course))
        film = self.public("phases")
        self.assertFalse({"source", "length", "done"} & set(film))

    def test_a_lecture_has_no_local_media_or_clip(self):
        for extension in ("mp4", "vtt"):
            self.assertEqual(self.client.get(f"/media/la-vectors.{extension}").status_code, 404)
        with self.client.get("/media/phases.vtt") as response:
            self.assertEqual(response.status_code, 200)

    def test_dashboard_counts_played_visits_across_lectures_and_films(self):
        self.post("path", course="maps")
        self.view(self.lesson["length"], [])
        self.post("section", lesson="la-vectors", topic=2)
        self.assertEqual(self.record()["activity"], [])
        self.view(175, [[172, 175]])
        self.post("view", lesson="scale", position=3, ranges=[[0, 3]])
        self.view(179, [[175, 179]])
        visits = self.record()["activity"]
        self.assertEqual([v["lesson"] for v in visits], ["la-vectors", "scale", "la-vectors"])
        self.assertTrue(all(isinstance(v["when"], int) for v in visits))
        with patch.object(nextstep, "_trees", side_effect=AssertionError("unexpected fallback")):
            state = self.client.get("/api/state").json
        self.assertCountEqual(state["nextCourses"], ["maps", "linalg"])
        self.post("profile", name="", signals=False, interests=[])
        self.assertEqual(self.client.get("/api/state").json["nextCourses"], [])
        self.assertEqual(self.record()["activity"], [])

    def test_seeking_to_the_end_earns_nothing(self):
        saved = self.view(591, [])
        self.assertEqual((saved["seconds"], saved["watched"], saved["done"]), (0, False, [False] * 3))
        self.assertEqual(self.record()["progress"]["la-vectors"]["reached"], 591)
        for kind in ("quiz", "explain"):
            self.post("study", 400, lesson="la-vectors", kind=kind, at=591)
            for topic in range(3):
                self.post("study", 400, lesson="la-vectors", kind=kind, at=591, topic=topic)
        self.assertEqual(self.post("find", q="adding vectors", lesson="la-vectors", at=591),
                         {"available": False, "hits": []})
        l = self.public()
        self.assertEqual((l["watched"], l["seconds"], l["checks"]), (False, 0, []))
        self.assertEqual(self.record()["attempts"], [])
        # A stretch reported as one jump across the whole lecture is still bounded by its sections,
        # and the page only reports stretches it saw play in real time.
        self.assertEqual(self.record()["progress"]["la-vectors"]["ranges"], [])

    def test_only_seconds_inside_listed_sections_count(self):
        saved = self.view(172, [[0, 172]])               # the intro before the first section
        self.assertEqual((saved["seconds"], saved["done"]), (0, [False] * 3))
        saved = self.view(285, [[275, 285]])             # the gap between two sections
        self.assertEqual(saved["seconds"], 0)
        saved = self.view(275, [[172, 275]])
        self.assertEqual((saved["seconds"], saved["done"], saved["watched"]), (103, [True, False, False], False))
        saved = self.view(591, [[285, 591]])
        self.assertEqual((saved["seconds"], saved["done"], saved["watched"]), (304, [True] * 3, True))

    def test_a_section_opens_once_it_was_played_and_the_pause_is_past_it(self):
        self.view(260, [[172, 260]])                     # 88 of 103 seconds: below 90%
        self.post("study", 400, lesson="la-vectors", kind="quiz", at=260)
        self.view(275, [[172, 262]])                     # 90 seconds, pause at the end: still below
        self.post("study", 400, lesson="la-vectors", kind="quiz", at=275, topic=0)
        self.view(275, [[262, 265]])                     # 93 seconds is 90%
        self.post("study", 400, lesson="la-vectors", kind="quiz", at=274, topic=0)   # pause before its end
        item = self.post("study", lesson="la-vectors", kind="quiz", at=275)
        self.assertEqual((item["topic"], item["start"]), (0, 172))
        self.assertEqual(item["question"], BANK["study"]["la-vectors.0.quiz"]["question"])
        # Skipping ahead reaches the later sections but does not open them.
        self.view(591, [])
        for topic in (1, 2):
            self.post("study", 400, lesson="la-vectors", kind="quiz", at=591, topic=topic)
        again = self.post("study", lesson="la-vectors", kind="explain", at=591, topic=0)
        self.assertEqual(again["steps"], BANK["study"]["la-vectors.0.explain"]["steps"])
        self.assertIsNone(again["video"])               # no clip is cut from a creator's lecture

    def test_wrong_choice_gets_its_note_and_the_real_timestamp(self):
        self.view(412, [[285, 412]])
        first = self.post("study", lesson="la-vectors", kind="quiz", at=412, topic=1)
        self.assertNotIn("answer", first)
        stored = BANK["study"]["la-vectors.1.quiz"]
        wrong = (stored["answer"] + 1) % 3
        result = self.post("check", id=first["id"], choice=wrong)
        self.assertFalse(result["correct"])
        self.assertEqual(result["choiceFeedback"], BANK["feedback"]["la-vectors.1.quiz"][0][wrong])
        self.assertEqual(result["evidence"], {"lesson": "la-vectors", "start": 285, "end": 412})
        self.assertEqual(result["answer"], stored["answer"])
        follow = self.post("study", lesson="la-vectors", kind="quiz", at=412, topic=1)
        self.assertTrue(follow["followUp"])
        self.assertEqual(follow["question"], BANK["recheck"]["la-vectors.1.quiz"]["question"])
        passed = self.post("check", id=follow["id"], choice=BANK["recheck"]["la-vectors.1.quiz"]["answer"])
        self.assertTrue(passed["correct"])

    def test_progress_survives_a_new_page_load(self):
        self.view(300, [[172, 275], [285, 300]])
        fresh = self.app.test_client()
        fresh.set_cookie(COOKIE, self.token)
        state = fresh.get("/api/state").json
        l = next(l for c in state["courses"] for l in c["lessons"] if l["id"] == "la-vectors")
        self.assertEqual((l["position"], l["seconds"], l["done"]), (300, 118, [True, False, False]))
        self.assertEqual(state["resume"], "la-vectors")

    def test_without_the_embed_a_marked_section_opens_practice_but_no_watch_time(self):
        # What the fallback page does: no view is ever saved, the learner marks a section.
        self.post("study", 400, lesson="la-vectors", kind="quiz", at=275, topic=0)
        self.assertEqual(self.post("section", lesson="la-vectors", topic=0)["done"], [True, False, False])
        item = self.post("study", lesson="la-vectors", kind="quiz", at=275, topic=0)
        self.assertEqual(item["start"], 172)
        self.post("study", 400, lesson="la-vectors", kind="quiz", at=412, topic=1)
        l = self.public()
        self.assertEqual((l["seconds"], l["watched"], l["done"]), (0, False, [True, False, False]))
        # A later real view keeps the mark.
        self.assertEqual(self.view(100, [[90, 100]])["done"], [True, False, False])
        for bad in (-1, 3, "0", None, True, 1.0):
            self.post("section", 400, lesson="la-vectors", topic=bad)
        self.post("section", 400, lesson="phases", topic=0)          # films have no such mark
        self.post("section", 400, lesson="lt-basics", topic=0)       # not enrolled in that course

    def test_entry_check_and_plan_work_for_a_lecture_course(self):
        questions = self.client.get("/api/entry/linalg").json
        self.assertEqual([q["id"] for q in questions], [l["id"] for l in LECTURES[1]["lessons"]])
        self.assertNotIn("answer", json.dumps(questions))
        entry = LECTURES[1]["lessons"][0]["diagnostic"]
        results = self.post("path", course="linalg", budget=None, answers={"la-vectors": entry["answer"]},
                            seen={"la-vectors": questions[0]["stamp"]})
        self.assertTrue(results["results"][0]["correct"])
        plan = self.post("path", course="linalg", budget=900)["state"]
        course = next(c for c in plan["courses"] if c["id"] == "linalg")
        chosen = [learner.LESSONS[i]["duration"] for i in course["path"]]
        self.assertTrue(chosen and sum(chosen) <= 900)


class Page(unittest.TestCase):
    """The parts of the fallback and the wrapper that can be checked without a browser."""

    def test_the_wrapper_uses_the_official_embed_and_nothing_else(self):
        text = (ROOT / "web/youtube.js").read_text()
        self.assertIn("https://www.youtube.com/iframe_api", text)
        self.assertIn("https://www.youtube-nocookie.com", text)
        self.assertEqual(set(re.findall(r"https://[\w.-]+", text)),
                         {"https://www.youtube.com", "https://www.youtube-nocookie.com"})
        for member in ("get currentTime", "set currentTime", "get paused", "get ended", "get duration",
                       "get playbackRate", "set playbackRate", "get played", "async play", "pause()",
                       "'timeupdate'", "'ended'", "'seeked'", "'error'", "'loadedmetadata'"):
            self.assertIn(member, text)
        self.assertNotIn("fetch(", text)

    def test_the_page_falls_back_to_a_section_list_with_youtube_links(self):
        player = (ROOT / "web/player.js").read_text()
        controls = (ROOT / "web/controls.js").read_text()
        self.assertIn("watchUrl(external.video,ch.start)", player)
        self.assertIn("t('youtube.watchAt',{time:time(ch.start)})", player)
        self.assertIn("data-mark", player)
        self.assertIn("api('section'", player)
        self.assertIn('href="${watchUrl(external.video)}">${t(\'youtube.watch\')}', controls)
        self.assertIn("t('youtube.lectureBy',{channel:`<b>${e(external.channel)}</b>`})", player)
        self.assertIn("t('youtube.watchOriginal')", player)
        # The words behind those keys, in both languages.
        for language, words in (("en", ("Watch on YouTube at {time}", "Watch on YouTube",
                                        "Lecture by {channel}", "Watch the original on YouTube")),
                                ("hi", ("YouTube पर {time}", "YouTube", "{channel}", "YouTube"))):
            text = (ROOT / f"web/strings/{language}.js").read_text()
            for key, word in zip(("watchAt", "watch", "lectureBy", "watchOriginal"), words):
                line = re.search(rf'"youtube\.{key}"\s*:\s*"(.*?)"', text)
                self.assertIsNotNone(line, f"{language} youtube.{key}")
                self.assertIn(word, line.group(1))

    @unittest.skipUnless(shutil.which("node"), "Node required for the player wrapper")
    def test_the_wrapper_counts_only_real_playback_and_reports_failures(self):
        # A stand-in player with a real-time clock: seeks earn nothing, a refused or
        # silent embed and a cut connection all end in the error the fallback listens for.
        for script, last in (("lecture_player.mjs", "lecture player: 15 checks passed"),
                             ("lecture_offline.mjs", "lecture offline: recovers after two failed loads")):
            run = subprocess.run(["node", str(ROOT / "tests" / script)], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stdout.strip(), last)

    def test_orbit_controls_sit_under_the_lecture_and_cover_nothing_of_youtubes(self):
        css = (ROOT / "web/player.css").read_text()
        # The control bar is a row under the picture, not a layer over it. A film's bar
        # floats over the picture in full screen; a lecture's stays under it and stays visible.
        self.assertIn(".stage{position:relative;display:flex;flex-direction:column;", css)
        self.assertIn(".controls{position:relative;", css)
        self.assertIn(".stage.lecture:is(:fullscreen,.expanded) .controls{position:relative;background:none}", css)
        self.assertIn(".stage.lecture:is(:fullscreen,.expanded).idle .controls{opacity:1;pointer-events:auto}", css)
        # Orbit drives the player, so the frame takes no clicks. The played bar must not
        # swallow them either: it once hid the start of the seek bar.
        self.assertIn(".lecture-frame iframe{pointer-events:none}", css)
        self.assertIn(".stage.lecture .played{z-index:1;pointer-events:none}", css)

    def test_a_lecture_left_at_its_end_reopens_at_its_first_section(self):
        controls = (ROOT / "web/controls.js").read_text()
        self.assertIn("lesson.position>=end-.2?(lesson.source?lesson.chapters[0].start:0)", controls)

    def test_learner_text_names_no_tool(self):
        shown = json.dumps([LECTURES, BANK], ensure_ascii=False).lower()
        for word in ("iframe", "embedding", "onnx", "sarvam", "gemini", "gpt", "claude", "transcript", "caption"):
            self.assertNotIn(word, shown)


if __name__ == "__main__":
    unittest.main()
