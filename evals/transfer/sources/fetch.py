"""Fetch public evidence for the sealed transfer sources into .local (git-ignored).

Private developer tool. No media download, no cookies, login, proxy, keys or model calls.
Raw captions, metadata and preview tiles stay in .local/transfer/source-cache/ only.

    python3 -I evals/transfer/sources/fetch.py            # captions + metadata
    python3 -I evals/transfer/sources/fetch.py --frames   # plus public storyboard tiles

Lessons: Dr Gajendra Purohit "Laplace Transform 2.O" playlist positions 7-9 and
3Blue1Brown "Essence of linear algebra" chapters 7-9 (the next three after the
prior twelve). Positions are checked against the live playlists at run time.
"""
import hashlib
import json
import pathlib
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUT = ROOT / ".local" / "transfer" / "source-cache"
GP_PLAYLIST = "PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG"
TB_PLAYLIST = "PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab"
GP = [(7, "MM3vi7mQ60U"), (8, "NKVvqQPCdv0"), (9, "KaRx67h5xzk")]
TB = [(7, "uQhTuRlWMxw", "2016/inverse-matrices"),
      (8, "v8VSDg_WQlA", "2016/nonsquare-matrices"),
      (9, "LyGKycYT2v0", "2016/dot-products")]
PRIOR = {"OA1OJrfpP20", "s2IuoytNhL4", "xAlWXV0nfvI", "Idzba9dV6Hc", "lWBQWk4NjLU", "I1svK4H6vrk",
         "fNk_zzaMoSs", "k7RM-ot2NWY", "kYB8IZa5AuE", "XkY2DOUCWMU", "rHLEWRxRGiM", "Ip3X9LOh2dk"}
REPO = "3b1b/captions"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "eval-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def flat(pl):
    out = subprocess.run(["yt-dlp", "--no-update", "--ignore-config", "--flat-playlist", "--print",
                          "%(playlist_index)s|%(id)s", f"https://www.youtube.com/playlist?list={pl}"],
                         capture_output=True, text=True, check=True).stdout
    return {int(a): b for a, b in (l.split("|") for l in out.split() if "|" in l)}


def ytmeta(vid):
    raw = subprocess.run(["yt-dlp", "--no-update", "--ignore-config", "--no-warnings", "--skip-download",
                          "-J", f"https://www.youtube.com/watch?v={vid}"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(raw)


def slim(d):
    keep = {k: d.get(k) for k in ("id", "title", "channel", "channel_id", "upload_date", "duration",
                                  "language", "availability", "description", "chapters", "webpage_url")}
    keep["auto_caption_langs"] = sorted(k for k in (d.get("automatic_captions") or {}) if len(k) <= 3)
    keep["manual_subs"] = sorted((d.get("subtitles") or {}).keys())
    return keep


def frames(d, dest):
    sbs = [f for f in d["formats"] if str(f.get("format_id", "")).startswith("sb") and f.get("fragments")]
    sb = max(sbs, key=lambda f: f["width"])
    dest.mkdir(parents=True, exist_ok=True)
    info = {"format": sb["format_id"], "fps": sb["fps"], "cols": sb["columns"], "rows": sb["rows"],
            "w": sb["width"], "h": sb["height"], "sheets": len(sb["fragments"]), "sha256": []}
    for i, frag in enumerate(sb["fragments"]):
        url = frag["url"]
        assert ".ytimg.com/" in url
        b = get(url)
        (dest / f"M{i}.jpg").write_bytes(b)
        info["sha256"].append(sha(b))
    (dest / "info.json").write_text(json.dumps(info, indent=1))
    return info


def main():
    want_frames = "--frames" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"gp": [], "threeblue": []}
    gpl, tbl = flat(GP_PLAYLIST), flat(TB_PLAYLIST)
    from youtube_transcript_api import YouTubeTranscriptApi
    api = YouTubeTranscriptApi()
    for pos, vid in GP:
        assert gpl[pos] == vid and vid not in PRIOR, (pos, vid)
        d = ytmeta(vid)
        base = OUT / "gp" / vid
        base.mkdir(parents=True, exist_ok=True)
        m = slim(d); m["playlist_index"] = pos
        (base / "meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
        t = api.fetch(vid, languages=["hi", "en"])
        cap = {"language_code": t.language_code, "is_generated": t.is_generated,
               "snippets": [{"start": s.start, "duration": s.duration, "text": s.text} for s in t.snippets]}
        cb = json.dumps(cap, ensure_ascii=False).encode()
        (base / "captions.json").write_bytes(cb)
        e = {"pos": pos, "video_id": vid, "duration": m["duration"], "chapters": len(m["chapters"] or []),
             "captions": cap["language_code"], "generated": cap["is_generated"], "snippets": len(cap["snippets"]),
             "captions_sha256": sha(cb)}
        if want_frames:
            e["frames"] = {k: v for k, v in frames(d, base / "sb").items() if k != "sha256"}
        manifest["gp"].append(e); print("gp", e)
    head = json.loads(get(f"https://api.github.com/repos/{REPO}/commits/main"))
    manifest["captions_repo"] = {"repo": REPO, "commit": head["sha"], "date": head["commit"]["committer"]["date"]}
    for pos, vid, folder in TB:
        assert tbl[pos] == vid and vid not in PRIOR, (pos, vid)
        base = OUT / "threeblue" / vid
        base.mkdir(parents=True, exist_ok=True)
        e = {"pos": pos, "video_id": vid, "folder": folder, "files": {}}
        for f in ("video_url.txt", "english/sentence_timings.json"):
            b = get(f"https://raw.githubusercontent.com/{REPO}/{head['sha']}/{folder}/{f}")
            (base / f.replace("/", "_")).write_bytes(b)
            e["files"][f] = sha(b)
            if f == "video_url.txt":
                e["id_matches"] = vid in b.decode()
        d = ytmeta(vid)
        m = slim(d); m["playlist_index"] = pos
        (base / "meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
        e["duration"] = m["duration"]; e["availability"] = m["availability"]
        if want_frames:
            e["frames"] = {k: v for k, v in frames(d, base / "sb").items() if k != "sha256"}
        manifest["threeblue"].append(e); print("tb", e)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
