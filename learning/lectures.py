"""Local lecture pack, caption passages and pause-scoped search."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
from html import unescape
import json
import math
from pathlib import Path
import re
from threading import Lock

from . import segments
from .learner import COURSES, LESSONS


def seconds(stamp):
    match = re.fullmatch(r"(?:(\d{2,}):)?([0-5]\d):([0-5]\d\.\d{3})", stamp)
    if not match:
        raise ValueError("Invalid WebVTT timestamp")
    hours, minutes, s = match.groups()
    return round(int(hours or 0) * 3600 + int(minutes) * 60 + float(s), 3)


def read_cues(path):
    """Read the pack's plain WebVTT without loading optional numerical packages."""
    blocks = re.split(r"\n[ \t]*\n+", path.read_text(encoding="utf-8-sig").strip())
    if not blocks[0].startswith("WEBVTT"):
        raise ValueError("Expected WebVTT")
    cues = []
    for block in blocks[1:]:
        lines = block.strip().splitlines()
        if not lines or lines[0].split()[0] in ("NOTE", "STYLE", "REGION"):
            continue
        if "-->" not in lines[0]:
            lines.pop(0)
        if not lines or " --> " not in lines[0]:
            raise ValueError("Missing caption times")
        start, end = lines[0].split(" --> ")
        start, end = seconds(start), seconds(end.split()[0])
        text = unescape(re.sub("<[^>]+>", "", " ".join(lines[1:])))
        if not 0 <= start < end or not math.isfinite(end):
            raise ValueError("Invalid caption interval")
        if text.strip():
            cues.append(dict(start=start, end=end, text=" ".join(text.split())))
    if not cues:
        raise ValueError("No captions")
    return cues


def tokens(text):
    return re.findall(r"[\w\u0900-\u097f]+", text.casefold())


class BM25:
    """Fit document frequencies on the visible prefix, never on future passages."""

    def __init__(self, windows):
        self.windows = windows
        self.documents = [Counter(tokens(w.text)) for w in windows]

    def search(self, query, until, k=3):
        visible = [i for i, w in enumerate(self.windows) if w.end <= until]
        scores = self.scores(query, visible)
        ranked = sorted(scores, key=scores.get, reverse=True)
        return [hit(self.windows[i], scores[i]) for i in segments.distinct(self.windows, ranked, k)]

    def scores(self, query, visible):
        terms = set(tokens(query))
        if not visible or not terms:
            return {}
        count = len(visible)
        average = sum(self.documents[i].total() for i in visible) / count
        frequencies = Counter(t for i in visible for t in terms if t in self.documents[i])
        weights = {t: math.log(1 + (count - n + .5) / (n + .5))
                   for t, n in sorted(frequencies.items())}
        scores = {}
        for i in visible:
            doc = self.documents[i]
            normalizer = 1.2 * (.25 + .75 * doc.total() / (average or 1))
            score = sum(weight * doc[t] * 2.2 / (doc[t] + normalizer)
                        for t, weight in weights.items() if t in doc)
            if score > 0:
                scores[i] = score
        return scores


def hit(window, score):
    return dict(start=window.start, end=window.end, text=window.text, score=float(score))


def local_encoder():
    path = Path(__file__).resolve().parents[1] / ".local" / "gemma"
    if not all((path / name).is_file() for name in
               ("config.json", "tokenizer.json", "onnx/model_q4.onnx", "onnx/model_q4.onnx_data")):
        return None
    try:
        from .encoding import Encoder
    except ImportError:
        return None
    return Encoder()


class CaptionArchive:
    def __init__(self, path, windows, encoder):
        from . import recordings
        from .encoding import REVISION

        self.lesson = windows[0].lesson
        if not path.exists() or recordings.load(path, REVISION)[0] != windows:
            recordings.build(path, windows, encoder, REVISION)
        self.archive = recordings.Archive(path, encoder=encoder, revision=REVISION)

    def search(self, query, until, k=3):
        archive = self.archive
        if k <= 3:
            matches = archive.search(query, lesson=self.lesson, until=until)[:k]
        else:
            view = archive.collection.select(self.lesson, until)
            if not view.items:
                return []
            with archive.lock:
                scores = view.cosine("gemma", archive.encoder.query(query.strip()))[0]
            matches = view.rank(scores, minimum=archive.minimum, k=k)
        return [hit(m.passage, m.score) for m in matches]


