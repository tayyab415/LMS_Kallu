"""Check the public teacher records against local, unshipped source material."""
from __future__ import annotations

import hashlib
import json
from PIL import Image
from .corpus import ROOT, catalog

CACHE = ROOT / ".local/teachers"


def subtitles(course_id, lesson):
    """(start, end, line) in seconds. Never manufacture missing subtitle times."""
    if course_id == "gp":
        path = CACHE / "gp/captions" / (lesson["video_id"] + ".json")
        data = json.loads(path.read_text())
        assert data["language_code"] == "hi" and data["is_generated"]
        return [(s["start"], s["start"] + s["duration"], s["text"]) for s in data["snippets"]]
    folder = CACHE / "threeblue" / lesson["id"]
    assert (folder / "video_url.txt").read_text().strip().endswith(lesson["video_id"])
    data = json.loads((folder / "english_sentence_timings.json").read_text())
    return [(start, end, line) for line, start, end in data]


def excerpt(lines, chapter):
    # A caption spanning a pause could contain the next result. Leave it out.
    return [text for a, b, text in lines if chapter["start"] <= a < b <= chapter["end"] and text.strip()]


def verify(data):
    report = {}
    for course in data[1:]:
        name = course["id"]
        tiles = json.loads((CACHE / "frames" / (name + ".json")).read_text())
        rows = []
        for n, lesson in enumerate(course["lessons"], 1):
            vid = lesson["video_id"]
            if name == "gp":
                metadata = json.loads((CACHE / "gp/meta" / (vid + ".json")).read_text())
                assert metadata["playlist_index"] == n
                assert metadata["channel"] == "Dr.Gajendra Purohit"
            else:
                folder = CACHE / "threeblue"
                metadata = json.loads((folder / lesson["id"] / "yt_meta.json").read_text())
                playlist = json.loads((folder / "playlist.json").read_text())
                assert playlist["entries"][n-1]["id"] == vid
                assert metadata["channel"] == "3Blue1Brown"
            assert metadata["id"] == vid and metadata["duration"] == lesson["duration"]
            lines = subtitles(name, lesson)
            assert lines
            for i, ch in enumerate(lesson["chapters"]):
                assert ch["visual"]
                if name == "gp":
                    assert vid in ch["source"]
                else:
                    assert ch["source"].startswith("https://github.com/3b1b/captions/blob/")
                captions = excerpt(lines, ch)
                assert captions, (vid, i)
                samples = [r for r in tiles if r["video"] == vid and r["chapter"] == i]
                assert len(samples) == 3
                for r in samples:
                    assert ch["start"] <= r["approx_seconds"] < ch["end"]
                    with Image.open(CACHE / "frames" / r["tile"]) as tile:
                        assert tile.size == (r["width"], r["height"])
                        assert hashlib.sha256(tile.tobytes()).hexdigest() == r["hash"]
                rows.append(dict(video=vid, section=i, start=ch["start"], end=ch["end"],
                                 lines=len(captions), frames=[r["approx_seconds"] for r in samples]))
        report[name] = dict(lectures=len(course["lessons"]), sections=len(rows), samples=len(tiles),
                            distinct_tiles=len({r["tile"] for r in tiles}),
                            duration=sum(l["duration"] for l in course["lessons"]),
                            seconds_selected=sum(r["end"]-r["start"] for r in rows), rows=rows)
    return report


if __name__ == "__main__":
    print(json.dumps(verify(catalog()), indent=2))
