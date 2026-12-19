# Orbit learner evaluation

**Internal · 18 December 2026.** The [learner app](../README.md) runs locally. The client has only asked for an AI-based LMS. These checks test our product choices. They cannot establish that the intended audience will learn more.

## What changed

- **A missed topic stays on the map.** In one [26-second scenario](../evals/evidence/results/teacher-routes.json), someone missed a question about the shutter. The first planner filled their time with a prism lesson. The new planner protects a feasible review and its prerequisites. Missed opportunities fell from 22 to zero in 108 constructed cases across the three teaching sets.
- **Previous courses help with recommendations.** The first version penalised a familiar subject without using it as evidence of interest. In the [later registration replay](../evals/evidence/results/replay-final.json), giving that history positive weight helped the product find a subsequent enrolment in 1,306 of 11,866 cases. The earlier version found 486. Other methods with access to opening dates did better.
- **New learners can choose a subject immediately.** The frozen simulation showed a weakness for people with no history. The welcome screen now offers an optional interest picker. Each of the six single interests puts a matching course first in the [local catalogue test](../tests/test_learner_app.py). This is a follow-up interface check. We have no measurement of uptake or improved choice prediction from that change.
- **A generated answer cannot change a learner’s record.** One model question gave three wrong options despite citing the right formula. Use edited questions for progress, a different question for a second chance and a separate check for optional examples. [See the corrected examples](../evals/teachers/worked-examples.md).

## Course choices

A hit means one or more of the top three suggestions matched a registration in a later quarter. The main ranking metric, nDCG@3, gives more credit for a match near the top. It ranges from zero to one. It is not a percentage of learners who mastered a topic.

The [pre-run decision](../evals/evidence/ranking-decision.md) fixed the main comparison to the initial and revised products given history alone. The table covers 11,866 eligible learner-quarters from 10,712 people in the last two test quarters. Every method faced the same open courses and prior enrolments. The lower rows can use additional information.

| Method | Hits in 11,866 | Hit rate | nDCG@3 |
|---|---:|---:|---:|
| [Initial product, history](../evals/baselines/initial.py) | 486 | 4.10% | 0.01847 |
| [Random expectation](../evals/evidence/results/replay-final.json) | 929.5 expected | 7.83% | 0.04141 |
| [Revised product, history](../learning/recommend.py) | 1,306 | 11.01% | 0.06123 |
| [Revised product with opening dates](../evals/evidence/results/replay-final.json) | 2,181 | 18.38% | 0.10678 |
| [Prior subjects and new openings, simple rule](../evals/replay/methods.py) | 3,012 | 25.38% | 0.14892 |
| [Research model with course features and history](../evals/evidence/results/challenger-final.json) | 3,457 | 29.13% | 0.18648 |

**What held up.** History alone improved by 0.04276 nDCG@3, with a paired 95% interval of 0.03895 to 0.04680. Adding opening dates helped, but the product with that field trailed the schedule rule by 0.04214, interval 0.03794 to 0.04629. On [development data](../evals/evidence/results/replay-dev.json), the scheduled product had narrowly beaten that same rule, 0.11948 to 0.11755. The result reversed on later quarters. The six local courses have no scheduled openings.

