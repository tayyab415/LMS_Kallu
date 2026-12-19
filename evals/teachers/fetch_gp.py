"""Fetch public metadata and captions for the GP Laplace test module.

Private developer tool. Writes only to .local/teachers/gp/ (git-ignored).
No media download, no cookies, no login, no proxy, no model calls.

    python3 -I evals/teachers/fetch_gp.py            # lessons 1-6
    python3 -I evals/teachers/fetch_gp.py 1 2 7      # chosen playlist positions

For each video it saves:
  meta/<id>.json        yt-dlp -J metadata (title, duration, chapters, description)
  captions/<id>.json    YouTube's auto-generated Hindi captions, as timed snippets
  captions/<id>.txt     the same, one "[mm:ss] text" line per snippet, for reading
"""
import json
import pathlib
import subprocess
import sys

PLAYLIST = "PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG"  # "Laplace Transform 2.O", Dr.Gajendra Purohit
ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / ".local" / "teachers" / "gp"


def playlist():
    out = subprocess.run(
        ["yt-dlp", "--no-update", "--flat-playlist", "--print", "%(playlist_index)s|%(id)s",
         f"https://www.youtube.com/playlist?list={PLAYLIST}"],
        capture_output=True, text=True, check=True).stdout
    return [line.split("|") for line in out.split() if "|" in line]


def meta(vid):
    out = subprocess.run(
        ["yt-dlp", "--no-update", "--skip-download", "-J", f"https://www.youtube.com/watch?v={vid}"],
        capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    keep = {k: d.get(k) for k in (
        "id", "title", "channel", "channel_id", "uploader_id", "upload_date", "duration",
        "language", "description", "chapters", "webpage_url")}
    keep["has_hi_auto"] = "hi" in (d.get("automatic_captions") or {})
    keep["manual_subs"] = sorted((d.get("subtitles") or {}).keys())
    return keep


def captions(vid):
    from youtube_transcript_api import YouTubeTranscriptApi
    api = YouTubeTranscriptApi()
    t = api.fetch(vid, languages=["hi", "en"])
    rows = [{"start": s.start, "duration": s.duration, "text": s.text} for s in t.snippets]
    return {"language_code": t.language_code, "is_generated": t.is_generated, "snippets": rows}


def main():
    wanted = {int(a) for a in sys.argv[1:]} or set(range(1, 7))
    (OUT / "meta").mkdir(parents=True, exist_ok=True)
    (OUT / "captions").mkdir(parents=True, exist_ok=True)
    for idx, vid in playlist():
        if int(idx) not in wanted:
            continue
        m = meta(vid)
        m["playlist_index"] = int(idx)
        (OUT / "meta" / f"{vid}.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
        try:
            c = captions(vid)
        except Exception as e:  # report and continue; never fall back to a proxy
            print(f"{idx} {vid} captions FAILED: {type(e).__name__}: {str(e)[:200]}")
            continue
        (OUT / "captions" / f"{vid}.json").write_text(json.dumps(c, ensure_ascii=False))
        lines = [f"[{int(s['start'])//60:02d}:{int(s['start'])%60:02d}] {s['text']}" for s in c["snippets"]]
        (OUT / "captions" / f"{vid}.txt").write_text("\n".join(lines))
        print(f"{idx} {vid} {m['duration']}s chapters={len(m['chapters'] or [])} "
              f"captions={c['language_code']} generated={c['is_generated']} n={len(lines)}")


if __name__ == "__main__":
    main()
