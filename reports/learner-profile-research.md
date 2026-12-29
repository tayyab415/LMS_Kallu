# Learner profile from behaviour: two benchmark studies

Internal. 28 Dec 2026. Models and datasets are named here; the pitch wording is at the end.

Tayyab's question: is the way Orbit builds a learner's profile from what they do (answers, time
taken, hints, retries, and player actions such as pause and seek) as good as published methods?

Two studies answered it on public benchmarks. Each wrote its protocol before fitting, chose
settings on validation learners only, and froze its predictions before the test labels were read.
Intervals are 95%, from 2,000 resamples of whole learners. The second study ran two rounds, so
its test file was scored twice.

## Short answer

| Track | Benchmark | Our result | Published | Holds |
|---|---|---|---|---|
| Answers, timing, hints, retries | ASSISTments 2012-13, next answer right or wrong, 551,527 test answers by 4,518 learners | AUC .7947 [.7919, .7978] | .771 ± .001, the best method in the paper that set the protocol ([Gervet et al. 2020, Table 6](https://jedm.educationaldatamining.org/index.php/JEDM/article/view/451)). Rerun by us on the same test learners: .7714 | "Above the best result published for this protocol." Paired gain +.0233 [+.0224, +.0242] |
| Player and page activity | XuetangX dropout, 67,699 test enrolments by 44,008 learners | AUC 89.11% [88.80, 89.43] (round 2; round 1 was 88.92) | 86.71% with the benchmark ([Feng et al. 2019, Table 4](https://cdn.aaai.org/ojs/3825/3825-13-6883-1-10-20190701.pdf)). Best number found: 90.11 ± 0.22 ([SAICL preprint, Table 2](https://arxiv.org/pdf/2210.09012)) | "Above the result published with the benchmark by 2.4 points, 1.0 point below the best number we found." |

Neither is state of the art. Newer papers report higher numbers on other cuts of the same data
and ship no split, so they cannot be tested against.

What the behaviour signals are worth, measured as the same model with and without them:

| Signal | Gain | Reading |
|---|---|---|
| When each question was shown (gaps, sittings) | +.0026 AUC [+.0023, +.0029] over right and wrong alone; 1,128 more correct calls of 551,527 | Real and small |
| Answer time, hints and retries on earlier answers | +.0059 [+.0055, +.0064] over the model that already has the clock; 2,173 more correct calls | Real and small |
| Both together | +.0085 [+.0080, +.0090] over right and wrong alone; 3,301 more correct calls | Real and small |
| Pause, seek, stop and repeat-viewing counts | +0.05 points [+0.01, +0.08] on a learner's own log; -0.01 [-0.04, +0.02] once course context is in | Nothing measurable |
| The same actions with their order and timing, read by a sequence model | +0.05 points [+0.004, +0.09]; among the 33,921 enrolments with 10 or more video events, +0.05 [-0.01, +0.10] | Barely measurable, and no larger than the counts |
| That video was watched at all | +0.33 points [+0.25, +0.41] | Small |

Most of the signal is in what the learner got right before, how hard the question is, and when and
how often the learner shows up. How they answered adds a little. How they scrubbed the video
adds nothing we could measure for dropout. No public benchmark links pause and seek data to a quiz
result, so "where is the learner stuck" was not testable.

## Track 1: answers, timing, hints, retries

Data: ASSISTments 2012-13, the file and learner split shipped with the paper's
[public code](https://github.com/theophilegervet/learner-performance-prediction). 18,071 learners
to fit and select, 4,518 to test, no overlap.

| Model | Reads | Test AUC [95%] |
|---|---|---|
| Item difficulty only | the question | .7047 [.7016, .7078] |
| Published Best-LR, the paper's code | counts of past right and wrong | .7571 [.7541, .7604]; paper .751 |
| Published DKT, the paper's code | past right and wrong, in order | .7714 [.7685, .7746]; paper .771 |
| Feature model, answers only | same as DKT | .7862 [.7833, .7893] |
| Feature model, plus clock | adds when each question was shown | .7888 [.7859, .7919] |
| **Feature model, plus behaviour** | adds answer time, hints, retries on earlier answers | **.7947 [.7919, .7978]** |
| Same, 300 trees | same | .7922 [.7894, .7953] |
| Our sequence model, plus behaviour | DKT's design with extra inputs | .7586 [.7554, .7620]. It lost |

The like-for-like row is "answers only": it beats the rerun DKT by +.0148 [+.0139, +.0156] with the
same inputs. The 300-tree model is the size the app could carry: 1.4 MB of plain JSON, 18 ms a
question in plain Python, and its scores match the fitted model exactly on 79,168 answers.

The model never reads the answer time, hints or attempts of the answer it is predicting. That
matters: in this data a row with a hint is almost never marked right.

Limits. One split, not the paper's five folds. The shipped file has 22,589 learners against the
paper's 29,018; the reason was not found. The test learners were scored twice, as the protocol's
second amendment declared before any test score existed: Kaggle held every GPU job for about 90
minutes, so the paper's scripts and the sequence model were scored in a second pass. Rows in both
passes have identical numbers. One seed. No neural model newer than DKT was run. Question
difficulty comes from 14,463 other learners; a new course has no such history.

Not comparable: LPKT .7772 and AKT .7740
([KDD 2021, Table 2](http://staff.ustc.edu.cn/~qiliuql/files/Publications/Shuanghong-Sheng-KDD21.pdf)),
sequences cut to 100 on their own folds; BEKT .812
([arXiv 2405.05136, Table 3](https://arxiv.org/html/2405.05136v1)), a smaller subset on its own
split, read by a fetch agent only.

## Track 2: player and page activity

Data: the XuetangX dropout release (157,943 train and 67,699 test enrolments, 35 days of log, did
the learner come back in the next 10). It is the only public benchmark found with named player
actions (play, pause, seek, stop), a released split and published numbers.

| Model | Test AUC, % [95%] |
|---|---|
| Published with the benchmark, best model | 86.71 |
| Published baseline features rebuilt here, boosted trees | 86.42 [86.08, 86.78] |
| One enrolment's own log | 87.97 [87.62, 88.32] |
| **Own log plus course and learner context known at day 35** | **88.92 [88.59, 89.23]** |
| Best published number found (no code, split not stated) | 90.11 ± 0.22 |

Paired gain over the rebuilt baseline: +2.49 points [+2.27, +2.72]. Of the 6,769 enrolments ranked
riskiest, 6,635 dropped out (98.0%); the base rate is 75.8%.

The headline uses no age, gender or education, and nothing from after each enrolment's own 35-day
window. Published practice pools a learner's other enrolments, which can look past the window:
45% of enrolments have such later activity. Doing the same scored 0.18 points higher and is not
the headline.

Limits. The model was fitted on 80% of the training file; the paper fits on all of it. The
paper's own enrolment counts do not match the released files. The label is "stops coming", not
"stuck on a section". The trees need a 35-day course clock, which the app does not have, so this
model is not proposed for the app.

### Round 2: can the gap to 90.11 be closed?

No. Round 2 ran the sequence models that never left the GPU queue in round 1, wider past-only
columns for the trees, and a blend. One more scoring of the same test file.

| Model | Test AUC, % [95%] |
|---|---|
| Round 1 headline | 88.92 [88.59, 89.23] |
| Sequence model from round 1, alone | 87.78 |
| Larger sequence encoder, alone | 88.50 |
| Trees with wider past-only columns | 89.05 |
| **Round 2 headline: 80% those trees, 20% the larger encoder, fitted on all 157,943 training rows** | **89.11 [88.80, 89.43]** |
| Labelled arm that looks past day 35, as published practice does | 89.64 [89.34, 89.95] |
| Best published number found | 90.11 ± 0.22 |

Paired gain of the round 2 headline over round 1: +0.20 points [+0.14, +0.25]. Zero of 2,000
resamples reach 90.11. Even the look-ahead arm is 0.47 below it.

Where the points came from, paired, in test AUC:

| Step | Gain [95%] |
|---|---|
| Wider past-only columns | +0.13 [+0.08, +0.18] |
| Fit on all training rows, 5 seeds | +0.04 [-0.00, +0.07] |
| Blend in the sequence encoder | +0.02 [+0.01, +0.04] |
| Let the model see activity after day 35 | +0.54 [+0.47, +0.62] |

The last row is the largest effect in either round, and an app cannot have it: at prediction
time the later activity has not happened. The neural models lost to the trees on their own.

Limits of round 2. The larger encoder reads day-35 context columns that round 1's sequence model
does not, so their 0.72-point difference is not a clean comparison of designs. Both GPU jobs
waited about 105 minutes in Kaggle's queue. A CPU fallback for the round 1 sequence model did not
finish one epoch in 98 minutes and was dropped.

## What was checked by the lead

- Every headline number recomputed from the saved per-row predictions with separate code: .7947,
  .7862, .7888, .7922 and .7714 for track 1 (422,170 correct calls for the headline); 88.92,
  87.97, 86.42 and the paired differences for track 2. For round 2, the 67,699 saved test scores
  recounted with separate code: 89.11, 89.05, 89.64, 88.50, 87.78, and again 88.92 and 86.42 for
  the round 1 arms. The models were not refitted by the lead.
- Published figures read from freshly fetched copies of the papers: .771, .767, .751, .740, .732,
  .713 in JEDM Table 6; 86.71 in AAAI Table 4; 90.11 ± 0.22 and 88.72 ± 1.84 in the preprint.
- Code read for leakage. Track 1: features are written before the current answer updates the
  learner's state; item statistics come from fitting learners only, out of fold for their own
  rows; the clock is the time the question was shown. Track 2: no event falls outside days 0 to 35
  of the course; the past-only context counts other enrolments' events strictly before the window
  ends; test labels sat in one sealed file whose hash the scoring job checks. Round 2: the saved
  truncation check was read. For six courses every event after the window was deleted and the
  columns rebuilt; only the four look-ahead columns moved, none of the headline's.
- Not rechecked: the 2,000-resample intervals (300 resamples gave the same ranges for two pairs
  in round 1; none were redone for round 2), and the two "not comparable" papers beyond the
  tables linked above.

## Compute

Free Kaggle kernels only, all private. Track 1: about 14 GPU minutes across two accounts, the
rest CPU. Track 2 round 1: CPU only, the GPU job never started. Track 2 round 2: 0.73 GPU hours
of a 10-hour budget on one account. No paid compute.

Code, protocols, hash trails and per-row predictions are on Tayyab's Mac under
`.local/research/2026-12-28/` (`behaviour-answers`, `behaviour-player`, `behaviour-player-2`).
They are not in Git: the folders hold benchmark-derived files whose terms were not cleared for
a public repository, and the study code has not been reviewed for one.

## What this means for the app

Measured: the method, on public data. Not measured: anything about Orbit's own learners.

Today the app records right and wrong, the wording answered, follow-ups, next-day reviews and
whether the hint was opened on a review. It does not record how long an answer took.

Proposal, not built, needs Tayyab's yes because it changes what is recorded and what people see:

1. Record time taken per answer (shown to answered), under the existing activity switch.
2. Add the 300-tree model as a new module beside the shipped scorers, with a test that its scores
   match the research model.
3. Use it in two places. Learner: among reviews that are due, put the one most likely to be missed
   first, and say why in words. Teacher: per section, "likely to get the next question right:
   about 6 in 10", beside the counts that exist today.

The catch: the benchmark model leans on question difficulty learned from thousands of learners.
The demo has two seeded students and a simulated class. Until a real class has answered, the
estimate runs on priors and behaves like a running average. A number shown to a teacher would
need the label "estimate, not yet checked on this class".

## Wording

Holds, as research results (the model is tested, not shipped):

- "On a public benchmark of 2.7 million answers from 22,589 school students, our learner model
  predicted whether the next answer would be right with an AUC of .79. The best method in the
  paper that set the benchmark scores .77. We reran that method on the same students: the gap is
  2.3 points, with a 95% interval of 2.2 to 2.4."
- "Reading how a learner answered (time taken, hints, retries) improved the prediction over a
  model that already knew what they got right and when: 2,173 more correct calls in 551,527."
  With the timing of each question counted as well, the gain over right and wrong alone is 3,301.
- "On a public dropout benchmark of 67,699 enrolments, our model of learner activity scored 89.1%
  AUC, against 86.7% published with the benchmark. It uses each learner's own clicks and nothing
  about who they are."
- "We tested whether pause and seek patterns help predict who stops coming. They did not. When
  and how often a learner shows up carried the signal."

Does not hold:

- "State of the art", "a record", "best published". Higher numbers exist on both datasets.
- "Orbit predicts what you will get wrong" or any number about Orbit's own courses. The app does
  not run these models and no Orbit learner was scored.
- "Behaviour signals greatly improve accuracy." Under one AUC point.
- "Orbit's model of player behaviour." Player actions added 0.05 points, with or without their
  order and timing.
- "Predicts where a learner is stuck." Not tested; no public benchmark allows it.

Pitch material names no model family, library or benchmark host: "a public benchmark from a US
tutoring system", "a public benchmark from a large course platform", "the published method".