class LectureSearch(CaptionArchive):
    """A repeated question may reuse its vector, never a previous pause's results."""

    def __init__(self, path, windows, encoder, *, reuse=True, hybrid=False, rule=None):
        super().__init__(path, windows, encoder)
        self.reuse = reuse
        self.lexical = BM25(windows) if hybrid else None
        self.rule = rule
        self._last = None

    def _vector(self, query):
        key = sha256(query.encode()).digest()
        with self.archive.lock:
            if self._last is not None and self._last[0] == key:
                return self._last[1]
            vector = self.archive.encoder.query(query)
            if self.reuse:
                self._last = (key, vector)
            return vector

    def candidates(self, query, until, k=3):
        """Return distinct, unfiltered matches and the mean over all visible windows."""
        view = self.archive.collection.select(self.lesson, until)
        if not view.items:
            return [], 0.0
        scores = view.cosine("gemma", self._vector(query.strip()))[0]
        if self.lexical is not None:
            lexical = self.lexical.scores(query, view.ids)
            scores = scores.astype(float)
            for j, i in enumerate(view.ids):
                value = lexical.get(i, 0)
                scores[j] += .04 * value / (4 + value)
        matches = view.rank(scores, k=k)
        return [hit(m.passage, m.score) for m in matches], float(scores.mean(dtype=float))

    def search(self, query, until, k=3):
        hits, average = self.candidates(query, until, k)
        if self.rule is None:
            return [h for h in hits if h["score"] >= self.archive.minimum]
        minimum, margin = self.rule
        if not hits or hits[0]["score"] < minimum or hits[0]["score"] - average < margin:
            return []
        return hits


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def triple(values):
    return (isinstance(values, list) and len(values) == 3 and
            all(isinstance(s, str) and s.strip() for s in values))


def validate_items(lesson, cues, items):
    lid = lesson["id"]
    cursor = 0
    for i, chapter in enumerate(lesson["chapters"]):
        start, end = chapter["start"], chapter["end"]
        if not (number(start) and number(end) and start == cursor < end):
            raise ValueError(f"{lid}: invalid section boundary")
        cursor = end
        source = " ".join(c["text"] for c in cues if start <= c["start"] and c["end"] <= end)
        for kind in ("quiz", "explain"):
            key = f"{lid}.{i}.{kind}"
            item = items.get(key, {})
            if (item.get("origin") != "ai-draft" or type(item.get("topic")) is not int
                    or item["topic"] != i or not item.get("quote", "").strip()
                    or item["quote"] not in source):
                raise ValueError(f"{key}: missing draft or quote outside section")
            if kind == "quiz":
                if not (triple(item.get("choices")) and len(set(item["choices"])) == 3
                        and type(item.get("answer")) is int and 0 <= item["answer"] < 3
                        and item.get("question", "").strip() and item.get("explanation", "").strip()):
                    raise ValueError(f"{key}: invalid question")
            elif not triple(item.get("steps")):
                raise ValueError(f"{key}: expected three steps")
    if cursor != lesson["duration"] or cursor <= 0:
        raise ValueError(f"{lid}: sections must cover the recording")


class Pack:
    def __init__(self, folder, data):
        if data.get("version") != 1:
            raise ValueError("Unsupported lecture format")
        self.folder = Path(folder).resolve()
        self.courses = data["courses"]
        self.items = data["items"]
        self._lessons = {}
        self._files = {}
        self._cues = {}
        self._indexes = {}
        self._lock = Lock()
        seen = set()
        for course in self.courses:
            cid = course["id"]
            if cid in COURSES or cid in seen:
                raise ValueError(f"{cid}: course ID already in use")
            seen.add(cid)
            for lesson in course["lessons"]:
                lid = lesson["id"]
                if not re.fullmatch(r"[A-Za-z0-9_-]+", lid):
                    raise ValueError(f"{lid}: invalid lecture ID")
                if lid in LESSONS or lid in self._lessons:
                    raise ValueError(f"{lid}: lecture ID already in use")
                self._lessons[lid] = lesson
                self._files[lid] = {lesson["media"], *lesson["captions"].values()}
                self.file(lid, lesson["media"])
                for lang, name in lesson["captions"].items():
                    cues = read_cues(self.file(lid, name))
                    if any(c["end"] > lesson["duration"] for c in cues):
                        raise ValueError(f"{lid}: captions exceed duration")
                    self._cues[lid, lang] = cues
                validate_items(lesson, self._cues[lid, "en"], self.items)
        if len(self.items) != 2 * sum(len(l["chapters"]) for l in self._lessons.values()):
            raise ValueError("Unexpected study items")

    def file(self, lesson_id, name):
        if (name not in self._files.get(lesson_id, ()) or Path(name).name != name
                or not name.endswith((".mp4", ".vtt"))):
            raise FileNotFoundError(name)
        path = self.folder / name
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError(name)
        return path

    def cues(self, lesson_id, lang="en"):
        rows = self._cues.get((lesson_id, lang), self._cues[lesson_id, "en"])
        return [cue.copy() for cue in rows]

    def _index(self, lid):
        with self._lock:
            if lid not in self._indexes:
                windows = segments.windows(lid, self._lessons[lid]["duration"], self._cues[lid, "en"])
                if not self._indexes:
                    self._encoder = local_encoder()
                if self._encoder is None:
                    index = BM25(windows)
                else:
                    index = LectureSearch(self.folder / "index" / f"{lid}.npz", windows, self._encoder)
                self._indexes[lid] = index
            return self._indexes[lid]

    def search(self, lesson_id, query, until, k=3):
        if not number(until) or until < 0:
            raise ValueError("Expected a non-negative pause")
        if not isinstance(query, str) or not 2 <= len(query.strip()) <= 500:
            raise ValueError("Expected a short description")
        if type(k) is not int or k <= 0 or until == 0:
            return []
        return self._index(lesson_id).search(query, until, k)


def load(folder) -> Pack | None:
    path = Path(folder) / "pack.json"
    if not path.exists():
        return None
    return Pack(folder, json.loads(path.read_bytes()))
