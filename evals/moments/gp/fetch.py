"""Verify the six local inputs. Only --fetch reads public pages and images."""
import argparse
import hashlib
import io
import json
import math
import re
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

from evals.lecture.timelines import lessons

SOURCES = Path(__file__).with_name("sources.json")
LOCAL = SOURCES.resolve().parents[3] / ".local/moments/gp"
PLAYLIST = "https://www.youtube.com/playlist?list=PLU6SqdYcYsfI7fcHXlqXSw4mem16FLhrY"
CHANNEL = "UC_4NoVAkQzeSaxCgm-to25A"
WATCH = "https://www.youtube.com/watch?v="
CAPTIONS = "https://api.freetranscriptapi.com/v1/transcript?video_url={}&lang=hi"
VIDEOS = [(91, "H2Ji-Q4MfqU"), (94, "onFv73Btdno"), (95, "pkpe4aMGRg8"),
          (96, "raySzcgcBFk"), (98, "z5gongqrMv8"), (99, "S8YrED3mf5s")]
LIMIT = 32_000_000
ORIGIN = dict(playlist=PLAYLIST, channel="https://www.youtube.com/channel/" + CHANNEL,
              language="hi", tile_size=[320, 180])


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def get(url):
    # No cookies, credentials, proxies, redirects or video streams.
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0",
                                                   "Accept-Language": "en-US"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=30) as response:
            data = response.read(5_000_001)
    except OSError as exc:
        raise RuntimeError(f"{urlsplit(url).path}: HTTP {getattr(exc, 'code', 'failure')}") from None
    require(0 < len(data) <= 5_000_000, "empty or oversized response")
    return data


def embedded(url, name):
    page = get(url).decode()
    match = re.search(name + r"\s*=\s*", page)
    require(match, f"missing {name}")
    return json.JSONDecoder().raw_decode(page[match.end():])[0]


def values(obj, key):
    if isinstance(obj, list):
        for item in obj:
            yield from values(item, key)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                yield v
            else:
                yield from values(v, key)


def verify_playlist():
    page = embedded(PLAYLIST, "ytInitialData")
    meta = page["microformat"]["microformatDataRenderer"]
    require(not meta.get("unlisted") and urlsplit(meta["urlCanonical"]).query == urlsplit(PLAYLIST).query,
            "wrong or unlisted playlist")
    owners = list(values(page["sidebar"], "videoOwnerRenderer"))
    require(any(CHANNEL in values(o, "browseId") for o in owners), "playlist owner changed")
    items = [r["videoId"] for r in values(page["contents"], "playlistVideoRenderer")]
    if not items:
        items = [r["contentId"] for r in values(page["contents"], "lockupViewModel")
                 if r.get("contentType") == "LOCKUP_CONTENT_TYPE_VIDEO"]
    for pos, vid in VIDEOS:
        require(items[pos-1:pos] == [vid], f"playlist position {pos} changed")


def captions(vid, title, duration):
    raw = json.loads(get(CAPTIONS.format(vid)))
    require(raw["language"] == "hi" and raw["title"].split() == title.split(),
            f"{vid}: language or title mismatch")
    rows, clipped = [], 0
    for cue in raw["transcript"]:
        start = cue["start"]
        end = round(start + cue["duration"], 3)
        text = cue["text"].strip()
        require(text and 0 <= start < min(end, duration), f"{vid}: invalid caption")
        clipped += end > duration
        rows.append(dict(start=start, end=min(end, duration), text=text))
    rows.sort(key=lambda r: (r["start"], r["end"]))
    return rows, clipped


def collect(lid, pos, vid, files):
    player = embedded(WATCH + vid, "ytInitialPlayerResponse")
    details = player["videoDetails"]
    require(player["playabilityStatus"]["status"] == "OK" and details["videoId"] == vid
            and details["channelId"] == CHANNEL and not details.get("isPrivate"), f"{vid}: identity")
    tracks = player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]
    require(any(t["languageCode"] == "hi" and t.get("kind") == "asr" for t in tracks),
            f"{vid}: no Hindi track")
    # Public metadata only. Video renditions may differ by one frame.
    ms = [int(f["approxDurationMs"]) for f in player["streamingData"]["adaptiveFormats"]
          if f["mimeType"].startswith("video/")]
    duration = max(ms) / 1000
    require(max(ms) - min(ms) <= 100 and abs(duration - int(details["lengthSeconds"])) < 1,
            f"{vid}: conflicting durations")
    rows, clipped = captions(vid, details["title"], duration)
    files[f"{lid}.json"] = encode(rows)
    base, *levels = player["storyboards"]["playerStoryboardSpecRenderer"]["spec"].split("|")
    level = max(range(len(levels)), key=lambda i: int(levels[i].split("#")[0]))
    parts = levels[level].split("#")
    w, h, count, cols, grid_rows, step = map(int, parts[:6])
    require((w, h, cols, grid_rows, step) == (320, 180, 3, 3, 5000), f"{vid}: grid changed")
    interval = step / 1000
    slots = math.ceil(duration / interval)
    require(count >= slots, f"{vid}: incomplete preview grid")
    per_sheet = cols * grid_rows
    sheets = hashlib.sha256()
    pixels = hashlib.sha256()
    for n in range(math.ceil(count / per_sheet)):
        url = base.replace("$L", str(level)).replace("$N", parts[6]).replace("$M", str(n))
        u = urlsplit(url)
        require(u.scheme == "https" and u.netloc == "i.ytimg.com"
                and u.path == f"/sb/{vid}/storyboard3_L{level}/M{n}.jpg", f"{vid}: sheet address")
        data = get(url + "&sigh=" + parts[7])
        sheets.update(data)
        cells = min(per_sheet, count - n * per_sheet)
        with Image.open(io.BytesIO(data)) as image:
            require(image.format == "JPEG" and image.size ==
                    (min(cols, cells) * w, math.ceil(cells / cols) * h), f"{vid}: sheet {n}")
            rgb = image.convert("RGB")
        for j in range(cells):
            k = n * per_sheet + j
            if k >= slots:
                break
            x, y = j % cols * w, j // cols * h
            tile = rgb.crop((x, y, x+w, y+h))
            pixels.update(tile.tobytes())
            buf = io.BytesIO()
            tile.save(buf, "WEBP", lossless=True, method=5)
            files[f"{lid}/{k:05}.webp"] = buf.getvalue()
    print(f"{lid} {vid} {len(rows)} cues, {slots} slots", flush=True)
    return dict(id=lid, video_id=vid, position=pos, url=WATCH+vid, captions_url=CAPTIONS.format(vid),
                duration=duration, interval=interval, published_slots=count, slots=slots,
                captions=len(rows), clipped=clipped, captions_sha256=hashlib.sha256(files[f"{lid}.json"]).hexdigest(),
                sheets_sha256=sheets.hexdigest(), rgb_sha256=pixels.hexdigest())


