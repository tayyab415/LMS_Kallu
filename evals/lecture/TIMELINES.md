# Lecture timelines: captions and storyboard frames

`timelines.py` reads the full raw caption timeline and the cached public storyboard tiles of 30 lectures. It is ingestion only: retrieval is designed elsewhere.

```python
from evals.lecture.timelines import timelines, timeline, frames, coverage, lessons
timelines()            # {lesson_id: [{"start": float, "end": float, "text": str}, ...]}
timelines(trim_overlap=True)   # same, with rolling-caption overlaps cut (see below)
frames("gpt-07")       # iterator of (at_seconds, PIL.Image RGB), ascending
coverage()             # one dict per lecture: counts, selection type, spans
```

Reproduce: `python -m evals.lecture.timelines` prints the table below and runs the checks. `python -m pytest tests/test_timelines.py -q` runs 11 tests (about 4 s, under 200 MB RAM).

## What it reads

Local files only. No network, downloads, API calls or secrets. Caches and registries are opened read-only; a test compares sizes and mtimes of every file before and after.

From the 8 registries `evals/{teachers,transfer/sources,workshop/sources,secondpass/sources}/{gp,threeblue}.json` it reads only `id`, `duration` and the video id (`video_id`, or `v=` from `url`/`source`). It never reads titles, chapters, chapter text, visuals, concepts, traps, skills or any query file. A test wraps every non-caption JSON so that reading any of those fields fails.

| Registry | Lectures | Captions from | Frames from | Folder mapping |
|---|---|---|---|---|
| teachers/gp | gp-01..06 | `.local/teachers/gp/captions/<vid>.json` (Hindi auto captions) | `.local/teachers/frames/<vid>_*.png` + `frames/gp.json` | video id |
| teachers/threeblue | threeblue-01..06 | `.local/teachers/threeblue/<id>/english_sentence_timings.json` | `.../<id>/sb0/M*.jpg` + `info.json` | lesson id, checked against `yt_meta.json` |
| transfer | gpt-07..09, tbt-07..09 | `.local/transfer/source-cache/<course>/<vid>/captions.json` or `english_sentence_timings.json` | `.../<vid>/sb/M*.jpg` + `info.json` | video id |
| workshop | gpw-10..12, tbw-10..12 | `.local/workshop-source/<course>/<pos>/captions.json` | `.../<pos>/M*.sprite` + `cadence.json` | `playlist.txt` position |
| secondpass | gps-05,12,13, tbs-03,04,07 | `.local/secondpass/cache/<course>/<pos>/captions.json` | `.../<pos>/M*.sprite` + `cadence.json` | `playlist.txt` position |

Every lecture's cache `meta.json`/`yt_meta.json`/`cadence.json` id is checked against the registry video id. Not used: `views/` and `transfer/source-cache/tiles/` (crops picked for earlier reviews), `teachers/illustrated/` (rendered videos), and the 159x90 3Blue1Brown PNGs in `teachers/frames/` (the full sheets hold the same frames, at 160x90 or 320x180).

## Caption interval policy

1. Two raw layouts: YouTube snippets `{start, duration, text}` (GP, Hindi auto-generated) give `end = start + duration`. 3Blue1Brown sentence timings `[text, start, end]` (official English) are used as stored.
2. Text: internal whitespace and newlines collapse to one space; ends are stripped. Nothing else changes: no translation, no filtering of `[संगीत]` or similar tags.
3. Dropped, and counted per reason in `coverage()["dropped"]`: empty text, non-finite times, `end <= start`, or wholly outside `[0, duration)` (`start >= duration` or `end <= 0`). Across all 30 lectures exactly one interval is dropped: threeblue-06, start 178.18 > end 177.04.
4. Clipped to the lecture: `start = max(start, 0)`, `end = min(end, duration)`. 32 intervals are clipped, all GP final snippets running past the registry duration.
5. Exact duplicates of (start, end, text) are dropped (none occur today).
6. Times are rounded to 1 ms and sorted by (start, end).
7. GP auto captions are rolling: almost every snippet overlaps the next (gp-01: 473 of 477 pairs). They are kept as stored. `trim_overlap=True` sets each `end` to the next `start`. 3Blue1Brown sentences do not overlap.