**Research model.** [LightFM 1.17](https://github.com/lyst/lightfm) can represent a new course through [metadata embeddings](https://arxiv.org/abs/1507.08439). We used course and grade requirements, the calendar, subject, previous enrolments and a separate prior-subject term. Nine seeds and that term’s weight were chosen after development runs. [Version four](../evals/challenger/config.json) removed course duration because it might include later activity. Its [development nDCG@3](../evals/evidence/results/challenger-dev.json) was 0.14176. In the [final comparison](../evals/evidence/results/challenger-final.json), it beat the simple schedule rule by 0.03756, interval 0.03208 to 0.04307. Removing the collaborative features gave 0.16669, a drop of 0.01979, interval 0.01715 to 0.02230. This gain was absent on development data. There are no comparable training records in Orbit. The trained model and the registration data stay outside the product.

**Data and limits.** [Canvas Network, Instructure, Inc.](https://doi.org/10.7910/DVN/1XORAL) published 325,199 de-identified person-course records covering 224,914 people, 238 courses and ten disciplines. [Source record and licence notes](../evals/replay/README.md) · [publisher’s terms](https://dataverse.harvard.edu/api/datasets/:persistentId/versions/2.0/customlicense?persistentId=doi:10.7910/DVN/1XORAL) · [codebook](https://dataverse.harvard.edu/api/access/datafile/2789855?format=original). Only aggregates are retained with the report.

- [Rolling replay](../evals/replay/PROTOCOL.md). Development used 6,207 cases from 2015 Q1. Final used 6,854 from Q2 and 5,012 from Q3. Only earlier quarters informed a prediction. There were about 62 candidates per case. Intervals use 1,000 paired bootstrap draws grouped by learner. Course opening dates can reflect promotion and supply. The proxy for a skill here is a broad discipline. Most people in the source file did not return for another course.
- [Date sensitivity](../evals/evidence/results/replay-observed.json). The main run used the first activity quarter or, if missing, the course opening quarter. A late enrolment can then appear too early. Restricting both history and targets to known dates left 4,569 cases from 4,127 people. The product matched 476 versus 206 before, a ranking gain of 0.03415, interval 0.02829 to 0.03964. This selected subset overlaps the main test.
- [Run history](../evals/evidence/advance-registration.md). Aggregate test-quarter sizes and launch shares were seen during data profiling. One challenger start stopped before any scoring when an advance registration referenced a future course. An unavailable placeholder fixed the lookup. Development metrics were identical [before](../evals/evidence/results/challenger-dev-before-fix.json) and [after](../evals/evidence/results/challenger-dev.json). One complete challenger run produced the final scores.

## Simulated learners and course maps

[Independent simulation](../evals/recs/PROTOCOL.md) used nine learner groups, courses with prerequisites, different time limits, conflicting signals and three hidden future choices per learner. It used no Canvas records. It measures behaviour in this constructed world.

| Run | Learners | Plan cases | Original nDCG@3 | Selected nDCG@3 | Best simple combination |
|---|---:|---:|---:|---:|---:|
| [Development](../evals/evidence/results/synthetic-dev/report.md) | 540 | 1,218 | 0.184 | 0.387 | 0.400 |
| [Frozen test](../evals/evidence/results/synthetic-final/report.md) | 720 | 1,663 | 0.205 | 0.352 | 0.367 |

The [frozen simulator](../evals/evidence/results/synthetic-final/manifest.json) contained 34 courses. Against the original, the paired improvement was 0.14642, 95% interval 0.12428 to 0.17068. Against the hybrid baseline it was −0.01494, interval −0.03420 to 0.00434. **There was no clear win over the hybrid.** Intervals use 2,000 paired resamples of learners. The [offline recount](../evals/evidence/verify.py) recomputes the scores from the saved rankings.

- The product had zero hard rule failures in 1,663 plan cases. Unstartable-course warnings fell from 217 to zero. The hybrid drew 461. A separate wording check flagged 77 reasons containing digits, including lesson titles such as “part 1”. [Examples and warnings](../evals/evidence/results/synthetic-final/examples.md)
- The fraction of needed lesson time covered rose from 0.961 to 0.968 in the 625 cases where coverage could be calculated. The denominator is a plan that can see simulated knowledge. The calculation does not measure time saved by real people.
- [Group breakdown](../evals/evidence/results/synthetic-final/report.md). With no history, the product scored 0.180, below the earlier 0.226 and hybrid 0.270. For frequent seekers it scored 0.330 versus 0.468 for the hybrid. A seek still gives no watch or knowledge credit.
- [Three teaching sets](../evals/evidence/results/teacher-routes.json). Across 810 scenarios the planner passed prerequisite, budget and seek checks. The initial planner missed 4 of 36 possible reviews on original lessons, 12 of 36 on Laplace transforms and 6 of 36 on linear algebra. The revised product missed none. All 36 explicit-subject tests put the intended module first. These tests check known requirements.
- [Later API checks](../evals/evidence/journeys.json) exercised all 54 topics against the real local storage and routing code. They blocked 108 requests one second too early. Every topic resisted duplicate credit, kept a miss after an unrelated pass and allowed a different question to resolve it. After two misses a learner can close a watched review without a pass. These checks include the newer per-topic consolidation that sits in front of the frozen ranking functions.

## What the pause tutor got wrong

[GPT-6 Luna](../learning/provider.py) received a completed teaching section’s title, narration and visual description in a fresh request. The section had to end at or before the pause. It could decline. It did not see learner records, grading notes, later chapters or a full lecture. The [original tutor](../learning/tutor.py) and [testing rules](../evals/evidence/tutor-decision.md) were frozen before the last generations. No retries or prepared answers filled gaps in those scores.

**Development.** On [the first pass](../evals/evidence/results/tutor/dev1/summary.json), the generator answered four unsupported cases and passed 28 of 32 structural checks. The [fourth pass](../evals/evidence/results/tutor/dev4/summary.json) passed 31 of 32. The [quiz-only pass](../evals/evidence/results/tutor/dev5/summary.json) passed 22 of 22 with warnings on two answers. The [four targeted examples](../evals/evidence/results/tutor/targeted/rows.jsonl) completed the 120-call development budget. On the separate teacher pilot, a [blind comparison](../evals/teachers/blind-review.json) with a [per-item key](../evals/evidence/results/teacher-blind-key.json) found 9 of 36 and then 16 of 36 useful, with one error in each pass. We revised the instructions to ask for a worked decision or a missing step.

**Frozen results.** A structural pass checks the output shape, evidence and pause rules. A clean answer also has no automatic warnings. Two AI reviewers then assessed the same outputs independently, looking for a useful inference, one defensible answer and an explanation grounded in that section. The reviewers are fallible. Neither is an independent subject expert. “Both” means both marked an item useful.

| Set | Cases | Structural pass | Answers | Clean answers | First reviewer | Second reviewer | Both |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Independent challenges](../evals/evidence/results/tutor/final/summary.json) | 29 | 28 | 17 | 13 | 8 | 5 | 4 |
| [Six original lessons, even half](../evals/evidence/results/tutor/teachers-final/summary.json) | 12 | 12 | 12 | 12 | 5 | 4 | 3 |
| [Laplace transforms, even half](../evals/evidence/results/tutor/teachers-final/summary.json) | 12 | 9 | 12 | 7 | 7 | 5 | 5 |
| [Linear algebra, even half](../evals/evidence/results/tutor/teachers-final/summary.json) | 12 | 10 | 11 | 9 | 7 | 4 | 3 |

Read [review one](../evals/evidence/primary-review.json), [review two](../evals/evidence/second-review.json), the [independent outputs](../evals/evidence/results/tutor/final/rows.jsonl) and the [teacher outputs](../evals/evidence/results/tutor/teachers-final/rows.jsonl) together.

- The independent set had 11 appropriate abstentions, including eight blocked locally. One valid opportunity produced no usable answer. Reviewers agreed on four useful answers out of 17 and flagged three substantive problems, including ambiguous safety wording. It took 21 API calls.
- Across the three teaching sets, 36 checks one second early stopped locally. The 36 on-time calls yielded 35 usable response objects. The automated checker passed 31 of 36 and flagged no issue on 28 of the 35 answers. Four duplicate-choice flags came from flattening maths notation. One determinant explanation failed validation. The original scores still include those flags. Both reviewers passed 11 of 36. Many technically correct items repeated the lesson or changed only one number.
- In [Purohit’s sixth lecture](https://www.youtube.com/watch?v=I1svK4H6vrk&t=608s), the generated exercise asserted that sin(2 × π/6) was zero. It is √3/2. All three choices were wrong. In [lecture four](https://www.youtube.com/watch?v=Idzba9dV6Hc&t=456s), the model implied that a correctly squared denominator needed fixing. The [new examples](../evals/teachers/worked.py) repair both problems and the missing determinant explanation. [Arithmetic tests](../tests/test_worked_examples.py) include a numerical check of the convolution. These edited examples are excluded from the frozen scores.

## What a learner gets now

**Prepared first.** An [editorial pass](../evals/editorial/review.md) and [further edits](../evals/editorial/final-edits.json) changed 76 of the original 108 [questions and guided replays](../content/study.json). There is also a [distinct second question](../content/recheck.json) for each of 54 topics. The [validator](../evals/editorial/validate.py) checks source spans, word limits, distinct alternatives and the key structure. It cannot establish that the key is the only defensible answer.

**Optional examples.** A live test gave an ambiguous eclipse question. A blind solver receives the question and choices without the proposed answer or rationale. All options must be decidable, with exactly one supported choice matching the key. The solver supplies its own feedback. A separate check reviews three captions together for an explanation. Both requests use the same model and can share a misconception. The [app](../learning/server.py) withholds an inconclusive extra and preserves prepared practice. These checks run on a request for a new example. All experimental controls, reports and mock learners stay outside the app.

| Development check | Good controls kept | Faulty controls displayed | New activities displayed |
|---|---:|---:|---:|
| [First version](../evals/evidence/screen-v1/rows.jsonl) | 4/8 | 1/8 | 4/6 |
| [Revision, observed outcomes](../evals/evidence/screen-v2/rows.jsonl) | 7/7 | 0/7 | 4/6 |
| [Separate check for reversed relationships](../evals/evidence/screen-reverse/rows.jsonl) | 4/4 | 0/4 | — |

The [first version](../evals/evidence/screen-decision.md) let the triggering eclipse question through and withheld all four good replays. The [revision](../evals/evidence/screen-revision.md) rejects negative selection wording and recognises explicit intermediate steps. One API response was incomplete and the other worker’s result was lost. Neither was retried or counted as a verified rejection. [Recovery record](../evals/evidence/screen-interruption.md). The first run logged 27 completed requests. The revision logged 24, with two additional requests reserved for the interrupted pair. Eight further controls on new topics received verdicts.

Of six fresh requests in the revision, the learner would see three questions and one explanation. The reversed rotation question and the framing example require a useful inference. The condensation question is almost a restatement. The check still misses weak teaching. The [final live browser run](../evals/evidence/screen-v2/browser.json) retained the previous Moon feedback and displayed a new explanation. The browser did not receive a reason for the quiz fallback. No path or check score changed. These small, partly repeated sets are engineering checks. They cannot estimate an error rate.

## What the videos contributed

The [teacher index](../evals/teachers/README.md) links to the [Laplace Transform 2.O playlist](https://www.youtube.com/playlist?list=PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG), [Essence of linear algebra](https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab) and our six original examples. Each external set uses the first six consecutive lectures. The [source check](../evals/evidence/results/teacher-sources.json) records 41 windows totalling 5,404 seconds out of 8,619 seconds of external lectures and 123 preview images. Full video access returned HTTP 403. We used public caption timings, sampled storyboard tiles and checked teaching notes. Tiny symbols and auto-generated Hindi captions can be unreliable. We did not verify every frame or redistribute the lectures.

The [pinned text and image encoder](https://huggingface.co/onnx-community/embeddinggemma-2-ONNX/tree/daa72c51243991dfcaf9f9137d2c573d8f7790c0) produced 256-dimensional vectors after truncation and normalisation. The [shipped index](../content/vectors.json) uses lesson summaries and subjects. The [local test](../evals/evidence/results/index-test.json) found the intended lesson first on 12 of 12 text probes and 8 of 12 image-only probes. The course ranker uses similarity alongside interests, prior subjects and study activity. Title search remains a simple navigation tool.

The [teacher retrieval check](../evals/teachers/semantics.py) searched 36 sections and ranked 18 lessons by their best section. On [development probes](../evals/evidence/results/teacher-index-dev.json), adding 15% image weight found 16 of 18 lessons first versus 15 for text. On [even-numbered lessons](../evals/evidence/results/teacher-index-final.json), text alone found 16 first, the selected combination found 15 and images alone found four. Text and the combination both found 18 in the top three. The result supports keeping the simpler text index for this catalogue.

An [exploratory check using untranslated captions](../evals/evidence/results/teacher-raw.json) found 12 of 18 first. Purohit fell to 1 of 6 versus 5 of 6 with edited English notes. The probes were in English, and the same editorial process created the notes and questions. Language, caption noise and editing all changed together. This check does not isolate a Hindi model failure.

## Reproduce and interpret

[Run the private development loop or recount the saved evidence](../README.md#developer-checks). The [source manifests](../evals/evidence/freeze-ranking.json), [tutor manifest](../evals/evidence/freeze-tutor.json), [correction manifest](../evals/evidence/freeze-correction.json) and [61-file inventory](../evals/evidence/results/sha256.json) preserve the comparisons. The [later practice recount](../evals/evidence/practice.py) checks the revised screen with recorded provider responses. Neither recount regenerates final answers or trains a new model.

A repeat development run matched the registration metrics and paired intervals, all three route reports and the synthetic quality measures. Timing differed. Desktop Chrome and touch emulation passed [18 automated accessibility scans](../evals/evidence/ui-audit.json). No physical phone, screen-reader user, teacher or client participant tested the app. Browser automation cannot establish accessibility compliance.

For a learning claim, the next test needs new learners, a comparison path and an unseen application task attempted later without help. Count assisted practice separately. Keep the existing final cases closed to tuning.
