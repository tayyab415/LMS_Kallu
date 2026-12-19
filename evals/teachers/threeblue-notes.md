# threeblue: source notes

This is a private developer test set. It is not shipped UI or pitch material. It covers chapters 1 to 6 of 3Blue1Brown's *Essence of linear algebra*, in playlist order. It sits next to the mock lessons and the Dr Gajendra Purohit module.

Built on 18 Dec 2026 (fetches ran around 11:00 UTC). No login, cookies, proxy, keys, model calls or paid services were used.

## Sources

| What | Where | Checked |
|---|---|---|
| Playlist and order | https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab | Title "Essence of linear algebra", channel 3Blue1Brown. Entries 1 to 6 match the chapter numbers in the video titles. |
| Per-video metadata | YouTube watch pages, read with `yt-dlp --skip-download --dump-json` | ID, title, channel, duration, upload date (6 to 10 Aug 2016), language `en-US`, availability `public` |
| Timestamps and teaching content | Official captions repo https://github.com/3b1b/captions, pinned at commit `9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9` (dated 30 Nov 2024) | `english/sentence_timings.json` for folders `2016/vectors`, `span`, `linear-transformations`, `matrix-multiplication`, `3d-transformations`, `determinant`. Each folder's `video_url.txt` points at the same YouTube ID used here. |
| Visual evidence | Public YouTube storyboard sprites (format `sb0`, 320x180, about one frame per 5 s; lesson 01 is 160x90; lesson 05 is about one frame per 2 s) | Frames cut at the timestamps named in each `visual` field and viewed by eye |
| Official lesson pages | https://www.3blue1brown.com/lessons/{vectors, span, linear-transformations, matrix-multiplication, 3d-transformations, determinant} | All six returned HTTP 200. Not used as evidence, because YouTube and the captions repo were both reachable. |

| Lesson | Video ID | Duration (s) | Captions folder |
|---|---|---|---|
| threeblue-01 Vectors | fNk_zzaMoSs | 591 | 2016/vectors |
| threeblue-02 Span and basis | k7RM-ot2NWY | 599 | 2016/span |
| threeblue-03 Linear transformations | kYB8IZa5AuE | 658 | 2016/linear-transformations |
| threeblue-04 Matrix multiplication | XkY2DOUCWMU | 603 | 2016/matrix-multiplication |
| threeblue-05 3D transformations | rHLEWRxRGiM | 286 | 2016/3d-transformations |
| threeblue-06 Determinant | Ip3X9LOh2dk | 603 | 2016/determinant |

## How the fields were made

- **start / end**: the start time of the first caption sentence and the end time of the last caption sentence in the section, rounded down to whole seconds. Every boundary falls on a caption sentence. None was estimated.
- **text**: my own summary of what the captions say in that span, with the worked numbers that appear there. No sentence is quoted at length. I rechecked the arithmetic: [1,2]+[3,-1]=[4,1]; -1·[1,-2]+2·[3,0]=[5,2]; M2·[1,1]=[2,1] and M2·[-2,0]=[0,-2] for M2 with columns [0,1] and [2,0]; det of columns [1,1] and [2,-1] = 1·(-1) - 2·1 = -3; a 90° rotation about y sends i-hat to [0,0,-1] and k-hat to [1,0,0].
- **visual**: filled only where I looked at real storyboard frames. Each entry starts with "Real video frames (YouTube storyboard, ~N s)" and names the approximate frame time. Where no frame was checked, `visual` is empty and `evidence_kind` is `official_captions`. No visual comes from the companion articles or from narration alone.
- **evidence_kind** per section: `official_captions+storyboard_frames` (17 sections in the first pass) or `official_captions` (6 sections in the first pass). Each lesson has 2 or more frame-checked sections.
- **concept / trap**: written for grading. They are my own judgement of what shows understanding and of a common misconception. They are not claims made in the video.
- **requires**: direct prerequisites only, taken from what each video says it builds on. Ch 3 recalls linear dependence from ch 2. Ch 4 opens with a recap of ch 3. Ch 5 extends the last two videos. Ch 6 assumes ch 3 and refers to ch 2's linear dependence.

## Reproduce

```
python3 -I evals/teachers/fetch_threeblue.py            # captions, pinned to main's current SHA
python3 -I evals/teachers/fetch_threeblue.py --yt       # plus slim YouTube metadata
python3 -I evals/teachers/fetch_threeblue.py --frames   # plus storyboard sprites
```

The output goes to `.local/teachers/threeblue/`, which is gitignored. It was 2.7 MB in total on 18 Dec 2026. The script pins whatever `main` points to when it runs. To match this build exactly, compare `manifest.json` against commit `9aef876b…`. To view a frame at time t in a sprite: index = floor(t × fps), sheet = index ÷ (cols × rows), and the frame's position in that sheet is the remainder (`sb0/info.json` holds fps and grid).

## Limits

- Storyboard frames are small (320x180, or 160x90 for lesson 01) and are sampled about every 5 s. They confirm what is on screen near a time, not at an exact second. Text in them is legible but blurry, and fine detail such as matrix signs was read alongside the captions.
- The captions repo is community-translated, but the English sentence timings come from the official repo. Timings can drift by about a second from the live video. One sentence in `determinant` has end < start (178 to 177 s). The section boundaries avoid it.
- The playlist's flat listing gives 592 s for lesson 01. The watch page gives 591 s, which is the value used here.
- YouTube also shows chapter markers for these videos (for example "Vector addition" at 285 s in lesson 01). They were not used, and they may be auto-generated. The section titles in the JSON are my own.
- The upload dates and the public status are as of 18 Dec 2026. A video could later be made private or edited.
- No audio or video was downloaded. Full transcripts and frames stay in `.local/` only.


## Second pass

The original count was 17 frame annotations, not the 15 in the first review summary. A separate check sampled three public timeline tiles per window with [the preview sampler](sample_frames.py). I inspected the middle tile from every one of the 23 windows. This provided a concrete observation for all six remaining windows. These six additions use the prefix “Timeline preview”. The 23 section summaries are paraphrases. Preview timestamps are approximate and not evidence of an exact spoken word. All 23 sections now include a visual observation.