Duration is the registry `duration`. Every lecture's captions begin in its first minute and end in its last minute.

## Frame policy

- A YouTube storyboard is a grid of tiles at a fixed interval. Tile `k` gets `at_seconds = k * interval`, the start of its slot. This is the convention the earlier fetchers used (`index * interval_ms / 1000`). The exact capture instant within `[at, at + interval)` is not published, so treat times as accurate to one interval.
- Interval: `cadence.json` `interval_ms` where present. Otherwise `round(1 / fps)` from `info.json`; this matches all 12 boards that store both. The count of real tiles is `round(fps * duration)`. Intervals are 2 s (under 300 s), 5 s (under 900 s) or 10 s.
- Tiles at or past the lecture end, and padding tiles past the count, are skipped. Final sheets may be shorter or, with one row, narrower; their real tiles are read.
- The 5x5 boards report 159 px tiles but the sheets are 800 px wide, so tiles are cut at 160 px. The sheet decides within one pixel.
- Each tile is an `Image.crop` of a real sheet, converted to RGB. Nothing is synthesised, resized, interpolated or reused. Decoding is one sheet at a time.
- 14 of 2,428 tiles are near-uniform (pixel std < 2): 3Blue1Brown black frames at 0 s and at scene changes. They are real and are kept.
- Check: the 69 3Blue1Brown tiles that an earlier script cut by itself match ours at the same time (mean absolute difference 1.07 of 255). The neighbouring slots differ by 6.82. Indexing therefore agrees to the slot.

## Coverage by source

| Source | Lectures | Caption intervals | Frames cached / slots in lecture | Frame selection |
|---|---:|---:|---:|---|
| teachers/gp | 6 | 2,140 | 54 / 849 (6%) | section-tiles |
| teachers/threeblue | 6 | 416 | 756 / 756 | complete |
| transfer/gp | 3 | 1,122 | 405 / 405 | complete |
| transfer/threeblue | 3 | 218 | 451 / 451 | complete |
| workshop/gp | 3 | 1,302 | 217 / 346 (63%) | selected-sheets |
| workshop/threeblue | 3 | 233 | 198 / 412 (48%) | selected-sheets |
| secondpass/gp | 3 | 1,190 | 169 / 344 (49%) | selected-sheets |
| secondpass/threeblue | 3 | 349 | 178 / 313 (57%) | selected-sheets |
| **All** | **30** | **6,970** | **2,428 / 3,876 (63%)** | 12 complete |

Captions are complete for all 30 lectures. Frames are complete for 12.

**Selection bias.** For 18 lectures the earlier fetchers chose which frames to keep from annotated chapter times. `selected-sheets`: they kept only the sprite sheets that held their sampled section times. `section-tiles`: they kept 3 single tiles per annotated section. This adapter does not use those annotations, but the frames that exist sit mostly inside annotated sections. Frame-based retrieval on these 18 lectures would favour annotated windows. Restrict frame-based scoring to `selection == "complete"` lectures, or report it separately. Filling the gaps needs new downloads, which were out of scope.

## Per lecture

"Share" is frames x interval / duration.

