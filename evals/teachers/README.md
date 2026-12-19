# The three teaching sets

For internal testing only. Start with the [5 minute 24 second video](worked-examples.mp4), [captions](worked-examples.srt) and [18 questions with worked answers](worked-examples.md). The video contains our own captioned diagrams and examples. The creators did not make or review these animations. The sections from the two YouTube series are for testing only.

The most useful comparison is [Purohit’s convolution example at 10:08](https://www.youtube.com/watch?v=I1svK4H6vrk&t=608s). At 1:30 in our video, the animation evaluates both sine terms. The [original AI answer](../evidence/results/tutor/teachers-final/rows.jsonl) dropped the first term and gave the wrong value. The edited answer is (3 − √3) / 5. That correction is an editorial example, outside the benchmark score.

## What each link opens

The first column is a chapter start in our combined video. Each source link opens the original lesson at the start of the selected section. The end of that section is the pause used for the worked example. The last column shows an earlier test of the rendering process using the first teaching section. Its quiz or explanation can be wrong. For external lectures it shows three dated preview images with captions. Those private files must stay local.

The files under `.local` and the combined MP4 are local to this Mac. [Rendering instructions](#rebuild-the-animations) follow the table.

## [Dr Gajendra Purohit · Laplace Transform 2.O](https://www.youtube.com/playlist?list=PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG)

| Video | Topic | Source section | Edited clip | First trial |
|---|---|---|---|---|
| 0:00 | Returning to time | [0:57–2:56](https://www.youtube.com/watch?v=OA1OJrfpP20&t=57s) | [Play](../../.local/teachers/illustrated/gp-01.mp4) | [Inspect](../../.local/teachers/replays/gp-01.mp4) |
| 0:18 | Shifting the whole formula | [0:35–4:48](https://www.youtube.com/watch?v=s2IuoytNhL4&t=35s) | [Play](../../.local/teachers/illustrated/gp-02.mp4) | [Inspect](../../.local/teachers/replays/gp-02.mp4) |
| 0:36 | A delayed start | [0:35–5:30](https://www.youtube.com/watch?v=xAlWXV0nfvI&t=35s) | [Play](../../.local/teachers/illustrated/gp-03.mp4) | [Inspect](../../.local/teachers/replays/gp-03.mp4) |
| 0:54 | Differentiate first | [7:36–9:37](https://www.youtube.com/watch?v=Idzba9dV6Hc&t=456s) | [Play](../../.local/teachers/illustrated/gp-04.mp4) | [Inspect](../../.local/teachers/replays/gp-04.mp4) |
| 1:12 | Checking convergence | [0:38–6:05](https://www.youtube.com/watch?v=lWBQWk4NjLU&t=38s) | [Play](../../.local/teachers/illustrated/gp-05.mp4) | [Inspect](../../.local/teachers/replays/gp-05.mp4) |
| 1:30 | Two angles, two terms | [10:08–14:18](https://www.youtube.com/watch?v=I1svK4H6vrk&t=608s) | [Play](../../.local/teachers/illustrated/gp-06.mp4) | [Inspect](../../.local/teachers/replays/gp-06.mp4) |

## [3Blue1Brown · Essence of linear algebra](https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab)

| Video | Topic | Source section | Edited clip | First trial |
|---|---|---|---|---|
| 1:48 | Reading coordinates | [2:52–4:35](https://www.youtube.com/watch?v=fNk_zzaMoSs&t=172s) | [Play](../../.local/teachers/illustrated/threeblue-01.mp4) | [Inspect](../../.local/teachers/replays/threeblue-01.mp4) |
| 2:06 | Weights on the axes | [0:32–1:41](https://www.youtube.com/watch?v=k7RM-ot2NWY&t=32s) | [Play](../../.local/teachers/illustrated/threeblue-02.mp4) | [Inspect](../../.local/teachers/replays/threeblue-02.mp4) |
| 2:24 | Follow the origin | [2:30–3:22](https://www.youtube.com/watch?v=kYB8IZa5AuE&t=150s) | [Play](../../.local/teachers/illustrated/threeblue-03.mp4) | [Inspect](../../.local/teachers/replays/threeblue-03.mp4) |
| 2:42 | Order of operations | [2:01–4:28](https://www.youtube.com/watch?v=XkY2DOUCWMU&t=121s) | [Play](../../.local/teachers/illustrated/threeblue-04.mp4) | [Inspect](../../.local/teachers/replays/threeblue-04.mp4) |
| 3:00 | Where the columns come from | [1:27–2:46](https://www.youtube.com/watch?v=rHLEWRxRGiM&t=87s) | [Play](../../.local/teachers/illustrated/threeblue-05.mp4) | [Inspect](../../.local/teachers/replays/threeblue-05.mp4) |
| 3:18 | Two products, one area | [7:31–9:16](https://www.youtube.com/watch?v=Ip3X9LOh2dk&t=451s) | [Play](../../.local/teachers/illustrated/threeblue-06.mp4) | [Inspect](../../.local/teachers/replays/threeblue-06.mp4) |

## Original lessons · Everyday science

| Video | Topic | Source section | Edited clip | First trial |
|---|---|---|---|---|
| 3:36 | Why the Moon changes shape | [0:00–0:10](../../media/phases.mp4) | [Play](../../.local/teachers/illustrated/phases.mp4) | [Inspect](../../.local/teachers/replays/phases.mp4) |
| 3:54 | Reading contour lines | [0:00–0:09](../../media/contours.mp4) | [Play](../../.local/teachers/illustrated/contours.mp4) | [Inspect](../../.local/teachers/replays/contours.mp4) |
| 4:12 | How a prism splits light | [0:00–0:08](../../media/prism.mp4) | [Play](../../.local/teachers/illustrated/prism.mp4) | [Inspect](../../.local/teachers/replays/prism.mp4) |
| 4:30 | Freezing movement | [0:00–0:09](../../media/shutter.mp4) | [Play](../../.local/teachers/illustrated/shutter.mp4) | [Inspect](../../.local/teachers/replays/shutter.mp4) |
| 4:48 | The dry side of a mountain | [0:00–0:08](../../media/rain.mp4) | [Play](../../.local/teachers/illustrated/rain.mp4) | [Inspect](../../.local/teachers/replays/rain.mp4) |
| 5:06 | Totals versus rates | [0:00–0:09](../../media/rates.mp4) | [Play](../../.local/teachers/illustrated/rates.mp4) | [Inspect](../../.local/teachers/replays/rates.mp4) |

## What was checked

- The [source inventory](../evidence/results/teacher-sources.json) records 41 windows from 12 public lectures. The [Dr Gajendra Purohit notes](gp-notes.md) cover Hindi automatic captions, English maths terms and board previews. The [3Blue1Brown notes](threeblue-notes.md) use the [official caption repository](https://github.com/3b1b/captions/tree/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9). The first and last windows of each lesson enter the tutor and retrieval checks.
- The [protocol](PROTOCOL.md) split the lecture series by lesson before generation. The [route results](../evidence/results/teacher-routes.json) use all three modules. The [original clip inventory](../evidence/results/teacher-clips.json) and [edited clip inventory](../evidence/illustrated.json) are separate.
- The new drawings for lectures four and six of the Laplace set and lecture six of linear algebra use the last section. These target a misleading denominator, a wrong sine value and a missing determinant explanation. Other examples use the first teaching point. The new drawings do not reuse another channel’s footage or narration.
- Read the [evaluation report](../../reports/learner-evaluation.md) for the failed questions, blind comparison, transfer limits and changes to Orbit. A quote refers to our annotated section. It does not certify an exact spoken line.

## Rebuild the animations

Run from the repository root with Python, Pillow, FFmpeg and a Unicode maths font. Set `ORBIT_MATH_FONT` to a local font path if the defaults are missing. This uses the edited examples, local original lessons and own diagrams. It needs no teacher media cache, network or provider key.

```sh
python3 -m evals.teachers.illustrate render
python3 -m evals.teachers.illustrate verify
python3 -m evals.teachers.reel build
python3 -m evals.teachers.reel verify
```

The [original storyboard test](replays.py) needs private cached preview tiles. The [source checker](verify.py) also needs the local caption and metadata files. The [lesson catalogue](corpus.py), [Purohit data](gp.json), [3Blue1Brown data](threeblue.json) and [worked examples](worked.py) can be inspected directly.
