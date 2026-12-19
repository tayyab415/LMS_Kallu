# What survives without hand-written chapters?

Internal, 19 December 2026. Three private comparisons used 54 distinct long lectures, 27 per instructor. They use different target definitions. Their scores cannot be pooled or read as a trend. The [learner search](../find/README.md) runs on 18 original short films with reviewed chapter boundaries. The [WebVTT tool](../../scripts/recordings.py) lets a developer try automatic retrieval on a local recording. None of the 54 lecture tracks is served by the app.

## 1. Which recording and time?

[Protocol](PROTOCOL.md) · [Ingest](TIMELINES.md) · [Frame coverage](PREVIEWS.md) · [Reserved results](results/test.json) · [Speed](results/runtime.json)

The first test searched all 30 recordings at once. Twelve supplied development questions. Eighteen others supplied 108 reserved targets and 24 likely missing topics. Public links are in the [original series](../teachers/README.md), [transfer notes](../transfer/sources/NOTES.md), [authoring notes](../workshop/sources/NOTES.md) and [second-pass notes](../secondpass/sources/NOTES.md). The automatic index saw 6,970 usable caption intervals and 3,876 sampled preview slots. Completing the missing grids before scoring removed a bias towards illustrated target sections. There were 2,093 overlapping passages, nominally 36 seconds wide at 12-second intervals.

A hit requires the correct recording and a displayed centre within 30 seconds of the target, somewhere in the first three distinct results. “Contains” asks whether a returned passage actually covers the labelled instant. The last column counts questions about missing topics that still got a suggestion. The caption method was chosen on development. Each method kept its own cutoff.

| Method | Before cutoff /108 | Hits /108 | First /108 | Contains /108 | Missing shown /24 |
|---|---:|---:|---:|---:|---:|
| BM25 | 18 | 8 | 8 | 7 | 1 |
| Multilingual E5 | 19 | 6 | 2 | 5 | 0 |
| **Local caption embeddings** | 35 | 31 | 21 | 27 | 8 |
| Preview embeddings | 19 | 9 | 5 | 8 | 2 |
| Higher of frame and caption scores | 41 | 30 | 17 | 26 | 3 |
| Caption plus 25% board OCR | 36 | 24 | 16 | 19 | 7 |

Caption search found 23/54 for 3Blue1Brown and 8/54 for Dr Gajendra Purohit. The counts were 15/36 English, 6/18 Hindi, 9/18 Hinglish and 1/36 visual. Of 77 misses, 26 got no result, 32 got the wrong recording and 19 got the right recording at the wrong time. Board writing, language, subject and caption source all vary together. We cannot isolate the cause from this split.

A [query classifier](INTENT.md) recognised 98/108 visual versus conceptual requests. Routing accordingly [found 33/108](results/test-intent.json), winning four and losing two compared with captions. The paired 95% interval was −3.7 to +7.4 percentage points. We required at least three extra hits. An [independent audit](audit/negative-review.json) across development and test judged 40 of 42 missing topics likely absent, two uncertain. We kept the labels.

When we already knew the recording, the latest three passages scored 83/108 at section end but only 13/108 two minutes later. At that later pause the caption ranker had 72/108 before filtering and 38/108 after, against 5/108 with a substituted question. These are deliberately simulated pauses. The [local archive](../../learning/recordings.py) was 3,159,478 bytes. On this Mac the first search including load took 2.39 seconds. Across 141 development searches the warm median was 72 ms and the 95th percentile 105 ms.

## 2. Do automatically written visual descriptions help?

[Decision rules](../moments/PROTOCOL.md) · [Purohit probability](../moments/gp/README.md) · [3Blue1Brown calculus](../moments/tb/README.md) · [Reserved results](../moments/results/test.json) · [Evidence review](../moments/review.json)

Twelve new recordings supplied 2,224 caption cues and 1,618 preview slots. We kept 272 windows. Each 36-second stretch could use up to six seconds on each side. The model received up to two preview frames and a short caption excerpt. One window had no usable inputs and one response was incomplete. The [audit notes](../moments/AUDIT.md) record a deviation. In 64 windows the excerpt ended part way through a long English sentence, though the whole cue interval was inside the window. Caption retrieval used the full eligible text.

