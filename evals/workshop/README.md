# Writing and independently solving before release

Internal. [Protocol](PROTOCOL.md) · [Frozen inputs](freeze.json) · [Source limitations](sources/AUDIT.md) · [Blind decisions](reviews/panel-r1-r2.json) · [Timings](runs/panel-final/stats.json)

We moved the work to course preparation. The [author](../../scripts/author.py) proposes a paired question and worked example. A separate request receives the section and proposed problem without the answer or solution. A disputed key or unsupported result stays blank. This is the same underlying model on both requests, so both can repeat the same error.

| Method | Both passed, out of 36 | Quiz | Explanation | Missing | Flagged wrong by either |
|---|---:|---:|---:|---:|---:|
| Original | 8 | 7 | 1 | 1 | 4 |
| Screened live path | 5 | 5 | 0 | 21 | 0 |
| Original with more reasoning | 15 | 14 | 1 | 0 | 4 |
| Author and solver | 19 | 9 | 10 | 12 | 0 |

Both reviewers passed calibration, with 11 and 12 correct out of 12. The author workflow gained 11 useful activities against the original, with a 95% interval of 4 to 17. Against more reasoning alone the difference was four, with an interval of −3 to 11. That stronger control produced more accepted questions. The main gain came from explanations. Only 24 author activities made it to review. Three generation jobs failed. The median time per paired section was 37.9 seconds.

The [repeat on known material](reviews/seen-r1-r2.json) scored 19 versus 9, including one flagged error and eight missing author outputs. This is a separate diagnostic. The [next comparison](../secondpass/README.md) tested a fallback on new lessons.

Verify with `python3 -m evals.workshop.verify`, then `python3 -m evals.workshop.judge panel --score`. The first checks journals and replays 372 activity rows. It leaves old pilot receipts separate.
