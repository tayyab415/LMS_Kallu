"""Full raw caption timelines and cached storyboard frames for 30 lectures.

Local data only: no network, no downloads, no API. Caches and source files are
read and never written. From each source registry this module reads only the
lesson id, its duration and its video id (from `video_id`, `url` or `source`).
It never reads titles, chapters, chapter text, visuals or any query file. The
two playlist files map a video id to its cache folder.

    timelines() -> {lesson_id: [{"start", "end", "text"}, ...]}  sorted by start
    frames(lesson_id) -> iterator of (at_seconds, PIL.Image RGB), ascending
    coverage() -> one row per lecture, for the TIMELINES.md table

Run `python -m evals.lecture.timelines` for the coverage table and checks.
See TIMELINES.md for the interval and frame policies.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / ".local"

# (registry family, course) -> registry file. Order fixes lesson order.
FAMILIES = {
    "teachers": "evals/teachers/{course}.json",
    "transfer": "evals/transfer/sources/{course}.json",
    "workshop": "evals/workshop/sources/{course}.json",
    "secondpass": "evals/secondpass/sources/{course}.json",
}
COURSES = ("gp", "threeblue")
# Folder caches keyed by playlist position (playlist.txt: "NN|video_id").
POSITION_CACHES = {"workshop": LOCAL / "workshop-source", "secondpass": LOCAL / "secondpass/cache"}

# How the cached frames of a lecture were chosen when they were fetched.
COMPLETE = "complete"            # every storyboard sheet of the lecture is cached
SELECTED_SHEETS = "selected-sheets"  # an earlier fetcher kept only sheets near annotated sections
SECTION_TILES = "section-tiles"  # an earlier fetcher kept 3 single tiles per annotated section


class CacheError(RuntimeError):
    pass


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _video_id(row):
    if row.get("video_id"):
        return row["video_id"]
    url = row.get("url") or row.get("source") or ""
    parts = urlsplit(url)
    if parts.hostname and parts.hostname.endswith("youtu.be"):
        return parts.path.strip("/")
    vid = parse_qs(parts.query).get("v", [""])[0]
    if not vid:
        raise CacheError(f"No video id for {row.get('id')}")
    return vid


@lru_cache(maxsize=1)
def lessons():
    """{lesson_id: {family, course, video_id, duration}} from the 8 registries."""
    out = {}
    for family, pattern in FAMILIES.items():
        for course in COURSES:
            for row in _load(ROOT / pattern.format(course=course))["lessons"]:
                lid = row["id"]
                if lid in out:
                    raise CacheError(f"Duplicate lesson id {lid}")
                out[lid] = {"family": family, "course": course,
                            "video_id": _video_id(row), "duration": float(row["duration"])}
    vids = [x["video_id"] for x in out.values()]
    if len(set(vids)) != len(vids):
        raise CacheError("Two lesson ids share a video")
    return out


def _position_folder(base, course, vid):
    for line in (base / course / "playlist.txt").read_text(encoding="utf-8").splitlines():
        pos, _, other = line.strip().partition("|")
        if other == vid:
            return base / course / str(int(pos))
    raise CacheError(f"{vid} not in {base / course / 'playlist.txt'}")


@lru_cache(maxsize=None)
def _paths(lesson_id):
    """Locate the caption file and frame source of one lecture, checking video ids."""
    info = lessons()[lesson_id]
    family, course, vid = info["family"], info["course"], info["video_id"]
    if family == "teachers" and course == "gp":
        cap = LOCAL / "teachers/gp/captions" / f"{vid}.json"
        meta = _load(LOCAL / "teachers/gp/meta" / f"{vid}.json")
        return dict(captions=cap, meta_id=meta["id"], frames=("tiles", LOCAL / "teachers/frames"))
    if family == "teachers":
        folder = LOCAL / "teachers/threeblue" / lesson_id
        meta = _load(folder / "yt_meta.json")
        return dict(captions=folder / "english_sentence_timings.json", meta_id=meta["id"],
                    frames=("sheets", folder / "sb0"))
    if family == "transfer":
        folder = LOCAL / "transfer/source-cache" / course / vid
        cap = "captions.json" if course == "gp" else "english_sentence_timings.json"
        return dict(captions=folder / cap, meta_id=_load(folder / "meta.json")["id"],
                    frames=("sheets", folder / "sb"))
    folder = _position_folder(POSITION_CACHES[family], course, vid)
    cadence = _load(folder / "cadence.json")
    if cadence["video_id"] != vid:
        raise CacheError(f"{folder} cadence is for {cadence['video_id']}, not {vid}")
    return dict(captions=folder / "captions.json", meta_id=_load(folder / "meta.json")["id"],
                frames=("sprites", folder))


# ---------------------------------------------------------------- captions

def _raw_intervals(path):
    """Yield (start, end, text) as stored. Two layouts exist in the caches."""
    data = _load(path)
    if isinstance(data, dict):  # YouTube snippets: start + duration
        for s in data["snippets"]:
            try:
                start = float(s["start"])
                yield start, start + float(s["duration"]), s.get("text")
            except (KeyError, TypeError, ValueError):
                yield math.nan, math.nan, None
    else:  # 3Blue1Brown sentence timings: [text, start, end]
        for s in data:
            try:
                yield float(s[1]), float(s[2]), s[0]
            except (IndexError, TypeError, ValueError):
                yield math.nan, math.nan, None


_SPACE = re.compile(r"\s+")


def _clean(start, end, text, duration):
    """Apply the interval policy. Return a row, or the reason it was dropped."""
    if not isinstance(text, str) or not (text := _SPACE.sub(" ", text).strip()):
        return "empty-text"
    if not (math.isfinite(start) and math.isfinite(end)):
        return "non-finite"
    if end <= start:
        return "non-positive-length"
    if start >= duration or end <= 0:
        return "outside-lecture"
    return {"start": round(max(start, 0.0), 3), "end": round(min(end, duration), 3), "text": text}


def timeline(lesson_id, trim_overlap=False, _report=None):
    """Captions of one lecture, sorted by (start, end). See TIMELINES.md for the policy."""
    info = lessons()[lesson_id]
    p = _paths(lesson_id)
    if p["meta_id"] != info["video_id"]:
        raise CacheError(f"{lesson_id}: cache meta is {p['meta_id']}, expected {info['video_id']}")
    rows, seen = [], set()
    for start, end, text in _raw_intervals(p["captions"]):
        row = _clean(start, end, text, info["duration"])
        if isinstance(row, str):
            if _report is not None:
                _report[row] = _report.get(row, 0) + 1
            continue
        key = (row["start"], row["end"], row["text"])
        if key in seen:
            if _report is not None:
                _report["duplicate"] = _report.get("duplicate", 0) + 1
            continue
        seen.add(key)
        rows.append(row)
    rows.sort(key=lambda r: (r["start"], r["end"]))
    if trim_overlap:
        for a, b in zip(rows, rows[1:]):
            if b["start"] > a["start"]:
                a["end"] = min(a["end"], b["start"])
    return rows


def timelines(trim_overlap=False):
    """{lesson_id: [{"start": float, "end": float, "text": str}, ...]} for all 30 lectures."""
    return {lid: timeline(lid, trim_overlap) for lid in lessons()}


# ---------------------------------------------------------------- frames

def _board(kind, folder):
    """Storyboard layout: interval in seconds, tile count, columns, rows, tile size."""
    if kind == "sprites":
        c = _load(folder / "cadence.json")
        return dict(interval=c["interval_ms"] / 1000, count=c["count"], cols=c["columns"],
                    rows=c["rows"], w=c["width"], h=c["height"], ext=".sprite")
    i = _load(folder / "info.json")
    # yt-dlp reports fps = count / duration. The YouTube storyboard spec stores a
    # whole-second interval; round(1/fps) recovers it (checked against all 12
    # cadence.json files that store both).
    duration = _load(folder.parent / ("yt_meta.json" if (folder.parent / "yt_meta.json").exists()
                                      else "meta.json"))["duration"]
    return dict(interval=float(round(1 / i["fps"])), count=round(i["fps"] * duration),
                cols=i["cols"], rows=i["rows"], w=i["w"], h=i["h"], ext=".jpg")


def _slot_interval(duration):
    """Storyboard interval when no board is cached: 2 s under 300 s, 5 s under 900 s,
    else 10 s. This matches all 24 cached boards and the tile times of gp-01..06."""
    return 2.0 if duration < 300 else 5.0 if duration < 900 else 10.0


def _sheets(folder, ext):
    out = {}
    for f in folder.glob(f"M*{ext}"):
        m = re.fullmatch(r"M(\d+)" + re.escape(ext), f.name)
        if m:
            out[int(m.group(1))] = f
    return dict(sorted(out.items()))


def _layout(im, b, path):
    """(tile width, slots) of one sheet. yt-dlp reports 159 px for the 160 px
    tiles of 5x5 boards, so the sheet decides within one pixel. A final sheet
    may be shorter (fewer rows) or, with one row, narrower (fewer columns)."""
    rows, extra_h = divmod(im.height, b["h"])
    for w in (b["w"], b["w"] + 1, b["w"] - 1):
        cols, extra_w = divmod(im.width, w)
        full = cols == b["cols"]
        if not extra_w and not extra_h and 1 <= rows <= b["rows"] and (full or (rows == 1 and cols < b["cols"])):
            return w, [o for o in range(rows * b["cols"]) if o % b["cols"] < cols]
    raise CacheError(f"Unexpected sheet layout {path} {im.size}")


def _sheet_frames(kind, folder, duration):
    b = _board(kind, folder)
    per = b["cols"] * b["rows"]
    for n, path in _sheets(folder, b["ext"]).items():
        with Image.open(path) as im:
            w, slots = _layout(im, b, path)
            sheet = im.convert("RGB")
        for offset in slots:
            k = n * per + offset
            at = k * b["interval"]
            if k >= b["count"] or at >= duration:
                continue  # padding tile, or a tile past the end of the lecture
            x, y = (offset % b["cols"]) * w, (offset // b["cols"]) * b["h"]
            yield at, sheet.crop((x, y, x + w, y + b["h"]))


def _tile_frames(folder, vid, duration):
    rows = [r for r in _load(folder / "gp.json") if r["video"] == vid]
    for r in sorted(rows, key=lambda r: r["approx_seconds"]):
        at = float(r["approx_seconds"])
        if not (0 <= at < duration):
            continue
        with Image.open(folder / r["tile"]) as im:
            tile = im.convert("RGB")
        if hashlib.sha256(tile.tobytes()).hexdigest() != r["hash"]:
            raise CacheError(f"Hash mismatch {r['tile']}")
        yield at, tile


def frames(lesson_id):
    """Yield (at_seconds, RGB tile) for every cached frame of the lecture, ascending.

    One sheet is decoded at a time. Times are the storyboard slot starts
    (index x interval), so a tile shows the lecture somewhere in
    [at, at + interval). Lectures whose cache is partial yield only what is
    cached: see coverage().
    """
    info = lessons()[lesson_id]
    kind, folder = _paths(lesson_id)["frames"]
    if kind == "tiles":
        yield from _tile_frames(folder, info["video_id"], info["duration"])
        return
    last = -1.0
    for at, tile in _sheet_frames(kind, folder, info["duration"]):
        if at <= last:
            raise CacheError(f"{lesson_id}: frame times not ascending")
        last = at
        yield at, tile


def coverage():
    """One row per lecture: caption and frame counts, selection type and gaps."""
    out = []
    for lid, info in lessons().items():
        report = {}
        caps = timeline(lid, _report=report)
        kind, folder = _paths(lid)["frames"]
        if kind == "tiles":
            rows = [r for r in _load(folder / "gp.json") if r["video"] == info["video_id"]]
            times = sorted(float(r["approx_seconds"]) for r in rows)
            interval, selection = _slot_interval(info["duration"]), SECTION_TILES
            expected = math.ceil(info["duration"] / interval)
            size = f'{rows[0]["width"]}x{rows[0]["height"]}' if rows else "-"
        else:
            b = _board(kind, folder)
            per = b["cols"] * b["rows"]
            interval = b["interval"]
            expected = sum(1 for k in range(b["count"]) if k * interval < info["duration"])
            times = []
            for n, path in _sheets(folder, b["ext"]).items():
                with Image.open(path) as im:
                    width, slots = _layout(im, b, path)
                times += [k * interval for k in (n * per + o for o in slots)
                          if k < b["count"] and k * interval < info["duration"]]
            total_sheets = math.ceil(b["count"] / per)
            selection = COMPLETE if len(_sheets(folder, b["ext"])) >= total_sheets else SELECTED_SHEETS
            size = f'{width}x{b["h"]}' if times else "-"
        seconds_covered = len(times) * interval
        out.append(dict(
            lesson=lid, family=info["family"], course=info["course"], video_id=info["video_id"],
            duration=info["duration"], captions=len(caps),
            caption_span=(caps[0]["start"], caps[-1]["end"]) if caps else None,
            dropped=report, frames=len(times), expected_frames=expected, interval=interval,
            tile=size, selection=selection,
            frame_span=(times[0], times[-1]) if times else None,
            covered_share=round(min(1.0, seconds_covered / info["duration"]), 3),
        ))
    return out


def _table(rows):
    lines = ["| Lesson | Video | Duration s | Captions | Dropped | Frames / slots | Interval s | Tile | Frame selection | Share of lecture with a frame |",
             "|---|---|---:|---:|---|---:|---:|---|---|---:|"]
    for r in rows:
        dropped = ", ".join(f"{k} {v}" for k, v in sorted(r["dropped"].items())) or "0"
        lines.append(f'| {r["lesson"]} | {r["video_id"]} | {r["duration"]:.0f} | {r["captions"]} | {dropped} '
                     f'| {r["frames"]} / {r["expected_frames"]} | {r["interval"]:g} | {r["tile"]} '
                     f'| {r["selection"]} | {r["covered_share"]:.0%} |')
    return "\n".join(lines)


def check():
    """Reproducible checks over every lecture. Returns a list of problems (empty if fine)."""
    problems = []
    for lid, info in lessons().items():
        rows = timeline(lid)
        if not rows:
            problems.append(f"{lid}: no captions")
        if any(a["start"] > b["start"] for a, b in zip(rows, rows[1:])):
            problems.append(f"{lid}: captions not sorted")
        if any(not (0 <= r["start"] < r["end"] <= info["duration"]) for r in rows):
            problems.append(f"{lid}: caption outside lecture")
        last, n = -1.0, 0
        for at, im in frames(lid):
            n += 1
            if not (last < at < info["duration"]) or im.mode != "RGB" or min(im.size) < 1:
                problems.append(f"{lid}: bad frame at {at}")
                break
            last = at
    return problems


def main(argv=None):
    rows = coverage()
    print(_table(rows))
    caps = sum(r["captions"] for r in rows)
    fr = sum(r["frames"] for r in rows)
    print(f"\n{len(rows)} lectures, {caps} caption intervals, {fr} frames; "
          f"{sum(r['selection'] == COMPLETE for r in rows)} with complete storyboards")
    problems = check()
    print("checks:", "ok" if not problems else "\n".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
