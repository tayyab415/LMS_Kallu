"""Fetch verified originals, then make a private, offline lecture library."""
import argparse
from html import escape
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(ROOT))

from scripts.setup_search import open_download, verify

DATA = ROOT / "evals" / "longform"
FOLDER = ROOT / ".local" / "lectures"
RAW = FOLDER / "raw"


def sources():
    return json.loads((DATA / "sources.json").read_bytes())


def originals(manifest, fetch):
    RAW.mkdir(parents=True, exist_ok=True)
    for lesson in manifest["lectures"]:
        assets = list(lesson["captions"].values())
        if "video" in lesson:
            assets.append(lesson["video"])
        for asset in assets:
            path = RAW / asset["file"]
            expected = asset["bytes"], asset["sha256"]
            if fetch and not path.exists():
                print("Downloading", path.name, flush=True)
                with NamedTemporaryFile(dir=RAW, delete=False) as target:
                    stage = Path(target.name)
                    try:
                        with open_download(asset["url"]) as source:
                            verify(source, *expected, output=target)
                        target.close()
                        stage.replace(path)
                    finally:
                        stage.unlink(missing_ok=True)
            with path.open("rb") as source:
                verify(source, *expected)
            print("Verified", path.name)


def timestamp(t):
    minutes, ms = divmod(round(t * 1000), 60000)
    return f"{minutes // 60:02}:{minutes % 60:02}:{ms // 1000:02}.{ms % 1000:03}"


def transcript(lesson):
    """Only English shares the video clock. Keep separate Hindi tracks intact in raw."""
    path = RAW / lesson["captions"]["en"]["file"]
    if path.suffix == ".vtt":
        return path.read_text(encoding="utf-8-sig")
    # NPTEL marks starts only. Keep each cue visible until the next one.
    rows = json.loads(path.read_bytes())["cues"]
    starts = [row["t"] for row in rows] + [int(lesson["duration"] * 1000) / 1000]
    result = ["WEBVTT\n"]
    for row, end in zip(rows, starts[1:], strict=True):
        text = escape(" ".join(row["text"].split()), quote=False)
        result.append(f'{timestamp(row["t"])} --> {timestamp(end)}\n{text}\n')
    return "\n".join(result)


def packets(manifest):
    from learning.lectures import read_cues

    folder = FOLDER / "annotate"
    folder.mkdir(exist_ok=True)
    for lesson in manifest["lectures"]:
        lid = lesson["id"]
        vtt = FOLDER / f"{lid}.en.vtt"
        vtt.write_text(transcript(lesson), encoding="utf-8")
        rows = read_cues(vtt)
        if any(row["end"] > lesson["duration"] for row in rows):
            raise ValueError(f"{lid}: captions exceed video")
        lines = [lesson["credit"], lesson["url"], manifest["licence_url"],
                 f'{lid} | {lesson["duration"]} seconds | English cue times in seconds',
                 "Whitespace normalized. NPTEL cue ends inferred from next start or video end.", ""]
        lines.extend(f'{r["start"]:.3f} - {r["end"]:.3f}  {r["text"]}' for r in rows)
        (folder / f"{lid}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def lesson_data(lesson, draft, items):
    from learning.lectures import read_cues

    lid = lesson["id"]
    media = lesson["video"]["file"]
    destination = FOLDER / media
    original = RAW / media
    if not destination.exists() or not destination.samefile(original):
        destination.unlink(missing_ok=True)
        try:
            os.link(original, destination)
        except OSError:
            shutil.copyfile(original, destination)
    en = f"{lid}.en.vtt"
    cues = read_cues(FOLDER / en)
    chapters = []
    sections = draft["sections"]
    ends = [s["start"] for s in sections[1:]] + [lesson["duration"]]
    for i, (section, end) in enumerate(zip(sections, ends, strict=True)):
        start = section["start"]
        chapters.append(dict(title=section["title"], text=section["text"], visual="",
                             start=start, end=end))
        quote = " ".join(c["text"] for c in cues
                         if section["quote"][0] <= c["start"] <= section["quote"][1])
        if "excerpt" in section:
            quote = quote[slice(*section["excerpt"])]
        common = dict(topic=i, origin="ai-draft", quote=quote)
        items[f"{lid}.{i}.quiz"] = dict(**common, **section["quiz"])
        items[f"{lid}.{i}.explain"] = dict(**common, steps=section["steps"])
    return dict(id=lid, title=lesson["title"], duration=lesson["duration"], skill=lid,
                requires=[], summary=draft["summary"], credit=lesson["credit"] + " " +
                lesson["url"] + " • Study notes and caption formatting adapted under " +
                "https://creativecommons.org/licenses/by-nc-sa/4.0/",
                media=media, captions={"en": en}, chapters=chapters)


def build(manifest):
    from learning.lectures import Pack

    packets(manifest)
    drafts = json.loads((DATA / "drafts.json").read_bytes())
    items = {}
    courses = []
    for cid, course in manifest["courses"].items():
        lessons = [lesson_data(r, drafts[r["id"]], items) for r in manifest["lectures"]
                   if r["course"] == cid and "video" in r]
        courses.append(dict(id=cid, title=course["title"], description=course["description"],
                            skills=[], source=course["source"], lessons=lessons))
    data = dict(version=1, courses=courses, items=items)
    pack = Pack(FOLDER, data)
    # Prepare local indexes here so the learner's first search never pays for a cold build.
    for course in pack.courses:
        for lesson in course["lessons"]:
            print("Preparing search", lesson["id"], flush=True)
            pack._index(lesson["id"])
    staged = FOLDER / "pack.json.tmp"
    staged.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    staged.replace(FOLDER / "pack.json")
    print(f'{len(courses)} courses, {sum(len(c["lessons"]) for c in courses)} lessons, '
          f'{len(items)} draft items, {len(manifest["lectures"])} annotation packets')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("fetch", "build"))
    args = parser.parse_args()
    manifest = sources()
    originals(manifest, args.command == "fetch")
    if args.command == "build":
        build(manifest)


if __name__ == "__main__":
    main()
