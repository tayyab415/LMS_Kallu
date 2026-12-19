"""Check the six local inputs. Only --fetch contacts public source pages."""

import argparse
import hashlib
import io
import json
import math
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

from evals.lecture.timelines import lessons

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[2] / ".local/moments/tb"
PLAYLIST = "PLZHQObOWTQDMsr9K-rj53DwVRMYO3t5Yr"
CHANNEL = "UCYO_jab_esuFRV4b17AJtAw"
COMMIT = "9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9"
WATCH = "https://www.youtube.com/watch?v="
LIMIT = 32_000_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def get(url, limit=2_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as response:
        data = response.read(limit + 1)
    require(len(data) <= limit, "Oversize public input")
    return data


def page(url, variable):
    html = get(url, 5_000_000).decode("utf-8")
    start = re.search(variable + r"\s*=\s*", html)
    require(start, f"Missing {variable} on public page")
    return json.JSONDecoder().raw_decode(html[start.end():])[0]


def check_playlist(meta):
    data = page(meta["playlist_url"], "ytInitialData")
    header = data["header"]["playlistHeaderRenderer"]
    require(header["playlistId"] == PLAYLIST and header["ownerEndpoint"]["browseEndpoint"]["browseId"]
            == CHANNEL, "Playlist identity changed")
    tabs = data["contents"]["twoColumnBrowseResultsRenderer"]["tabs"]
    sections = tabs[0]["tabRenderer"]["content"]["sectionListRenderer"]["contents"]
    items = sections[0]["itemSectionRenderer"]["contents"]
    ids = [item["lockupViewModel"]["contentId"] for item in items if "lockupViewModel" in item]
    for row in meta["videos"]:
        require(ids[row["position"] - 1] == row["video_id"], f"{row['id']} changed playlist position")


def captions(row, duration):
    link = get(row["identity_url"])
    require(link.decode().strip() in ("https://youtu.be/" + row["video_id"], row["watch_url"]),
            f"{row['id']} caption video mismatch")
    raw = get(row["captions_url"])
    cues = []
    for text, start, end in json.loads(raw):
        require(math.isfinite(start) and math.isfinite(end), "Bad caption time")
        cues.append(dict(start=max(0, start), end=min(duration, end), text=text.strip()))
    cues.sort(key=lambda cue: (cue["start"], cue["end"]))
    validate_cues(cues, duration)
    return encode(cues), dict(identity_sha256=sha(link), captions_sha256=sha(raw), cues=len(cues))


def validate_cues(cues, duration):
    require(cues and cues == sorted(cues, key=lambda c: (c["start"], c["end"])), "Unsorted or missing cues")
    for cue in cues:
        require(set(cue) == {"start", "end", "text"} and cue["text"].strip()
                and 0 <= cue["start"] < cue["end"] <= duration, "Invalid cue")


def collect(row):
    vid = row["video_id"]
    player = page(row["watch_url"], "ytInitialPlayerResponse")
    details = player["videoDetails"]
    require(details["videoId"] == vid and details["channelId"] == CHANNEL
            and player["playabilityStatus"]["status"] == "OK" and not details["isPrivate"]
            and not details["isLiveContent"] and not player["microformat"]["playerMicroformatRenderer"]["isUnlisted"],
            f"{vid} is not the expected public recording")
    duration = int(details["lengthSeconds"])
    cues, info = captions(row, duration)
    spec = player["storyboards"]["playerStoryboardSpecRenderer"]["spec"]
    base, *levels = spec.split("|")
    level, fields = max(enumerate(s.split("#") for s in levels), key=lambda pair: int(pair[1][0]))
    w, h, count, cols, rows, ms = map(int, fields[:6])
    interval = ms / 1000
    require(interval > 0 and fields[6] == "M$M", "Unknown storyboard format")
    slots = math.ceil(duration / interval)
    require(0 < slots <= count, f"{vid} lacks a complete preview grid")
    per_sheet = cols * rows
    sheets = math.ceil(count / per_sheet)

    def sheet(index):
        url = base.replace("$L", str(level)).replace("$N", f"M{index}") + "&sigh=" + fields[7]
        parts = urlsplit(url)
        require(parts.scheme == "https" and parts.netloc == "i.ytimg.com"
                and parts.path == f"/sb/{vid}/storyboard3_L{level}/M{index}.jpg", "Unexpected sheet URL")
        return get(url)

    raw_hash, pixels = hashlib.sha256(), hashlib.sha256()
    tiles = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for index, data in enumerate(pool.map(sheet, range(sheets))):
            raw_hash.update(hashlib.sha256(data).digest())
            first = index * per_sheet
            n = min(per_sheet, count - first)
            with Image.open(io.BytesIO(data)) as im:
                require(im.format == "JPEG" and im.size == (min(cols, n) * w, math.ceil(n / cols) * h),
                        f"{vid} unexpected sheet {index} dimensions or format")
                rgb = im.convert("RGB")
            for offset in range(min(n, slots - first)):
                x, y = offset % cols * w, offset // cols * h
                tile = rgb.crop((x, y, x + w, y + h))
                pixels.update(tile.tobytes())
                out = io.BytesIO()
                tile.save(out, "PNG")
                tiles.append(out.getvalue())
    require(len(tiles) == slots, "Incomplete grid")
    info.update(duration=duration, interval=interval, width=w, height=h, columns=cols, rows=rows,
                published_cells=count, slots=slots, sheets=sheets, sheets_sha256=raw_hash.hexdigest(),
                rgb_sha256=pixels.hexdigest(), normalized_sha256=sha(cues))
    return info, cues, tiles


def manifest(meta):
    videos = meta["videos"]
    vids = {v["video_id"] for v in videos}
    old = {v["video_id"] for v in lessons().values()}
    require(len(old) == 30 and len(videos) == len(vids) == 6 and not vids & old, "Video cohort mismatch")
    require(meta["playlist_url"] == "https://www.youtube.com/playlist?list=" + PLAYLIST
            and meta["channel_id"] == CHANNEL, "Unexpected playlist")
    rows = []
    for i, v in enumerate(videos, 1):
        name = f"tb-a{i}"
        prefix = v["identity_url"].removesuffix("video_url.txt")
        require(v["id"] == name and re.fullmatch(r"[\w-]{11}", v["video_id"])
                and v["watch_url"] == WATCH + v["video_id"]
                and prefix.startswith(f"https://raw.githubusercontent.com/3b1b/captions/{COMMIT}/")
                and v["captions_url"] == prefix + "english/sentence_timings.json", f"{name} source mismatch")
        require(v["slots"] == math.ceil(v["duration"] / v["interval"]) <= v["published_cells"]
                and v["sheets"] == math.ceil(v["published_cells"] / (v["rows"] * v["columns"])),
                f"{name} incomplete grid")
        rows.append(dict(id=name, video_id=v["video_id"], duration=v["duration"], interval=v["interval"],
                         captions=f"{name}.json", frames=name))
    return rows


def fetch(meta, rows):
    check_playlist(meta)
    pending = {}
    for video, row in zip(meta["videos"], rows):
        info, cues, tiles = collect(video)
        for key, value in info.items():
            require(video[key] == value, f"{row['id']} changed {key}")
        pending[CACHE / row["captions"]] = cues
        for k, tile in enumerate(tiles):
            pending[CACHE / row["frames"] / f"{k:05d}.png"] = tile
    pending[CACHE / "manifest.json"] = encode(rows)
    require(sum(len(data) for data in pending.values()) < LIMIT, "Cache too large")
    for path, data in pending.items():
        require(not path.exists() or path.read_bytes() == data, f"Preserving changed local file {path}")
    for path, data in pending.items():
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(data)


def verify(meta, rows):
    require(json.loads((CACHE / "manifest.json").read_bytes()) == rows, "Manifest mismatch")
    for video, row in zip(meta["videos"], rows):
        raw = (CACHE / row["captions"]).read_bytes()
        cues = json.loads(raw)
        validate_cues(cues, row["duration"])
        require(sha(raw) == video["normalized_sha256"] and len(cues) == video["cues"], "Captions changed")
        directory = CACHE / row["frames"]
        files = sorted(directory.iterdir())
        require([f.name for f in files] == [f"{k:05d}.png" for k in range(video["slots"])],
                f"{row['id']} slot list mismatch")
        pixels = hashlib.sha256()
        for file in files:
            with Image.open(file) as tile:
                require(tile.format == "PNG" and tile.mode == "RGB" and not tile.is_animated
                        and tile.size == (video["width"], video["height"]), f"Invalid tile {file}")
                pixels.update(tile.tobytes())
        require(pixels.hexdigest() == video["rgb_sha256"], f"{row['id']} pixels or order changed")
        print(row["id"], row["video_id"], row["duration"], "s,", len(cues), "cues,", len(files), "tiles")
    size = sum(p.stat().st_size for p in CACHE.rglob("*") if p.is_file())
    require(size < LIMIT, "Cache too large")
    print(f"Verified {len(rows)} new lectures, {size:,} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="capture and check against sources.json")
    args = parser.parse_args()
    metadata = json.loads((HERE / "sources.json").read_bytes())
    records = manifest(metadata)
    if args.fetch:
        fetch(metadata, records)
    verify(metadata, records)
