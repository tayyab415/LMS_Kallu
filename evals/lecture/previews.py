"""Complete public storyboard previews for the 30 lectures.

timelines.py has full storyboards for 12 lectures. For the other 18 the
earlier fetchers kept only sheets or tiles near annotated sections. This
module fills them in with every public low-res storyboard sheet of the
video, and falls back to the unmodified timelines.frames for the 12 that
were already complete.

Import and reads are local only: no network, no subprocess. The network is
used only by `python -m evals.lecture.previews --fetch`.

    frames(lesson_id)   -> iterator of (slot_start_seconds, PIL.Image RGB), ascending
    interval(lesson_id) -> seconds per slot; a tile covers [start, min(start + interval, duration))
    complete(lesson_id) -> True when every slot of the whole recording has a tile
    report()            -> one dict per lecture: source, slots, gaps, checks

Run `python -m evals.lecture.previews` for the table and checks. See PREVIEWS.md.

From the registries it uses only what timelines.lessons() exposes (id,
duration, video id). It reads no titles, chapters, section labels, queries
or contents. Earlier caches are opened read-only.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image

from evals.lecture.timelines import coverage, frames as _cached_frames, lessons

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / ".local"
STORE = LOCAL / "lecture" / "previews"
LIMIT = 45_000_000          # hard cap on new bytes written under STORE
SHEET_MAX = 2_000_000       # refuse any single preview sheet larger than this
COMPLETE = "complete"       # timelines.coverage() selection for full storyboards

# Earlier caches that hold storyboard sheets of the 18 lectures (read-only).
EARLIER = {"workshop": LOCAL / "workshop-source", "secondpass": LOCAL / "secondpass/cache"}
EARLIER_TILES = LOCAL / "teachers/frames"


class PreviewError(RuntimeError):
    pass


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- local reads

@lru_cache(maxsize=1)
def _coverage():
    return {r["lesson"]: r for r in coverage()}


def _cached_complete(lesson_id):
    """timelines already holds every slot of the recording."""
    r = _coverage()[lesson_id]
    return (r["selection"] == COMPLETE and r["frames"] == r["expected_frames"]
            and r["expected_frames"] * r["interval"] >= r["duration"])


@lru_cache(maxsize=None)
def _board(lesson_id):
    """The stored board of a filled-in lecture, or None. Checks identity and layout."""
    path = STORE / lesson_id / "board.json"
    if not path.exists():
        return None
    b = _load(path)
    info = lessons()[lesson_id]
    if b["lesson"] != lesson_id or b["video_id"] != info["video_id"]:
        raise PreviewError(f"{path}: board is for {b['lesson']}/{b['video_id']}")
    per = b["columns"] * b["rows"]
    if [s["index"] for s in b["sheets"]] != list(range(len(b["sheets"]))) \
            or len(b["sheets"]) != math.ceil(b["count"] / per):
        raise PreviewError(f"{lesson_id}: sheet list is not 0..{math.ceil(b['count'] / per) - 1}")
    return b


def _sheet_bytes(lesson_id, sheet):
    """Read one sheet file and check its recorded size and sha256."""
    path = ROOT / sheet["file"]
    data = path.read_bytes()
    if len(data) != sheet["bytes"] or _sha(data) != sheet["sha256"]:
        raise PreviewError(f"{lesson_id}: checksum mismatch {sheet['file']}")
    return data


def _sheet_slots(b, sheet, im):
    """Slots held by one sheet, as (slot index, x, y). The last sheet may have fewer
    rows or, with one row, fewer columns; padding cells past `count` are skipped."""
    per = b["columns"] * b["rows"]
    first = sheet["index"] * per
    n = min(per, b["count"] - first)
    rows = math.ceil(n / b["columns"])
    cols = b["columns"] if rows > 1 else n
    if im.width != cols * b["width"] or im.height != rows * b["height"]:
        raise PreviewError(f"Unexpected sheet layout {sheet['file']} {im.size}, "
                           f"expected {cols * b['width']}x{rows * b['height']}")
    return [(first + o, (o % b["columns"]) * b["width"], (o // b["columns"]) * b["height"])
            for o in range(n)]


def _board_frames(lesson_id, b):
    duration = lessons()[lesson_id]["duration"]
    step = b["interval_ms"] / 1000
    expect = 0
    for sheet in b["sheets"]:
        with Image.open(io.BytesIO(_sheet_bytes(lesson_id, sheet))) as im:
            slots = _sheet_slots(b, sheet, im)
            rgb = im.convert("RGB")
        for k, x, y in slots:
            if k != expect:
                raise PreviewError(f"{lesson_id}: slot {expect} missing or duplicated")
            expect += 1
            at = k * step
            if at >= duration:
                return
            yield at, rgb.crop((x, y, x + b["width"], y + b["height"]))


def source(lesson_id):
    """'cached-complete', 'previews' or 'cached-partial'."""
    if _cached_complete(lesson_id):
        return "cached-complete"
    return "previews" if _board(lesson_id) else "cached-partial"


def interval(lesson_id):
    """Seconds per storyboard slot. Slot k covers [k * interval, (k + 1) * interval),
    cut at the lecture duration."""
    b = None if _cached_complete(lesson_id) else _board(lesson_id)
    return b["interval_ms"] / 1000 if b else float(_coverage()[lesson_id]["interval"])


def complete(lesson_id):
    """True when the tiles cover the whole recording: one per slot from 0 to the end."""
    if _cached_complete(lesson_id):
        return True
    b = _board(lesson_id)
    if not b:
        return False
    duration = lessons()[lesson_id]["duration"]
    return b["count"] * b["interval_ms"] / 1000 >= duration and not b.get("gaps")


def frames(lesson_id):
    """Yield (slot_start_seconds, RGB tile) ascending. Full storyboard where we have it;
    otherwise only what the earlier caches hold (complete() is then False)."""
    if source(lesson_id) == "previews":
        yield from _board_frames(lesson_id, _board(lesson_id))
    else:
        yield from _cached_frames(lesson_id)


def report():
    """One row per lecture with slot counts, gaps and the comparison to earlier tiles."""
    out = []
    for lid, info in lessons().items():
        step, dur = interval(lid), info["duration"]
        times = [at for at, _ in frames(lid)]
        slots = math.ceil(dur / step)
        ks = [round(t / step) for t in times]
        b = _board(lid)
        out.append(dict(
            lesson=lid, course=info["course"], video_id=info["video_id"], duration=dur,
            source=source(lid), complete=complete(lid), interval=step, tiles=len(times), slots=slots,
            missing=sorted(set(range(slots)) - set(ks)), duplicated=len(ks) - len(set(ks)),
            last_slot_end=min((ks[-1] + 1) * step, dur) if ks else None,
            sheets=len(b["sheets"]) if b else None,
            new_sheets=sum(s["origin"] == "fetched" for s in b["sheets"]) if b else None,
            reused_sheets=sum(s["origin"] == "earlier-cache" for s in b["sheets"]) if b else None,
            compare=b.get("compare") if b else None,
        ))
    return out


def check():
    """Problems across all 30 lectures (empty list if fine)."""
    problems = []
    for r in report():
        lid = r["lesson"]
        if r["duplicated"]:
            problems.append(f"{lid}: {r['duplicated']} duplicated slots")
        if r["complete"] and r["missing"]:
            problems.append(f"{lid}: marked complete but slots {r['missing'][:5]} missing")
        if r["complete"] and r["last_slot_end"] != r["duration"]:
            problems.append(f"{lid}: complete but last slot ends at {r['last_slot_end']}")
        if not r["complete"] and not r["missing"]:
            problems.append(f"{lid}: no missing slots but not complete")
    for path in sorted(STORE.glob("*/spec.json")):
        s = _load(path)
        if not s["matches_timelines"]:
            problems.append(f"{s['lesson']}: published interval {s['interval_ms']} ms differs from timelines")
    return problems


def _table(rows):
    lines = ["| Lesson | Course | Duration s | Interval s | Tiles / slots | Complete | Source | Sheets new / reused | Earlier tiles compared | MAD same slot | MAD next slot |",
             "|---|---|---:|---:|---:|---|---|---|---:|---:|---:|"]
    for r in rows:
        c = r["compare"] or {}
        sheets = f'{r["new_sheets"]} / {r["reused_sheets"]}' if r["sheets"] is not None else "-"
        mad = lambda k: f"{c[k]:.2f}" if c.get(k) is not None else "-"
        lines.append(f'| {r["lesson"]} | {r["course"]} | {r["duration"]:.0f} | {r["interval"]:g} '
                     f'| {r["tiles"]} / {r["slots"]} | {"yes" if r["complete"] else "**no**"} | {r["source"]} '
                     f'| {sheets} | {c.get("tiles", "-")} | {mad("mad_same")} | {mad("mad_neighbour")} |')
    return "\n".join(lines)


# ---------------------------------------------------------------- fetch (explicit only)

WATCH = "https://www.youtube.com/watch?v="


def _get(url, cap):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read(cap + 1)
    if len(data) > cap:
        raise PreviewError(f"Response over {cap} bytes: {url[:60]}")
    return data


def _ytdlp(vid):
    """Public metadata only: --skip-download, no cookies, no config, no cache."""
    import subprocess
    out = subprocess.run(["yt-dlp", "--ignore-config", "--no-update", "--no-cache-dir", "--no-playlist",
                          "--skip-download", "--no-warnings", "-J", WATCH + vid],
                         capture_output=True, check=True, timeout=120).stdout
    return json.loads(out)


def _spec(vid):
    """Storyboard levels from the public watch page: [w, h, count, cols, rows, interval_ms]."""
    import re
    html = _get(WATCH + vid, 4_000_000).decode("utf-8", errors="replace")
    m = re.search(r"ytInitialPlayerResponse\s*=\s*", html)
    if not m:
        raise PreviewError(f"{vid}: no public player metadata")
    player = json.JSONDecoder().raw_decode(html[m.end():])[0]
    if player["videoDetails"]["videoId"] != vid:
        raise PreviewError(f"{vid}: player identity changed")
    spec = player["storyboards"]["playerStoryboardSpecRenderer"]["spec"]
    return [list(map(int, level.split("#")[:6])) for level in spec.split("|")[1:]]


def _board_from(vid, duration):
    d = _ytdlp(vid)
    if d["id"] != vid or d.get("availability") != "public":
        raise PreviewError(f"{vid}: not a public video")
    if abs(d["duration"] - duration) > 2:
        raise PreviewError(f"{vid}: duration {d['duration']} vs registry {duration}")
    sbs = [f for f in d["formats"] if str(f.get("format_id", "")).startswith("sb") and f.get("fragments")]
    sb = max(sbs, key=lambda f: f["width"])  # the earlier fetchers' rule
    level = [lv for lv in _spec(vid) if lv[:2] == [sb["width"], sb["height"]]]
    if len(level) != 1:
        raise PreviewError(f"{vid}: no unique published level {sb['width']}x{sb['height']}")
    w, h, count, cols, rows, interval_ms = level[0]
    if [cols, rows] != [sb["columns"], sb["rows"]] or interval_ms <= 0:
        raise PreviewError(f"{vid}: published grid or interval disagrees with metadata")
    if len(sb["fragments"]) != math.ceil(count / (cols * rows)):
        raise PreviewError(f"{vid}: {len(sb['fragments'])} sheets for {count} tiles")
    return dict(video_id=vid, yt_duration=d["duration"], format_id=sb["format_id"], width=w, height=h,
                columns=cols, rows=rows, count=count, interval_ms=interval_ms,
                interval_source="watch-page playerStoryboardSpecRenderer"), sb["fragments"]


def _earlier_folder(lesson_id):
    """The earlier sprite folder of a workshop/secondpass lecture, or None."""
    info = lessons()[lesson_id]
    base = EARLIER.get(info["family"])
    if not base:
        return None
    for line in (base / info["course"] / "playlist.txt").read_text(encoding="utf-8").splitlines():
        pos, _, vid = line.strip().partition("|")
        if vid == info["video_id"]:
            return base / info["course"] / str(int(pos))
    return None


def _earlier_tiles(lesson_id, b, folder):
    """{slot: RGB tile} from the earlier caches, at slot = round(time / interval)."""
    vid, step = b["video_id"], b["interval_ms"] / 1000
    out = {}
    if folder is not None:
        for at, tile in _cached_frames(lesson_id):
            out[round(at / step)] = tile
    else:  # teachers/gp single tiles
        for r in _load(EARLIER_TILES / "gp.json"):
            if r["video"] == vid:
                with Image.open(EARLIER_TILES / r["tile"]) as im:
                    out[round(r["approx_seconds"] / step)] = im.convert("RGB")
    return out


def _mad(a, b):
    from PIL import ImageChops, ImageStat
    if a.size != b.size:
        a = a.resize(b.size, Image.BILINEAR)
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


def _fetch_one(lesson_id, budget):
    info = lessons()[lesson_id]
    out = STORE / lesson_id
    if (out / "board.json").exists():
        return 0
    b, fragments = _board_from(info["video_id"], info["duration"])
    folder = _earlier_folder(lesson_id)
    earlier = {}
    if folder is not None:
        c = _load(folder / "cadence.json")
        same = [c[k] for k in ("width", "height", "columns", "rows", "count", "interval_ms")] == \
               [b[k] for k in ("width", "height", "columns", "rows", "count", "interval_ms")]
        if same and c["video_id"] == b["video_id"]:
            earlier = {int(p.stem[1:]): p for p in folder.glob("M*.sprite")}
    written, sheets = 0, []
    pending = []
    for i, frag in enumerate(fragments):
        from urllib.parse import urlsplit
        parts = urlsplit(frag["url"])
        if parts.scheme != "https" or not (parts.hostname or "").endswith(".ytimg.com") \
                or f"/M{i}." not in parts.path:
            raise PreviewError(f"{lesson_id}: unexpected preview address for sheet {i}")
        data = _get(frag["url"], SHEET_MAX)
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in {"JPEG", "WEBP"} or getattr(im, "is_animated", False):
                raise PreviewError(f"{lesson_id}: sheet {i} is not a static image")
            _sheet_slots(b, {"index": i, "file": f"sheet {i}"}, im)
            ext = ".jpg" if im.format == "JPEG" else ".webp"
        old = earlier.get(i)
        if old is not None and old.read_bytes() == data:  # identical bytes: reuse in place
            sheets.append(dict(index=i, file=str(old.relative_to(ROOT)), bytes=len(data), sha256=_sha(data),
                               origin="earlier-cache"))
            continue
        name = f"M{i}{ext}"
        sheets.append(dict(index=i, file=str((out / name).relative_to(ROOT)), bytes=len(data),
                           sha256=_sha(data), origin="fetched",
                           earlier_differs=old is not None))
        pending.append((name, data))
    total = sum(len(d) for _, d in pending)
    if total > budget:
        raise PreviewError(f"{lesson_id}: {total} bytes would pass the {LIMIT}-byte cap")
    out.mkdir(parents=True, exist_ok=True)
    for name, data in pending:
        p = out / name
        if p.exists() and p.read_bytes() != data:
            raise PreviewError(f"{p}: exists with other bytes; not overwriting")
        p.write_bytes(data)
        written += len(data)
    b.update(lesson=lesson_id, duration=info["duration"], sheets=sheets,
             gaps=[] if b["count"] * b["interval_ms"] / 1000 >= info["duration"]
             else [f"count {b['count']} x {b['interval_ms']} ms < {info['duration']} s"])
    # Compare each earlier tile with the new tile at the same slot and at the next slot.
    old = _earlier_tiles(lesson_id, b, folder)
    same, nxt, worst = [], [], (-1.0, None)
    new = dict((round(at / (b["interval_ms"] / 1000)), t) for at, t in _board_frames(lesson_id, b))
    for k, tile in old.items():
        if k in new:
            m = _mad(tile, new[k])
            same.append(m)
            worst = (m, k) if m > worst[0] else worst
        if k + 1 in new:
            nxt.append(_mad(tile, new[k + 1]))
    b["compare"] = dict(
        tiles=len(same), earlier_size=f"{next(iter(old.values())).width}x{next(iter(old.values())).height}" if old else None,
        mad_same=round(sum(same) / len(same), 2) if same else None,
        mad_neighbour=round(sum(nxt) / len(nxt), 2) if nxt else None,
        max_same=round(worst[0], 2), max_same_slot=worst[1],
        earlier_missing_in_new=sorted(set(old) - set(new)))
    data = (json.dumps(b, indent=1) + "\n").encode()
    (out / "board.json").write_bytes(data)
    _board.cache_clear()
    return written + len(data)


def _spec_one(lesson_id):
    """For the 12 complete lectures: record the published interval and compare."""
    info = lessons()[lesson_id]
    path = STORE / lesson_id / "spec.json"
    if path.exists():
        return 0
    b, _ = _board_from(info["video_id"], info["duration"])
    b.update(lesson=lesson_id, timelines_interval=interval(lesson_id),
             matches_timelines=b["interval_ms"] / 1000 == interval(lesson_id))
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(b, indent=1) + "\n").encode()
    path.write_bytes(data)
    return len(data)


def fetch(only=None):
    used = sum(p.stat().st_size for p in STORE.rglob("*") if p.is_file()) if STORE.exists() else 0
    for lid in lessons():
        if only and lid not in only:
            continue
        try:
            n = _spec_one(lid) if _cached_complete(lid) else _fetch_one(lid, LIMIT - used)
        except Exception as err:  # keep going; the lecture stays incomplete
            print(f"{lid}: FAILED {type(err).__name__}: {err}", flush=True)
            continue
        used += n
        print(f"{lid}: {source(lid)} +{n} bytes (total {used})", flush=True)


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fetch", action="store_true", help="fetch public preview sheets (network)")
    p.add_argument("--only", nargs="*", help="lesson ids to fetch")
    a = p.parse_args(argv)
    if a.fetch:
        fetch(set(a.only or []))
    rows = report()
    print(_table(rows))
    done = [r for r in rows if r["complete"]]
    print(f"\n{len(done)} of {len(rows)} complete "
          f"(gp {sum(r['course'] == 'gp' for r in done)}/15, threeblue {sum(r['course'] == 'threeblue' for r in done)}/15); "
          f"{sum(r['tiles'] for r in rows)} tiles")
    for r in rows:
        if not r["complete"]:
            print(f"INCOMPLETE {r['lesson']}: {len(r['missing'])} of {r['slots']} slots missing")
    problems = check()
    print("checks:", "ok" if not problems else "\n".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
