"""Offline verification. Default output contains no lesson details.

--evidence requires the local raw sources and replays all provenance checks.
--record creates hashes.json once after a successful full check.
"""

import argparse
from hashlib import sha256
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import check
from fetch import (
    CACHE,
    CHANNELS,
    FOLDERS,
    HERE,
    LIMIT,
    LISTS,
    RAW,
    VIDEOS,
    WATCH,
    address,
    encoded,
    load,
    preview_image,
    require,
)

ROOT = HERE.parents[2]
PACKET = (
    "gp.json",
    "threeblue.json",
    "previews.json",
    "fetch.py",
    "tiles.py",
    "build.py",
    "check.py",
    "validate.py",
    "NOTES.md",
    "AUDIT.md",
)
MANIFEST = HERE / "hashes.json"
FORBIDDEN = re.compile(
    r"\?|\b(?:hints?|traps?|quizzes|quiz|rubric|distractors?|grading|grade|grading notes|"
    r"sample question|correct answer|wrong answer|answer key|test case|multiple choice|"
    r"common mistake|common error|option [a-d]|try it|your turn)\b",
    re.I,
)
VIDEO_PATTERN = re.compile(r"(?:[?&]v=|youtu\.be/|/embed/|/shorts/|/live/)([\w-]{11})(?![\w-])")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


PRIOR_DIRS = ("evals/teachers", "evals/transfer/sources", "evals/workshop/sources")


def prior():
    files = [ROOT / folder / f"{course}.json" for folder in PRIOR_DIRS for course in VIDEOS]
    ids, videos, hashes = set(), set(), {}
    for path in files:
        raw = path.read_text()
        require(
            not any(vid in raw for group in VIDEOS.values() for vid in group.values()),
            "A new source appears in an earlier file",
        )
        hashes[str(path.relative_to(ROOT))] = digest(path)
        videos.update(VIDEO_PATTERN.findall(raw))
        data = load(path)
        if isinstance(data, dict) and "lessons" in data:
            ids.add(data["id"])
            for lesson in data["lessons"]:
                ids.add(lesson["id"])
                if "video_id" in lesson:
                    videos.add(lesson["video_id"])
    require(len(videos) == 24, "Exclusion set is incomplete")
    new = [vid.encode() for group in VIDEOS.values() for vid in group.values()]
    for path in sorted((ROOT / "evals").rglob("*")):
        if path.is_file() and HERE.parent not in path.parents and path.suffix in {".json", ".md", ".py", ".jsonl", ".tsv"}:
            require(not any(vid in path.read_bytes() for vid in new), "A new source appears elsewhere in evals")
    return ids, videos, hashes


def schema(record, reference):
    require(
        set(record) == set(reference) and all(type(record[k]) is type(v) for k, v in reference.items()),
        "Schema differs from transfer",
    )
    for key, value in record.items():
        if isinstance(value, str):
            require(value == value.strip() and (value or key == "visual"), "Empty or padded field")
            if key in {"title", "text", "visual"}:
                require(not FORBIDDEN.search(value), "Non-teaching material")


