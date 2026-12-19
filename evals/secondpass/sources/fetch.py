"""Collect public metadata, captions and selected YouTube preview sprites only.

Root command: python3 -IB evals/secondpass/sources/fetch.py --previews
Existing evidence stays intact. Start with an empty cache to recapture sources.
"""

import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.request
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[2] / ".local" / "secondpass" / "cache"
LIMIT = 35_000_000
COMMIT = "9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9"
RAW = f"https://raw.githubusercontent.com/3b1b/captions/{COMMIT}"
WATCH = "https://www.youtube.com/watch?v="
LISTS = {
    "gp": "PLU6SqdYcYsfIdsgzEZPlEz2PIn3gWgBtq",
    "threeblue": "PLZHQObOWTQDMsr9K-rj53DwVRMYO3t5Yr",
}
CHANNELS = {"gp": "UC_4NoVAkQzeSaxCgm-to25A", "threeblue": "UCYO_jab_esuFRV4b17AJtAw"}
VIDEOS = {
    "gp": {5: "O0W_EtXQMhQ", 12: "D7arN5Je6WA", 13: "QrcbgIMiVBg"},
    "threeblue": {3: "S0_qX4VJhMQ", 4: "YG15m2VwSjA", 7: "kfF40MiS7zA"},
}
FOLDERS = {3: "2017/derivative-formulas-geometrically", 4: "2017/chain-rule-and-product-rule", 7: "2017/limits"}


def require(test, why):
    if not test:
        raise ValueError(why)


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def load(path):
    return json.loads(path.read_bytes())


def store(path, data):
    if path.exists():
        require(path.read_bytes() == data, f"Changed input: {path.name}. Preserving prior evidence.")
        return
    require(
        sum(p.stat().st_size for p in CACHE.rglob("*") if p.is_file()) + len(data) <= LIMIT,
        "Cache size limit reached",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "secondpass-source-check/1.0"})
    with urllib.request.urlopen(req, timeout=30) as response:
        data = response.read(2_000_001)
    require(len(data) <= 2_000_000, "Unexpectedly large metadata or preview file")
    return data


def yt(*args):
    cmd = [
        "yt-dlp",
        "--ignore-config",
        "--no-update",
        "--no-cache-dir",
        "--skip-download",
        "--no-warnings",
        "--no-progress",
        *args,
    ]
    return subprocess.run(
        cmd,
        capture_output=True,
        check=True,
        timeout=90,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    ).stdout


def playlist(course):
    path = CACHE / course / "playlist.txt"
    if not path.exists():
        data = yt(
            "--flat-playlist",
            "--print",
            "%(playlist_index)s|%(id)s",
            "https://www.youtube.com/playlist?list=" + LISTS[course],
        )
        store(path, data)
    ids = {int(i): vid for i, vid in (line.split("|") for line in path.read_text().splitlines())}
    require(all(ids.get(pos) == vid for pos, vid in VIDEOS[course].items()), "Playlist changed")


def metadata(course, vid, directory):
    data = json.loads(yt("--dump-single-json", WATCH + vid))
    require(
        data["id"] == vid
        and data["channel_id"] == CHANNELS[course]
        and data["availability"] == "public",
        "Video identity or visibility changed",
    )
    meta = {
        key: data.get(key)
        for key in (
            "id",
            "title",
            "channel",
            "channel_id",
            "duration",
            "availability",
            "upload_date",
            "chapters",
        )
    }
    board = max(
        (f for f in data["formats"] if f["format_id"].startswith("sb") and f.get("fragments")),
        key=lambda f: f["width"],
    )
    meta["board"] = {k: board[k] for k in ("format_id", "width", "height", "fps", "columns", "rows")}
    meta["board"]["sheets"] = len(board["fragments"])
    store(directory / "meta.json", encoded(meta))
    return board