def manifest(sources):
    return [dict(id=r["id"], video_id=r["video_id"], duration=r["duration"], interval=r["interval"],
                 captions=r["id"] + ".json", frames=r["id"]) for r in sources["lectures"]]


def fetch():
    verify_playlist()
    files = {}
    rows = [collect(f"gp-a{i}", pos, vid, files) for i, (pos, vid) in enumerate(VIDEOS, 1)]
    sources = dict(**ORIGIN, lectures=rows)
    if SOURCES.exists():
        require(sources == json.loads(SOURCES.read_bytes()), "public inputs changed, cache untouched")
    files["manifest.json"] = encode(manifest(sources))
    require(sum(math.ceil(len(b) / 4096) * 4096 for b in files.values()) < LIMIT, "cache too large")
    for name, data in files.items():
        path = LOCAL / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if not SOURCES.exists():
        SOURCES.write_bytes(encode(sources))


def check():
    sources = json.loads(SOURCES.read_bytes())
    require(all(sources[k] == v for k, v in ORIGIN.items()), "wrong source metadata")
    rows = sources["lectures"]
    require([(r["position"], r["video_id"]) for r in rows] == VIDEOS, "wrong video list")
    require(json.loads((LOCAL / "manifest.json").read_bytes()) == manifest(sources), "wrong manifest")
    for i, r in enumerate(rows, 1):
        lid, vid = f"gp-a{i}", r["video_id"]
        require(r["id"] == lid and r["url"] == WATCH+vid and r["captions_url"] == CAPTIONS.format(vid),
                f"{lid}: identity")
        duration, step = r["duration"], r["interval"]
        require(420 <= duration <= 900 and step == 5, f"{lid}: timing")
        data = (LOCAL / (lid + ".json")).read_bytes()
        cues = json.loads(data)
        require(hashlib.sha256(data).hexdigest() == r["captions_sha256"] and len(cues) == r["captions"]
                and cues == sorted(cues, key=lambda c: (c["start"], c["end"])) and cues
                and all(c["text"].strip() and 0 <= c["start"] < c["end"] <= duration for c in cues)
                and any(re.search(r"[\u0900-\u097f]", c["text"]) for c in cues), f"{lid}: captions")
        names = [f"{k:05}.webp" for k in range(math.ceil(duration / step))]
        require(len(names) == r["slots"] <= r["published_slots"]
                and sorted(p.name for p in (LOCAL / lid).iterdir()) == names, f"{lid}: slot list")
        pixels = hashlib.sha256()
        for name in names:
            with Image.open(LOCAL / lid / name) as tile:
                require(tile.format == "WEBP" and not tile.is_animated and tile.size == (320, 180),
                        f"{lid}/{name}: bad tile")
                pixels.update(tile.convert("RGB").tobytes())
        require(pixels.hexdigest() == r["rgb_sha256"], f"{lid}: pixels changed")
        print(f"{lid} {vid} {duration:g}s, {len(cues)} captions, {len(names)} verified tiles")
    size = sum(p.stat().st_size for p in LOCAL.rglob("*") if p.is_file())
    require(size < LIMIT, "cache over budget")
    print(f"{len(rows)} lectures, {sum(r['captions'] for r in rows)} captions, "
          f"{sum(r['slots'] for r in rows)} tiles, {size} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="fetch the pinned public inputs")
    args = parser.parse_args()
    old = {r["video_id"] for r in lessons().values()}
    ids = {vid for _, vid in VIDEOS}
    require(len(ids) == 6 and not ids & old, "repeated or previously used video")
    if args.fetch:
        fetch()
    check()
