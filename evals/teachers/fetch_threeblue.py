#!/usr/bin/env python3
"""Fetch public evidence for evals/teachers/threeblue.json into .local/ (gitignored).

Private developer test set. Stdlib only, no keys, no login, no cookies.

What it fetches:
  1. 3b1b/captions (official GitHub repo): for each of the six Essence of Linear
     Algebra folders, video_url.txt plus english/sentence_timings.json and
     english/captions.srt, pinned to the commit SHA of `main` at fetch time.
  2. Optional (--yt): public YouTube metadata via the yt-dlp CLI, if installed
     (`--skip-download --dump-json`, no media).

Output: .local/teachers/threeblue/ (about 0.2 MB of captions; metadata JSON
about 0.8 MB per video). Full transcripts stay there and out of git.

Usage: python3 -I evals/teachers/fetch_threeblue.py [--yt]
"""
import json
import pathlib
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / ".local" / "teachers" / "threeblue"
REPO = "3b1b/captions"
PLAYLIST = "https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab"
LESSONS = [  # (lesson id, captions folder, YouTube id)
    ("threeblue-01", "2016/vectors", "fNk_zzaMoSs"),
    ("threeblue-02", "2016/span", "k7RM-ot2NWY"),
    ("threeblue-03", "2016/linear-transformations", "kYB8IZa5AuE"),
    ("threeblue-04", "2016/matrix-multiplication", "XkY2DOUCWMU"),
    ("threeblue-05", "2016/3d-transformations", "rHLEWRxRGiM"),
    ("threeblue-06", "2016/determinant", "Ip3X9LOh2dk"),
]
FILES = ["video_url.txt", "english/sentence_timings.json", "english/captions.srt"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "eval-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    head = json.loads(get(f"https://api.github.com/repos/{REPO}/commits/main"))
    sha = head["sha"]
    manifest = {"repo": REPO, "commit": sha, "commit_date": head["commit"]["committer"]["date"], "lessons": []}
    for lid, folder, vid in LESSONS:
        entry = {"id": lid, "folder": folder, "video_id": vid}
        for f in FILES:
            data = get(f"https://raw.githubusercontent.com/{REPO}/{sha}/{folder}/{f}")
            dest = OUT / lid / f.replace("/", "_")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            if f == "video_url.txt":
                entry["video_url"] = data.decode().strip()
                entry["id_matches"] = vid in entry["video_url"]
        manifest["lessons"].append(entry)
        print(lid, folder, entry["video_url"], "match" if entry["id_matches"] else "MISMATCH")
    if "--yt" in sys.argv:
        for lid, _, vid in LESSONS:
            raw = subprocess.run(["yt-dlp", "--skip-download", "--dump-json", "--no-warnings",
                                  f"https://www.youtube.com/watch?v={vid}"],
                                 capture_output=True, text=True, check=True).stdout
            d = json.loads(raw)
            slim = {k: d.get(k) for k in ("id", "title", "channel", "duration", "upload_date",
                                         "language", "availability", "chapters")}
            (OUT / lid / "yt_meta.json").write_text(json.dumps(slim, indent=1))
            print(lid, slim["duration"], slim["upload_date"], slim["title"])
    if "--frames" in sys.argv:
        # Public YouTube storyboard sprites (format sb0: 320x180 thumbnails in 3x3
        # sheets, about one frame per 5 s). These are real video frames at low
        # resolution; no video or audio is downloaded. Roughly 1-2 MB per video.
        for lid, _, vid in LESSONS:
            raw = subprocess.run(["yt-dlp", "--skip-download", "--dump-json", "--no-warnings",
                                  f"https://www.youtube.com/watch?v={vid}"],
                                 capture_output=True, text=True, check=True).stdout
            sb = next(f for f in json.loads(raw)["formats"] if f["format_id"] == "sb0")
            d = OUT / lid / "sb0"
            d.mkdir(parents=True, exist_ok=True)
            info = {"fps": sb["fps"], "cols": sb["columns"], "rows": sb["rows"],
                    "w": sb["width"], "h": sb["height"], "sheets": len(sb["fragments"])}
            for i, frag in enumerate(sb["fragments"]):
                (d / f"M{i}.jpg").write_bytes(get(frag["url"]))
            (d / "info.json").write_text(json.dumps(info))
            print(lid, "storyboard sheets", info["sheets"], "fps", round(info["fps"], 4))
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print("commit", sha)


if __name__ == "__main__":
    main()