def layout():
    ids, videos, hashes = prior()
    excluded = len(videos)
    samples = load(HERE / "previews.json")
    require(set(samples) == set(VIDEOS), "Missing preview selection")
    lengths, visual, frames = [], 0, 0
    for course, playlist in VIDEOS.items():
        module = load(HERE / f"{course}.json")
        ref = load(ROOT / "evals/workshop/sources" / f"{course}.json")
        schema(module, ref)
        require(module["id"] not in ids and len(module["lessons"]) == 3, "Invalid course")
        ids.add(module["id"])
        require(set(samples[course]) == {str(p) for p in playlist}, "Preview positions")
        for pos, lesson in zip(playlist, module["lessons"]):
            schema(lesson, ref["lessons"][0])
            vid = playlist[pos]
            require(lesson["id"] not in ids and vid not in videos, "Reuse of lesson or source")
            ids.add(lesson["id"])
            videos.add(vid)
            require(lesson["source"] == WATCH + vid, "Wrong lecture link")
            times = samples[course][str(pos)]
            require(len(lesson["chapters"]) == len(times) == 2, "Expected two windows")
            end = -1
            for chapter, selected in zip(lesson["chapters"], times):
                schema(chapter, ref["lessons"][0]["chapters"][0])
                a, b = chapter["start"], chapter["end"]
                require(0 <= a < b <= lesson["duration"] and end < a, "Timing or overlap")
                end = b
                require(chapter["source"] == f"{WATCH}{vid}&t={a}s", "Invalid section link")
                words = len(chapter["text"].split())
                require(50 <= words <= 115, "Length outside target")
                lengths.append(words)
                require(
                    len(selected) == 8
                    and sorted(set(selected)) == selected
                    and all(a <= t < b for t in selected),
                    "Preview outside section",
                )
                quoted_times = {int(n) for n in re.findall(r"\b(\d+) s\b", chapter["visual"])}
                require(
                    quoted_times <= set(selected) and bool(quoted_times) == bool(chapter["visual"]),
                    "Unmatched visual reference",
                )
                visual += bool(chapter["visual"])
                frames += len(selected)
    return hashes, dict(
        videos=len(videos) - excluded,
        prior_videos=excluded,
        reused=0,
        sections=len(lengths),
        min_words=min(lengths),
        max_words=max(lengths),
        visual=visual,
        sampled_tiles=frames,
    )


def grams(text):
    words = re.findall(r"[a-z]+", text.lower())
    return {tuple(words[i : i + 8]) for i in range(len(words) - 7)}


def boundaries(course, pos, rows, lesson):
    first, second = lesson["chapters"]
    require(
        not any(a < first["end"] and b > second["start"] for _, a, b in rows),
        "One caption overlaps both windows",
    )
    indices = []
    for chapter, (_, left, right, _, _) in zip(lesson["chapters"], build.SECTIONS[course][pos][1]):
        start = next(i for i, r in enumerate(rows) if abs(r[1] - left) < 0.001)
        end = next(i for i, r in enumerate(rows) if abs(r[2] - right) < 0.001)
        require(
            start < end
            and all(chapter["start"] <= a < b <= chapter["end"] for _, a, b in rows[start : end + 1]),
            "Caption range mismatch",
        )
        indices.append([start, end])
    require(indices[0][1] < indices[1][0], "Caption reuse")
    return indices


