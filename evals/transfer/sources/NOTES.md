# Sealed transfer sources: provenance

Private developer test data for the follow-up teaching test. Not for the pitch or the shipped UI. Sealed until the tutor is frozen.

## What is here

| File | Purpose |
|---|---|
| `gp.json`, `threeblue.json` | 3 lessons × 2 timed sections each, in the requested shape |
| `grading-notes.json` | Author grading notes (concept, common error) per section. Kept out of the lesson files |
| `visuals.json` | Preview-frame observations, merged into `visual` by `build.py` |
| `fetch.py` | Reproducible public fetch into `.local/transfer/source-cache/` (git-ignored, about 3 MB) |
| `tiles.py` | Cuts contact sheets of public storyboard previews for each section, into the same cache |
| `build.py` | Writes the two lesson files |
| `check.py` | Recomputes every stated maths result with sympy (29 checks) |
| `validate.py` | Shape, ids, timing, URLs, 40–120 words, no reuse of the prior 12 videos, no 8-word copy from official English captions; writes `hashes.json` |

```
python3 -I evals/transfer/sources/fetch.py --frames
python3 -I evals/transfer/sources/build.py
python3 -I evals/transfer/sources/tiles.py
python3 -I evals/transfer/sources/check.py
python3 -I evals/transfer/sources/validate.py
```

## Sources (fetched 18 Dec 2026)

- Dr Gajendra Purohit, "Laplace Transform 2.O", official playlist `PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG`, positions 7, 8, 9 (`MM3vi7mQ60U`, `NKVvqQPCdv0`, `KaRx67h5xzk`). Uploaded 5, 9 and 12 Jan 2023. Public. Each has 8 creator chapters. Evidence: creator chapters, YouTube auto-generated Hindi captions (308, 213 and 601 snippets), and public storyboard previews (320×180, about one frame per 5–10 s).
- 3Blue1Brown, "Essence of linear algebra", playlist `PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab`, chapters 7, 8, 9 (`uQhTuRlWMxw`, `v8VSDg_WQlA`, `LyGKycYT2v0`). Uploaded 15, 16 and 24 Aug 2016. Public. Evidence: official `3b1b/captions` repo at commit `9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9` (folders `2016/inverse-matrices`, `nonsquare-matrices`, `dot-products`; each `video_url.txt` matches the video id), plus storyboard previews (chapter 7 previews are 159×90).

Fetch method: `yt-dlp --skip-download -J` for metadata and preview sprite URLs, `youtube_transcript_api` for GP captions, raw GitHub for 3Blue1Brown timings. No login, cookies, proxy, keys, paid service or model call. No video or audio was downloaded. Raw captions, metadata and preview sheets stay in the ignored cache. Caption SHA-256 values are in the cache `manifest.json` and copied into `hashes.json`.

## How sections were chosen

- Two non-overlapping sections per lesson: one early, one later. Each is a self-contained idea with a complete worked result.
- GP boundaries follow creator chapters, extended by a few seconds where the definition is spoken before the chapter mark (gpt-07 starts at 34 s; gpt-08 at 45 s). gpt-09's second section covers the "unknown initial slope" explanation and the first exercise that uses it.
- 3Blue1Brown boundaries fall on official caption sentence starts and ends.
- `text` is our English paraphrase. No caption is quoted. GP's spoken Hindi was paraphrased.

## Checks and limits

- All GP formulas were rebuilt from the worked steps and confirmed by sympy, not taken from single caption words. Hindi auto captions mishear symbols often. We excluded exercises whose given function or result was not recoverable: the square-wave result in lecture 7 and the first two exercises after the example in lecture 8.
- Every given function, period and condition in the GP sections was matched against board text in preview frames. Previews are small. Some handwritten lines are blurred, and preview times are approximate.
- In 3Blue1Brown sections, on-screen examples were matched to the narration. The dot-product section's screen shows extra examples beyond the narrated one; the `visual` field lists them.
- Section windows are accurate to a few seconds.
- Video availability is as of 18 Dec 2026.