We froze the method on four recordings, then checked 96 new target times and 24 missing topics on eight others. A displayed passage must contain the target time. The three languages have equal weight. Each of the 48 concept and 48 visual questions has its own time.

| Method | Hits /96 | First /96 | Missing shown /24 | Purohit /48 | 3Blue1Brown /48 |
|---|---:|---:|---:|---:|---:|
| Denser caption windows | 31 | 26 | 6 | 6 | 25 |
| Same windows, captions | 31 | 20 | 6 | 9 | 22 |
| Captions and raw frames | 31 | 23 | 4 | 8 | 23 |
| **Selected blend of captions and generated notes** | 36 | 23 | 6 | 5 | 31 |
| Highest of all three text scores | 40 | 27 | 3 | 9 | 31 |

The selected blend won 12 and lost seven against matched caption windows. The +5 gain missed the eight required. The paired 95% interval was −8.3 to +16.7 percentage points. The highest-score method looks promising after the fact. Using these results to choose it would spend this test twice.

**A timestamp match is weak evidence for visual understanding.** Only 11 of 48 labelled picture frames were actually among the sampled inputs. Five of those were retrieved. A separate blind reviewer found at least one wrong field in 16 of 36 inspected descriptions. Errors included losing a negative sign and reading a quarter as four. No generated description appears in learner material, progress or grading. The [usage rules and pricing source](../moments/PROTOCOL.md) cover this indexing check. The approximate list-rate cost for this comparison including its pilot was $0.02635. It excludes the separate tutor experiments.

## 3. Should the app suggest anything at this pause?

[Protocol](../pause/PROTOCOL.md) · [Hindi tracks](../pause/gp/README.md) · [English tracks](../pause/tb/README.md) · [Decisions](../pause/results/test.json) · [Independent spot check](../pause/audit/review.json)

The last twelve lectures supplied 2,928 captions and 997 passages. Four recordings supplied development cases. For the eight others the search knew which recording was playing. We tested 96 questions twice, once just before the first relevant material and again one to four minutes after the target cue, capped at the end. Another 48 questions asked for material missing from the recording. We required an entire target interval inside a displayed result. A suggestion that points to an earlier, related passage can still be unhelpful. We count it separately from revealing future content.

| Rule | After, hits /96 ↑ | Before, suggestions /96 ↓ | Absent, suggestions /48 ↓ |
|---|---:|---:|---:|
| Latest three | 30 | 96 | 48 |
| Unfiltered semantic ranking | 73 | 96 | 48 |
| Existing archive threshold | 60 | 59 | 25 |
| Selected stricter threshold | 33 | 13 | 7 |
| Learned decision model | 21 | 2 | 3 |

The new rule improved the weighted score from .529 to .602. The hit rate fell by 28.1 percentage points, with a paired 95% interval of −38.5 to −17.7. It lost hits in all three languages and fell from 25 to 9 of 48 on the Purohit lectures. We rejected the switch. The search respected the pause in 1,318 boundary checks. Of 24 independently checked negative cases, 23 looked absent and one uncertain. A subsequent [pairwise reranker](../relevance/README.md) stopped on development because it tied the existing tool and took longer.

## Limits and reproduction

These are authored requests against public recordings, with approximate focus times, low-resolution samples and error-prone Hindi captions. Two later Hindi collections used a third-party caption endpoint after public caption requests came back empty. The project records checksums and provenance. We did not verify every cue against the audio. None of the tests measured comprehension. The pauses cannot tell us what a real learner was thinking.

Recount with `python3 -m evals.verify`. On the original machine `python3 -m evals.verify --cached` also recomputes the saved rankings, validates evidence references and checks source boundaries. The isolated commands are `python3 -m evals.lecture.run verify --replay`, `python3 -m evals.moments.run verify --replay` and `python3 -m evals.pause.run verify --replay`. These reuse the original features. Keep the public video links and raw private caches separate from the demo.
