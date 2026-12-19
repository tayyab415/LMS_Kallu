# Full storyboard previews for the 30 lectures

`previews.py` gives every lecture a tile for every storyboard slot, from the first second to the last. `timelines.py` had full storyboards for 12 lectures. The other 18 had only sheets or tiles near annotated sections. This module fills them in with every public low-res preview sheet of each video.

```python
from evals.lecture.previews import frames, interval, complete, report
frames("gpw-10")     # iterator of (slot_start_seconds, PIL.Image RGB), ascending
interval("gpw-10")   # 10.0: a tile covers [start, min(start + 10, duration))
complete("gpw-10")   # True: one tile per slot across the whole recording
report()             # one dict per lecture: source, slots, missing, comparison
```

- `python -m evals.lecture.previews` prints the table below and runs the checks. It is local only.
- `python -m evals.lecture.previews --fetch` reproduces the cache. It is the only path that uses the network. It skips lectures that already have a `board.json`. `--only gp-01 ...` limits it to some lectures.
- `python -m pytest tests/test_lecture_previews.py -q` runs 11 tests. They take about 20 s together with `test_timelines.py`, under 170 MB RAM.

## Result

| | GP | 3Blue1Brown | All |
|---|---:|---:|---:|
| Lectures | 15 | 15 | 30 |
| Complete before | 3 | 9 | 12 |
| Complete now | 15 | 15 | 30 |
| Tiles before / slots | 845 / 1,944 | 1,583 / 1,932 | 2,428 / 3,876 |
| Tiles now / slots | 1,944 / 1,944 | 1,932 / 1,932 | 3,876 / 3,876 |

No gaps. In all 30 lectures every slot from 0 to the end appears exactly once, and the last slot ends at the registry duration.

## What was fetched, and how

The same public sources the earlier fetchers used (`evals/transfer/sources/fetch.py`, `evals/secondpass/sources/fetch.py`, `evals/teachers/sample_frames.py`):

1. `yt-dlp -J --skip-download --ignore-config --no-cache-dir` for the video's public metadata. It checks the id, `availability == "public"` and duration within 2 s of the registry. It takes the widest storyboard format (`sb*`), which is the earlier fetchers' rule.
2. The public watch page's `playerStoryboardSpecRenderer` gives the published grid, tile count and interval in ms for that level. The grid must match yt-dlp's, and the sheet count must be `ceil(count / (cols * rows))`.
3. Each sheet is fetched from its `https://i.ytimg.com/sb/<id>/.../M<n>.*` address. The host must end in `.ytimg.com`, the path must name sheet `n`, the body must be under 2 MB, and the image must be static with the exact expected size.

No video or audio, cookies, login, tokens, proxies, keys or paid services. No titles, chapters or descriptions are stored. `board.json` holds only geometry, interval, checksums and the comparison.

Cache: `.local/lecture/previews/<lesson>/` (git-ignored).
- 18 `board.json` files for the filled-in lectures.
- 174 new sheets (`M<n>.webp`). YouTube serves WebP, and the earlier `.sprite` files are WebP too.
- 12 `spec.json` files: the published interval of each already-complete lecture, checked against timelines.

## Sizes

| | Files | Bytes |
|---|---:|---:|
| New sheets | 174 | 6,003,502 |
| JSON (boards and specs) | 30 | 68,671 |
| **New on disk** | **204** | **6,072,173 (5.8 MiB; cap 45,000,000)** |
| Earlier sheets reused in place | 78 | not copied |

Reuse rule: an earlier `.sprite` sheet is used in place only when its grid, tile size, count, interval and video id match the new board, and its bytes equal the live sheet's. All 78 earlier sprite sheets of the 12 workshop and secondpass lectures met it. `board.json` points to them by path and records their sha256. The 6 earlier GP lectures (gp-01..06) had only single PNG tiles, not sheets, so all their sheets are new.

## Sampling and slot times

- A storyboard sheet is a grid of tiles. Tile `k` is one frame YouTube took somewhere in the slot `[k * interval, (k + 1) * interval)`. The exact instant is not published. `frames` yields `k * interval`, the slot start, which is the convention `timelines.py` and the earlier fetchers used.
- The interval is the published `interval_ms`, not an estimate. Slot ends are therefore exact: `min((k + 1) * interval, duration)`. Intervals are 2 s, 5 s or 10 s. For the 12 already-complete lectures the published interval equals the one `timelines.py` derived, in all 12 cases.
- The last sheet may have fewer rows, or with one row fewer columns. Its size is checked exactly against the count. Tiles that start at or after the registry duration are skipped. YouTube's count is one more than the slots inside the registry duration in 17 of 18 lectures. In gp-04 it is two more: 168 tiles at 5 s for an 830 s video, whose public duration is also 830 s. The 2 tiles past 830 s are skipped.
- Tiles are 320x180, except gpw-12 at 160x90 (5x5 grid), its widest published level. Each tile is an `Image.crop` of a real sheet, converted to RGB. Nothing is resized or synthesised.

## Checks done on every read

- The sha256 and byte size of every sheet against `board.json`. A mismatch raises `PreviewError`.
- The sheet list must be exactly `0 .. ceil(count / per_sheet) - 1`, so a missing or duplicated sheet raises.
- Slot indices must run 0, 1, 2, ... without a skip or repeat.
- The board's lesson and video id must match the registry.

## Comparison with earlier tiles

Every earlier tile of the 18 lectures was compared with the new tile at the same slot. That was 816 tiles: 54 single GP tiles and 762 tiles cut from earlier sprite sheets. Mean absolute pixel difference (0-255):

