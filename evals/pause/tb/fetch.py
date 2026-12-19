"""Verify the six local timelines offline. Only --fetch makes public GETs."""

import argparse
import gzip
import hashlib
import io
import json
import math
import re
import urllib.request
from pathlib import Path

from evals.lecture.timelines import lessons

HERE = Path(__file__).resolve().parent
LOCAL = HERE.parents[2] / ".local"
CACHE = LOCAL / "pause/tb"
PLAYLIST = "PLZHQObOWTQDPSKntUcMArGheySM4gL7wS"
CHANNEL = "UCYO_jab_esuFRV4b17AJtAw"
WATCH = "https://www.youtube.com/watch?v="
COMMIT = "9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9"
CONTENTS = "https://api.github.com/repos/3b1b/captions/contents/"
LIMIT = 6_000_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def previous(meta):
    ids = [v["video_id"] for v in lessons().values()]
    require(len(ids) == 30, "Expected 30 earlier lessons")
    for group in ("gp", "tb"):
        path = LOCAL / "moments" / group / "manifest.json"
        saved = meta["excluded_moments"][group]
        require(len(saved) == 6, f"Expected six previous {group} videos")
        if path.exists():
            live = [v["video_id"] for v in json.loads(path.read_bytes())]
            require(sorted(live) == saved, f"Earlier {group} manifest changed")
        ids.extend(saved)
    digest = sha(("\n".join(sorted(ids)) + "\n").encode())
    require(len(set(ids)) == 42 and digest == meta["excluded_sha256"], "Earlier IDs changed")
    return set(ids)


def manifest(meta):
    require(meta["playlist_url"] == "https://www.youtube.com/playlist?list=" + PLAYLIST
            and meta["channel_id"] == CHANNEL and meta["commit"] == COMMIT, "Wrong sources")
    videos = meta["videos"]
    ids = {v["video_id"] for v in videos}
    require(len(videos) == len(ids) == 6 and ids.isdisjoint(previous(meta)), "Video set mismatch")
    rows = []
    for i, v in enumerate(videos, 1):
        name, vid, duration = f"tb-b{i}", v["video_id"], v["duration"]
        require(v["id"] == name and re.fullmatch(r"[a-zA-Z0-9_-]{11}", vid)
                and v["watch_url"] == WATCH + vid and type(duration) is int
                and 600 <= duration <= 1200, f"{name} invalid recording")
        require(re.fullmatch(r"20[0-9]{2}/[a-z0-9-]+", v["directory"]), f"{name} invalid path")
        prefix = CONTENTS + v["directory"] + "/"
        require(v["identity_url"] == prefix + "video_url.txt?ref=" + COMMIT
                and v["captions_url"] == prefix + "english/sentence_timings.json?ref=" + COMMIT,
                f"{name} unpinned caption source")
        rows.append(dict(id=name, video_id=vid, duration=duration, captions=name + ".json"))
    require(sha(encode(rows)) == meta["manifest_sha256"], "Manifest pin mismatch")
    return rows


def valid_interval(start, end, text):
    return (all(type(t) in (int, float) and math.isfinite(t) for t in (start, end))
            and start < end and isinstance(text, str) and bool(text.strip()))


def normalize(raw, duration):
    source = json.loads(raw)
    require(isinstance(source, list) and source, "Empty or invalid timeline")
    cues = []
    left = right = 0
    for i, triple in enumerate(source, 1):
        require(isinstance(triple, list) and len(triple) == 3, f"Invalid cue {i}")
        text, start, end = triple
        require(valid_interval(start, end, text), f"Invalid cue {i}")
        left += start < 0
        right += end > duration
        start, end = max(start, 0), min(end, duration)
        require(start < end, f"Cue {i} falls outside the recording")
        cues.append(dict(start=start, end=end, text=text.strip()))
    cues.sort(key=lambda c: (c["start"], c["end"]))
    data = encode(cues)
    return data, dict(cues=len(cues), clipped_start=left, clipped_end=right,
                      captions_sha256=sha(raw), normalized_sha256=sha(data))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected redirect from public source")


class Public:
    """Bound both transfer size and decoded input. No cookies or credentials."""

    def __init__(self):
        self.remaining = LIMIT - 1
        self.opener = urllib.request.build_opener(NoRedirect)

    def get(self, url):
        headers = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"}
        if url.startswith(CONTENTS):
            headers["Accept"] = "application/vnd.github.raw+json"
        req = urllib.request.Request(url, headers=headers)
        with self.opener.open(req, timeout=30) as response:
            data = response.read(self.remaining + 1)
            self.remaining -= len(data)
            require(self.remaining >= 0, "Download limit exceeded")
            if response.headers.get("Content-Encoding") == "gzip":
                with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                    data = stream.read(LIMIT)
        require(len(data) < LIMIT, "Oversize public input")
        return data

    def page(self, url, variable):
        html = self.get(url).decode()
        match = re.search(variable + r"\s*=\s*", html)
        require(match, f"Missing {variable} on public page")
        return json.JSONDecoder().raw_decode(html, match.end())[0]


