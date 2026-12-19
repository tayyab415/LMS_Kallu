# Why did only 11 of 36 pass?

Internal. The first result concerns **generated activities**, each offered after one completed teaching point. It says nothing about how many students passed a quiz. The [original report](../../reports/learner-evaluation.md) records the automatic checks. We recounted [review one](../evidence/primary-review.json) and [review two](../evidence/second-review.json) on the same [36 on-time rows](../evidence/results/tutor/teachers-final/rows.jsonl). The 36 additional early requests stay separate.

| Judgement | Questions | Explanations | Total |
|---|---:|---:|---:|
| Both passed | 9 | 2 | 11 |
| Both weak | 4 | 8 | 12 |
| One passed, one weak | 3 | 7 | 10 |
| Both wrong | 2 | 0 | 2 |
| No response | 0 | 1 | 1 |
| Total | 18 | 18 | 36 |

One reviewer passed 19 and one passed 13. Requiring both guards against a generous reviewer, and it also rejects borderline work. An exact quote passed the source check even when the next line simply recited the same fact. A changed number often left a question answerable by substitution. The two serious errors were a [false trigonometric value](https://www.youtube.com/watch?v=I1svK4H6vrk&t=608s) and a [correct denominator described as a mistake](https://www.youtube.com/watch?v=Idzba9dV6Hc&t=456s). For the first, sin(2π/6) = √3/2, which leaves no correct choice. Both reviewers caught both errors.

## Three follow-up comparisons

Each row used **different** lessons. Within a row the methods share 18 completed teaching points from nine lessons, two opportunities per point and a separate set of 12 deliberately unanswerable requests. Readers graded shuffled, anonymous items against the [same rubric](RUBRIC.md). Both had to pass an item. Missing, rejected and interrupted outputs still cost a point. Each reader had to catch all three planted wrong items and classify at least ten of twelve controls as useful or otherwise. The control labels and judgements are from AI agents. No subject teacher certified them.

| New material | Original generator | Tested changes | Decision |
|---|---:|---|---|
| [Further lessons in each series](reviews/panel-r1-r2.json) | 6/36 | Deployed optional check 3, generate several drafts and select 3 | Reject. Readers flagged 9 of the selected method's 26 displayed activities. |
| [Six more lectures and originals](../workshop/README.md) | 8/36 | Optional check 5, more reasoning 15, author plus independent solution 19 | Useful for advance preparation. Twelve blanks. |
| [Different subjects and workplace examples](../secondpass/README.md) | 4/36 | More reasoning 15, author 27, contrast 23, fill blanks 30 | The extra pass missed the required gain and accepted unsuitable material. |

A separate [repair study](../clinic/README.md) revisited the original questions. It measures what editors could fix on already exposed material. The new rows cannot replace the original 11/36 or measure a time trend.

## First follow-up

The [protocol](PROTOCOL.md) and [source manifest](freeze.json) preceded the reserved panel. The [candidate](../../learning/coach.py) asked for several drafts and an additional decision. It consumed 80 requests and produced 26 positive-case displays, with a median of 10.18 seconds per activity. The baseline issued 48 requests including the negatives, with a median of 2.10 seconds. Four candidate requests lack usage receipts, including one transport failure and three interrupted starts. Only 45 early boundary checks are logged for this method. [Timing and coverage](runs/panel-final/summary.json)

The candidate lost three agreed passes against the original. The corrected lesson-bootstrap interval is −9 to +2 activities. Both reviewers cleared calibration on the fresh panel. On the already exposed material only one of three readers cleared calibration. Preserve those ratings as a warning about reviewer sensitivity.

**Correction.** The first scoring script used sorted draw 974 as its upper endpoint instead of 9749. Use [the corrected recount](recount.json). It checks that the inputs, decisions, lower endpoint and exact paired test are unchanged. The original files are retained.

Run `python3 -m evals.transfer.verify` from the project root. It checks 563 request starts across pilots, development, new and exposed materials and replays 248 decisions. Earlier pilot snapshots support journal checks only. None of these commands contact a model. [Case and source notes](sources/NOTES.md) · [Controls](controls/PROTOCOL.md) · [Research](../../research_notes/teaching-and-market-2026-12.md)