| Lesson | Video | Duration s | Captions | Dropped | Frames / slots | Interval s | Tile | Frame selection | Share of lecture with a frame |
|---|---|---:|---:|---|---:|---:|---|---|---:|
| gp-01 | OA1OJrfpP20 | 1078 | 478 | 0 | 12 / 108 | 10 | 320x180 | section-tiles | 11% |
| gp-02 | s2IuoytNhL4 | 734 | 306 | 0 | 6 / 147 | 5 | 320x180 | section-tiles | 4% |
| gp-03 | xAlWXV0nfvI | 751 | 324 | 0 | 9 / 151 | 5 | 320x180 | section-tiles | 6% |
| gp-04 | Idzba9dV6Hc | 830 | 336 | 0 | 9 / 166 | 5 | 320x180 | section-tiles | 5% |
| gp-05 | lWBQWk4NjLU | 872 | 335 | 0 | 9 / 175 | 5 | 320x180 | section-tiles | 5% |
| gp-06 | I1svK4H6vrk | 1014 | 361 | 0 | 9 / 102 | 10 | 320x180 | section-tiles | 9% |
| threeblue-01 | fNk_zzaMoSs | 591 | 71 | 0 | 119 / 119 | 5 | 160x90 | complete | 100% |
| threeblue-02 | k7RM-ot2NWY | 599 | 72 | 0 | 120 / 120 | 5 | 320x180 | complete | 100% |
| threeblue-03 | kYB8IZa5AuE | 658 | 85 | 0 | 132 / 132 | 5 | 320x180 | complete | 100% |
| threeblue-04 | XkY2DOUCWMU | 603 | 79 | 0 | 121 / 121 | 5 | 320x180 | complete | 100% |
| threeblue-05 | rHLEWRxRGiM | 286 | 30 | 0 | 143 / 143 | 2 | 320x180 | complete | 100% |
| threeblue-06 | Ip3X9LOh2dk | 603 | 79 | non-positive-length 1 | 121 / 121 | 5 | 320x180 | complete | 100% |
| gpt-07 | MM3vi7mQ60U | 784 | 308 | 0 | 157 / 157 | 5 | 320x180 | complete | 100% |
| gpt-08 | NKVvqQPCdv0 | 511 | 213 | 0 | 103 / 103 | 5 | 320x180 | complete | 100% |
| gpt-09 | KaRx67h5xzk | 1449 | 601 | 0 | 145 / 145 | 10 | 320x180 | complete | 100% |
| tbt-07 | uQhTuRlWMxw | 728 | 89 | 0 | 146 / 146 | 5 | 160x90 | complete | 100% |
| tbt-08 | v8VSDg_WQlA | 267 | 25 | 0 | 134 / 134 | 2 | 320x180 | complete | 100% |
| tbt-09 | LyGKycYT2v0 | 851 | 104 | 0 | 171 / 171 | 5 | 320x180 | complete | 100% |
| gpw-10 | cL0VOrcse2E | 1066 | 372 | 0 | 63 / 107 | 10 | 320x180 | selected-sheets | 59% |
| gpw-11 | nSODbbloKy0 | 1125 | 424 | 0 | 54 / 113 | 10 | 320x180 | selected-sheets | 48% |
| gpw-12 | jaBLO1uG4MU | 1251 | 506 | 0 | 100 / 126 | 10 | 160x90 | selected-sheets | 80% |
| tbw-10 | eu6i7WJeinw | 533 | 71 | 0 | 54 / 107 | 5 | 320x180 | selected-sheets | 51% |
| tbw-11 | BaM7OCEm3G0 | 790 | 76 | 0 | 63 / 158 | 5 | 320x180 | selected-sheets | 40% |
| tbw-12 | jBsC34PxzoM | 732 | 86 | 0 | 81 / 147 | 5 | 320x180 | selected-sheets | 55% |
| gps-05 | O0W_EtXQMhQ | 1091 | 417 | 0 | 54 / 110 | 10 | 320x180 | selected-sheets | 50% |
| gps-12 | D7arN5Je6WA | 1095 | 367 | 0 | 63 / 110 | 10 | 320x180 | selected-sheets | 57% |
| gps-13 | QrcbgIMiVBg | 1232 | 406 | 0 | 52 / 124 | 10 | 320x180 | selected-sheets | 42% |
| tbs-03 | S0_qX4VJhMQ | 1053 | 113 | 0 | 61 / 106 | 10 | 320x180 | selected-sheets | 58% |
| tbs-04 | YG15m2VwSjA | 956 | 111 | 0 | 54 / 96 | 10 | 320x180 | selected-sheets | 56% |
| tbs-07 | kfF40MiS7zA | 1106 | 125 | 0 | 63 / 111 | 10 | 320x180 | selected-sheets | 57% |