def check_playlist(client, meta):
    data = client.page(meta["playlist_url"], "ytInitialData")
    primary, secondary = data["sidebar"]["playlistSidebarRenderer"]["items"][:2]
    owner = secondary["playlistSidebarSecondaryInfoRenderer"]["videoOwner"]["videoOwnerRenderer"]
    target = primary["playlistSidebarPrimaryInfoRenderer"]["navigationEndpoint"]["watchEndpoint"]
    owner_id = owner["navigationEndpoint"]["browseEndpoint"]["browseId"]
    require(target["playlistId"] == PLAYLIST and owner_id == CHANNEL
            and data["microformat"]["microformatDataRenderer"]["unlisted"] is False,
            "Unexpected playlist or owner")
    tabs = data["contents"]["twoColumnBrowseResultsRenderer"]["tabs"]
    sections = tabs[0]["tabRenderer"]["content"]["sectionListRenderer"]["contents"]
    items = sections[0]["itemSectionRenderer"]["contents"]
    for v in meta["videos"]:
        item = items[v["position"] - 1]["lockupViewModel"]
        require(item["contentId"] == v["video_id"], f"{v['id']} changed position")


def check_video(client, v):
    player = client.page(v["watch_url"], "ytInitialPlayerResponse")
    details = player["videoDetails"]
    require(player["playabilityStatus"]["status"] == "OK" and details["channelId"] == CHANNEL
            and details["videoId"] == v["video_id"] and int(details["lengthSeconds"]) == v["duration"]
            and details["isPrivate"] is False and details["isLiveContent"] is False
            and player["microformat"]["playerMicroformatRenderer"]["isUnlisted"] is False,
            f"{v['id']} changed recording, duration or availability")


def captions(client, v):
    link = client.get(v["identity_url"])
    require(link.decode().strip() in ("https://youtu.be/" + v["video_id"], v["watch_url"]),
            f"{v['id']} mismatched caption directory")
    data, stats = normalize(client.get(v["captions_url"]), v["duration"])
    return data, dict(identity_sha256=sha(link), **stats)


def fetch(meta, rows):
    client = Public()
    check_playlist(client, meta)
    pending = {}
    for v, row in zip(meta["videos"], rows):
        check_video(client, v)
        data, stats = captions(client, v)
        for key, value in stats.items():
            require(v[key] == value, f"{v['id']} changed {key}")
        pending[CACHE / row["captions"]] = data
    pending[CACHE / "manifest.json"] = encode(rows)
    require(sum(map(len, pending.values())) < LIMIT, "Cache too large")
    for path, data in pending.items():
        require(not path.exists() or path.read_bytes() == data, f"Preserving changed file {path}")
    CACHE.mkdir(parents=True, exist_ok=True)
    for path, data in pending.items():
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)


def verify(meta, rows):
    manifest_bytes = (CACHE / "manifest.json").read_bytes()
    require(manifest_bytes == encode(rows), "Local manifest changed")
    size, count, seconds, covered = len(manifest_bytes), 0, 0, 0
    for v, row in zip(meta["videos"], rows):
        data = (CACHE / row["captions"]).read_bytes()
        require(sha(data) == v["normalized_sha256"], f"{row['id']} caption hash mismatch")
        cues = json.loads(data)
        require(isinstance(cues, list) and 0 < len(cues) == v["cues"], "Wrong cue count")
        last, edge, span = (0, 0), 0, 0
        for cue in cues:
            require(set(cue) == {"start", "end", "text"}, "Unexpected cue fields")
            start, end = cue["start"], cue["end"]
            require(valid_interval(start, end, cue["text"]) and last <= (start, end)
                    and 0 <= start < end <= row["duration"], "Invalid or unsorted local cue")
            last = start, end
            span += max(0, end - max(start, edge))
            edge = max(edge, end)
        size += len(data)
        count += len(cues)
        seconds += row["duration"]
        covered += span
        print(row["id"], row["video_id"], f"{len(cues)} cues, {span:.2f}/{row['duration']} s",
              f"covered, clipped starts/ends {v['clipped_start']}/{v['clipped_end']}")
    require(size < LIMIT, "Cache too large")
    print(f"Verified {len(rows)} videos, {count} cues, {covered:.2f}/{seconds} s covered, {size:,} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--fetch", action="store_true", help="check public sources and fill missing files")
    args = parser.parse_args()
    metadata = json.loads((HERE / "sources.json").read_bytes())
    records = manifest(metadata)
    if args.fetch:
        fetch(metadata, records)
    verify(metadata, records)