def captions(course, position, vid, directory):
    path = directory / "captions.json"
    if course == "gp":
        if not path.exists():
            from youtube_transcript_api import YouTubeTranscriptApi

            transcript = YouTubeTranscriptApi().fetch(vid, languages=["hi"])
            require(
                transcript.video_id == vid
                and transcript.language_code == "hi"
                and transcript.is_generated,
                "Unexpected caption source",
            )
            store(
                path,
                encoded(
                    {
                        "video_id": vid,
                        "language_code": "hi",
                        "is_generated": True,
                        "snippets": transcript.to_raw_data(),
                    }
                ),
            )
    else:
        prefix = f"{RAW}/{FOLDERS[position]}/"
        link = directory / "video_url.txt"
        if not link.exists():
            store(link, get(prefix + "video_url.txt"))
        require(
            link.read_text().strip() in ("https://youtu.be/" + vid, WATCH + vid),
            "Caption repository video mismatch",
        )
        if not path.exists():
            store(path, get(prefix + "english/sentence_timings.json"))
    rows = load(path)
    return len(rows["snippets"] if course == "gp" else rows)


def cadence(directory, board, vid):
    """Read the published frame spacing. Average fps drifts near the end of a video."""
    path = directory / "cadence.json"
    if not path.exists():
        req = urllib.request.Request(WATCH + vid, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            html = response.read(4_000_000).decode("utf-8", errors="replace")
        start = re.search(r"ytInitialPlayerResponse\s*=\s*", html)
        require(start, "No public player metadata")
        player = json.JSONDecoder().raw_decode(html[start.end() :])[0]
        require(player["videoDetails"]["videoId"] == vid, "Player identity changed")
        spec = player["storyboards"]["playerStoryboardSpecRenderer"]["spec"]
        levels = [list(map(int, level.split("#")[:6])) for level in spec.split("|")[1:]]
        width, height, count, cols, rows, interval = next(
            level for level in levels if level[:2] == [board["width"], board["height"]]
        )
        require(
            [cols, rows] == [board["columns"], board["rows"]] and interval > 0,
            "Unexpected player grid or spacing",
        )
        store(
            path,
            encoded(
                {
                    "video_id": vid,
                    "width": width,
                    "height": height,
                    "columns": cols,
                    "rows": rows,
                    "count": count,
                    "interval_ms": interval,
                }
            ),
        )
    return load(path)


def address(board, seconds):
    index = int(seconds * 1000 // board["interval_ms"])
    require(0 <= index < board["count"], "No such frame")
    sheet, offset = divmod(index, board["rows"] * board["columns"])
    return sheet, offset, index * board["interval_ms"] / 1000


def preview_image(data, board):
    from PIL import Image

    im = Image.open(io.BytesIO(data))
    require(
        im.format in {"JPEG", "WEBP", "PNG"} and not getattr(im, "is_animated", False),
        "Expected a static preview",
    )
    require(
        im.width == board["width"] * board["columns"] and im.height <= board["height"] * board["rows"],
        "Unexpected preview layout",
    )
    im.load()
    return im


def previews(directory, board, samples):
    timing = cadence(directory, board, load(directory / "meta.json")["id"])
    wanted = {address(timing, t)[0] for section in samples for t in section}
    for i in sorted(wanted):
        path = directory / f"M{i}.sprite"
        if path.exists():
            continue
        url = board["fragments"][i]["url"]
        parts = urlsplit(url)
        require(
            parts.scheme == "https" and (parts.hostname or "").endswith(".ytimg.com"),
            "Unexpected preview origin",
        )
        data = get(url)
        preview_image(data, board)
        store(path, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previews", action="store_true", help="include the sampled timeline previews")
    parser.add_argument("--course", choices=VIDEOS, help="restrict collection to one playlist")
    args = parser.parse_args()
    samples = load(HERE / "previews.json") if args.previews else {}
    for course, videos in VIDEOS.items():
        if args.course and course != args.course:
            continue
        playlist(course)
        for pos, vid in videos.items():
            directory = CACHE / course / str(pos)
            meta = directory / "meta.json"
            if args.previews or not meta.exists():
                board = metadata(course, vid, directory)
                if args.previews:
                    previews(directory, board, samples[course][str(pos)])
            n = captions(course, pos, vid, directory)
            print(f"{course} {pos}  {load(meta)['duration']} s  {n} caption entries", flush=True)


if __name__ == "__main__":
    main()