def evidence():
    inputs, sources, grams_seen = {}, {}, set()
    samples = load(HERE / "previews.json")
    require(sum(p.stat().st_size for p in CACHE.rglob("*") if p.is_file()) <= LIMIT, "Oversized cache")

    def record(path):
        inputs[str(path.relative_to(CACHE))] = digest(path)

    for course, expected in VIDEOS.items():
        path = CACHE / course / "playlist.txt"
        record(path)
        positions = {
            int(i): vid for i, vid in (line.split("|") for line in path.read_text().splitlines())
        }
        module = build.render(course)
        require(
            build.serialized(module) == (HERE / f"{course}.json").read_bytes(), "Rebuilt lessons differ"
        )
        sources[course] = {
            "playlist": "https://www.youtube.com/playlist?list=" + LISTS[course],
            "videos": [],
        }
        for pos, lesson in zip(expected, module["lessons"]):
            directory = CACHE / course / str(pos)
            vid = expected[pos]
            for name in ("meta.json", "captions.json", "cadence.json"):
                record(directory / name)
            meta, timing = load(directory / "meta.json"), load(directory / "cadence.json")
            require(
                meta["id"] == vid == positions[pos] == timing["video_id"]
                and meta["duration"] == lesson["duration"]
                and meta["channel_id"] == CHANNELS[course]
                and meta["availability"] == "public",
                "Inconsistent video metadata",
            )
            board = meta["board"]
            require(
                all(timing[k] == board[k] for k in ("columns", "rows", "width", "height"))
                and math.ceil(timing["count"] / (timing["columns"] * timing["rows"])) == board["sheets"],
                "Inconsistent storyboard",
            )
            rows = build.caption_rows(course, directory)
            require(
                all(0 <= a < b for _, a, b in rows)
                and all(a[1] <= b[1] for a, b in zip(rows, rows[1:])),
                "Invalid caption timeline",
            )
            info = dict(
                position=pos,
                source=lesson["source"],
                duration=meta["duration"],
                caption_rows=len(rows),
                selected_rows_inclusive_zero_based=boundaries(course, pos, rows, lesson),
                preview_interval_ms=timing["interval_ms"],
                tile_size=[timing["width"], timing["height"]],
            )
            if course == "gp":
                speech = load(directory / "captions.json")
                require(
                    speech["video_id"] == vid
                    and speech["language_code"] == "hi"
                    and speech["is_generated"] is True,
                    "Hindi track identity",
                )
                info["caption_source"] = "YouTube auto hi"
                info["creator_starts"] = [int(r["start_time"]) for r in meta["chapters"]]
            else:
                link = directory / "video_url.txt"
                record(link)
                require(
                    link.read_text().strip() in ("https://youtu.be/" + vid, WATCH + vid)
                    and f"Chapter {pos}," in meta["title"],
                    "Caption identity or chapter number",
                )
                info["caption_source"] = f"{RAW}/{FOLDERS[pos]}/english/sentence_timings.json"
                info["caption_link_check"] = f"{RAW}/{FOLDERS[pos]}/video_url.txt"
            grams_seen.update(grams(" ".join(row[0] for row in rows)))
            sprites = {}
            for times in samples[course][str(pos)]:
                for t in times:
                    sheet, offset, seconds = address(timing, t)
                    require(t == seconds and sheet < board["sheets"], "Preview grid mismatch")
                    if sheet not in sprites:
                        path = directory / f"M{sheet}.sprite"
                        record(path)
                        sprites[sheet] = preview_image(path.read_bytes(), board).height
                    require(
                        (offset // timing["columns"] + 1) * timing["height"] <= sprites[sheet],
                        "Missing preview tile",
                    )
            sources[course]["videos"].append(info)
    for course in VIDEOS:
        for lesson in load(HERE / f"{course}.json")["lessons"]:
            for ch in lesson["chapters"]:
                for key in ["text", "visual"]:
                    require(not grams(ch[key]).intersection(grams_seen), "Eight-word caption match")
    raw = {
        str(p.relative_to(CACHE))
        for p in CACHE.rglob("*")
        if p.is_file() and p.relative_to(CACHE).parts[0] != "views"
    }
    require(set(inputs) == raw, "Unaccounted evidence files")
    return {"source_inputs_sha256": inputs, "provenance": sources}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", action="store_true")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    prior_hashes, results = layout()
    counts = check.verify()
    require(
        set(counts)
        == {
            f"{group}.{position}.{section}"
            for group in VIDEOS
            for position in VIDEOS[group]
            for section in (1, 2)
        },
        "Unverified section",
    )
    data = {f: digest(HERE / f) for f in PACKET}
    data.update(prior_sha256=prior_hashes, layout=results, math_checks=counts)
    if args.record or args.evidence:
        data.update(evidence())
    if args.record:
        with MANIFEST.open("xb") as out:
            out.write(encoded(data))
    expected = load(MANIFEST)
    require(all(expected.get(key) == value for key, value in data.items()), "Manifest mismatch")
    if args.record or args.evidence:
        require(expected == data, "Stale manifest fields")
    print(
        f"{results['videos']} videos, {results['sections']} sections, "
        f"{results['reused']} overlaps with {results['prior_videos']} prior videos, "
        f"{results['visual']} visual notes, {sum(counts.values())} math checks passed."
    )
    if "source_inputs_sha256" in data:
        print(
            f"{len(data['source_inputs_sha256'])} source hashes and {results['sampled_tiles']} sampled tiles verified."
        )
    else:
        print("Skipped raw evidence. Pass --evidence with the local source cache.")


if __name__ == "__main__":
    main()