- Same slot: 0.00 in all 18 lectures, and the largest single tile is also 0.00. The tiles are pixel-identical.
- Next slot (control): 5.92 to 30.64 per lecture. 3Blue1Brown is 5.9-10.6 and GP is 16.1-30.6.

So the new slot indexing agrees with the earlier fetchers to the slot, and none of the earlier tiles is missing from the new boards.

## Fallback and incomplete lectures

- The 12 lectures whose storyboard `timelines.py` already has in full use `timelines.frames` unchanged. A test checks the times and sizes are identical.
- A lecture without a `board.json` (for example on a machine where `--fetch` never ran) yields only its earlier partial tiles. `complete()` returns False, `report()` lists its missing slots, and the CLI prints `INCOMPLETE <lesson>`. A test confirms that with an empty cache exactly the 18 lectures are marked incomplete.

## Per lecture

| Lesson | Course | Duration s | Interval s | Tiles / slots | Complete | Source | Sheets new / reused | Earlier tiles compared | MAD same slot | MAD next slot |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|
| gp-01 | gp | 1078 | 10 | 108 / 108 | yes | previews | 13 / 0 | 12 | 0.00 | 18.29 |
| gp-02 | gp | 734 | 5 | 147 / 147 | yes | previews | 17 / 0 | 6 | 0.00 | 20.17 |
| gp-03 | gp | 751 | 5 | 151 / 151 | yes | previews | 17 / 0 | 9 | 0.00 | 20.48 |
| gp-04 | gp | 830 | 5 | 166 / 166 | yes | previews | 19 / 0 | 9 | 0.00 | 16.10 |
| gp-05 | gp | 872 | 5 | 175 / 175 | yes | previews | 20 / 0 | 9 | 0.00 | 19.86 |
| gp-06 | gp | 1014 | 10 | 102 / 102 | yes | previews | 12 / 0 | 9 | 0.00 | 17.54 |
| threeblue-01 | threeblue | 591 | 5 | 119 / 119 | yes | cached-complete | - | - | - | - |
| threeblue-02 | threeblue | 599 | 5 | 120 / 120 | yes | cached-complete | - | - | - | - |
| threeblue-03 | threeblue | 658 | 5 | 132 / 132 | yes | cached-complete | - | - | - | - |
| threeblue-04 | threeblue | 603 | 5 | 121 / 121 | yes | cached-complete | - | - | - | - |
| threeblue-05 | threeblue | 286 | 2 | 143 / 143 | yes | cached-complete | - | - | - | - |
| threeblue-06 | threeblue | 603 | 5 | 121 / 121 | yes | cached-complete | - | - | - | - |
| gpt-07 | gp | 784 | 5 | 157 / 157 | yes | cached-complete | - | - | - | - |
| gpt-08 | gp | 511 | 5 | 103 / 103 | yes | cached-complete | - | - | - | - |
| gpt-09 | gp | 1449 | 10 | 145 / 145 | yes | cached-complete | - | - | - | - |
| tbt-07 | threeblue | 728 | 5 | 146 / 146 | yes | cached-complete | - | - | - | - |
| tbt-08 | threeblue | 267 | 2 | 134 / 134 | yes | cached-complete | - | - | - | - |
| tbt-09 | threeblue | 851 | 5 | 171 / 171 | yes | cached-complete | - | - | - | - |
| gpw-10 | gp | 1066 | 10 | 107 / 107 | yes | previews | 5 / 7 | 63 | 0.00 | 25.29 |
| gpw-11 | gp | 1125 | 10 | 113 / 113 | yes | previews | 7 / 6 | 54 | 0.00 | 23.17 |
| gpw-12 | gp | 1251 | 10 | 126 / 126 | yes | previews | 2 / 4 | 100 | 0.00 | 23.67 |
| tbw-10 | threeblue | 533 | 5 | 107 / 107 | yes | previews | 6 / 6 | 54 | 0.00 | 7.60 |
| tbw-11 | threeblue | 790 | 5 | 158 / 158 | yes | previews | 11 / 7 | 63 | 0.00 | 6.22 |
| tbw-12 | threeblue | 732 | 5 | 147 / 147 | yes | previews | 8 / 9 | 81 | 0.00 | 10.59 |
| gps-05 | gp | 1091 | 10 | 110 / 110 | yes | previews | 7 / 6 | 54 | 0.00 | 28.84 |
| gps-12 | gp | 1095 | 10 | 110 / 110 | yes | previews | 6 / 7 | 63 | 0.00 | 23.07 |
| gps-13 | gp | 1232 | 10 | 124 / 124 | yes | previews | 8 / 6 | 52 | 0.00 | 30.64 |
| tbs-03 | threeblue | 1053 | 10 | 106 / 106 | yes | previews | 5 / 7 | 61 | 0.00 | 7.25 |
| tbs-04 | threeblue | 956 | 10 | 96 / 96 | yes | previews | 5 / 6 | 54 | 0.00 | 6.17 |
| tbs-07 | threeblue | 1106 | 10 | 111 / 111 | yes | previews | 6 / 7 | 63 | 0.00 | 5.92 |

## Limits

- The capture instant inside a slot is unknown, so a tile's time is accurate only to one interval: 2, 5 or 10 s.
- Tiles are 320x180 or 160x90. Small on-screen text and fine notation may not be readable.
- YouTube may re-encode storyboards later. If it does, `--fetch` refuses to overwrite a sheet whose bytes changed, and the stored checksums keep the current cache fixed.
- The registries' 6,970 caption intervals are unchanged. This module covers frames only.
