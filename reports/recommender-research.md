# Can Orbit's two recommenders be made measurably better?

Internal, 28 Dec 2026. Research pass and one prototype pass per recommender, run by a research agent in a scratch folder and then checked by rerunning its scripts. Protocols were written before scoring.

**What happened next.** The session-aware reranker is now in the app: [learning/session.py](../learning/session.py), with the study, protocol and a recount that reproduces all 41,175 test ranks in [evals/nextstep/session/](../evals/nextstep/session/README.md). The course-suggestion blend is not in the app. Its code and outputs are not in Git: they are kept outside the repository on the development machine, with the protocol and the freeze file. File names below such as `code/…` and `out/…` refer to that archive.

## Short answer

Yes for both, with caveats that matter.

| Recommender | Shipped | Best candidate | Paired difference, 95% over learners | Status of the split |
|---|---:|---:|---|---|
| Next activity, Stanford MOOC log, 41,175 test actions, 1,760 learners | MRR .6350, Recall@10 92.99% | Session-aware reranker: MRR .6692, Recall@10 93.82% | MRR +.0342 [+.0322, +.0363], Recall@10 +.83 pts [+.69, +.96] | Reused test period, third measurement |
| Same, with no new information | same | Strict reranker: MRR .6395, Recall@10 93.74% | MRR +.0045 [+.0031, +.0059], Recall@10 +.75 pts [+.63, +.87] | same |
| Course suggestions, Open University 2014B, 5,439 cases, 3,112 learners | nDCG@3 .4486, hit@3 66.8% | Blend of shipped rule and fitted trees: .4740, 68.4% | nDCG@3 +.0254 [+.0208, +.0299], hit@3 +1.60 pts [+.88, +2.32] | Seen split, repeat measurement |

Both baselines reproduce the saved numbers exactly. Zero hard violations in every run.

The session-aware model uses one fact the shipped model does not: how long since the learner's last action, in five coarse buckets. That is a different information set, so I report it as its own arm. It is still less than the published models get.

This report does not claim state of the art for either. Reasons are in the comparability sections.

## 1. Next-activity ranker

### 1.1 What is published

Task: rank all 97 activities for the next action, chronological 80/10/10 split, MRR and Recall@10.

| Method | MRR | Recall@10 | Source | Comparable to Orbit? |
|---|---:|---:|---|---|
| CSincere, 2023 | .630 | .912 | [Sun et al., Table 4](https://arxiv.org/pdf/2401.01243#page=19) | Same split and candidates. Batching, ties and time use not verifiable. Best published number I found. |
| SINCERE, WWW 2023 | .586 | .885 | [Ye et al., Table 3](https://arxiv.org/pdf/2305.03883#page=7) | Same as above |
| JODIE, HILI, DeePRed, as rerun by those authors | .465, .436, .458 | .765, .826, .532 | same two tables | Same as above |
| JODIE, original paper | none | none | [Kumar et al., Table 3](https://arxiv.org/pdf/1908.01207) | The paper ranks on Reddit, Wikipedia and LastFM. It uses the MOOC log only for dropout prediction. |
| DGNPP, 2025 | none | none | [arXiv 2508.13219, Table 1](https://arxiv.org/pdf/2508.13219) | Lists MOOC as a dataset. The results table has LastFM, Wikipedia and Reddit only. |
| TGN, DyGFormer | AP 89.15, 87.52 | | [Yu et al., Table 1](https://arxiv.org/pdf/2303.13047) | No. Link classification against one random negative, 70/15/15 split. |

Search on 28 Dec 2026: Hugging Face papers, web search, and the Semantic Scholar citation lists of [CSincere](https://api.semanticscholar.org/graph/v1/paper/arXiv:2401.01243/citations) (9 citing papers) and [SINCERE](https://api.semanticscholar.org/graph/v1/paper/arXiv:2305.03883/citations) (10). By title, none is a sequential-interaction model with a MOOC ranking table. One could not be checked: [DyBooster, 2025](https://doi.org/10.1016/j.eswa.2025.128080) is paywalled and has no public abstract. OpenAlex rate-limited me, so I did not repeat the earlier OpenAlex pass. No leaderboard exists for this task. Unindexed work can be missed.

One oddity. Orbit's own "what usually follows the last activity" control scores .486 on this test, per [evals/nextstep/README.md](../evals/nextstep/README.md). That beats every published baseline in those tables except SINCERE and CSincere. The published field on this log is thin.

### 1.2 Does their protocol match ours?

Split, candidate set and metrics match. Three things do not, or cannot be checked.

- **Time.** JODIE's public evaluation script projects the user embedding with the exact elapsed time to the query action ([lines 133 to 151](https://github.com/claws-lab/jodie/blob/master/evaluate_interaction_prediction.py)). CSincere encodes interaction timestamps ([equations 12 and 13](https://arxiv.org/pdf/2401.01243#page=10)). Orbit's shipped ranker sees no query time at all. An earlier Orbit diagnostic with exact query time scored .6590, per the same README.
- **Updates.** JODIE's script updates embeddings after every action and takes gradient steps during validation and test (lines 174 to 195). Orbit updates counts after each second and never refits trees. SINCERE and CSincere describe batch prediction. I found no public code for either, so their batch boundaries are unknown.
- **Ties.** JODIE counts only strictly closer items, which favours the truth on ties (lines 164 to 166). Orbit breaks ties with a fixed permutation. The two papers do not say.

All of these are transductive in the main: 1,550 of the 1,760 test learners also appear in the training period. 210 do not, and 124 of those first appear in the test period.

So the published .630 is context. It is never paired with anything here.

### 1.3 Candidates, ranked by gain per unit of complexity

1. **Session-aware reranker.** A second tree model reranks the first 24 items. It reads the shipped model's score, 20 shipped features, 35 new past-only features and 10 features built on a coarse return bucket: under 10 minutes, under 1 hour, under 8 hours, under 3 days, longer. A dashboard knows this bucket when it renders.
2. **Strict reranker.** The same model without the return bucket. Same information as the shipped ranker.

Considered and not built: a small GRU or SASRec score as an extra feature. It needs torch to train, the tabular model already sits above every published neural number on this log, and the timebox allowed one pass. Nothing needed a GPU.

### 1.4 What I measured

Baseline, reproduced by `code/mooc_baseline.py` with the exported trees in `content/pace.json`: validation MRR .639294 over 41,174 actions, test MRR .635019 with 19,204 / 31,640 / 38,290 of 41,175 at rank one, top three and top ten. Identical to `evals/nextstep/challenge/recount.json` and `lock.json`.

Tuning used train rows and the first half of validation. Selection used the second half of validation, 20,587 actions. I compared 48 settings there, 24 from the original grid and 24 from amendment A1, written before any test run. All 48 are in [the selection table](../evals/nextstep/session/study/mooc_selection_table.md). The losers, briefly:

- Fitting the second stage on train rows only lost to the shipped ranker in the strict arm at every setting, down to −.0114 MRR at 900 rounds. The shipped score is optimistic on train-period rows.
- Fitting on early validation only (A1) did not beat train plus early validation.
- Strict at 16 items gained at most +.0019 [+.0002, +.0037]. The new past-only features add little on their own.
- More than 300 rounds did not help beyond noise. The one rise was +.0001 (session arm, 16 items: .6726 at 300 rounds, .6727 at 600).

Test, one pass, frozen models, 41,175 actions, 1,760 learners, 2,000 learner resamples:

| Method | MRR [95%] | Rank one | Top three | Top ten | MRR vs shipped | Recall@10 vs shipped |
|---|---|---:|---:|---:|---|---|
| Shipped | .6350 [.6287, .6411] | 19,204 | 31,640 | 38,290, 92.99% | | |
| Shipped trees on first 24, no refit (A2) | .6376 [.6313, .6436] | 19,289 | 31,739 | 38,508, 93.52% | +.0025 [+.0021, +.0030] | +.53 pts [+.45, +.62] |
| Strict reranker | .6395 [.6331, .6457] | 19,379 | 31,874 | 38,598, 93.74% | +.0045 [+.0031, +.0059] | +.75 pts [+.63, +.87] |
| Session-aware reranker | .6692 [.6634, .6754] | 21,133 | 32,703 | 38,631, 93.82% | +.0342 [+.0322, +.0363] | +.83 pts [+.69, +.96] |

Other paired facts from the same pass, in `out/mooc_test_extra.json`:

- Strict minus the width-only row: +.0020 MRR [+.0006, +.0034]. So more than half of the strict gain is the wider shortlist.
- Session-aware minus strict: +.0297 MRR [+.0278, +.0318], and 829 more top-three hits. Recall@10 does not move: +.08 pts [−.00, +.16].
- Cold starts explain the width effect. Learners with no history hit the top three 18 times of 124 under the shipped ranker and 104 of 124 with 24 items. New learners nearly all start at the same activity, and by the test period that activity has dropped out of the first 16.
- First visits in the top three: 11,950 of 15,982 shipped, 12,643 session-aware. Repeats: 19,690 of 25,193 shipped, 20,060 session-aware.

Hard constraints: every list is a full permutation of the 97 activities by construction, since the reranker only reorders a prefix of the shipped order.

### 1.5 What is and is not comparable

- Both picks have learner intervals above .630 and .912. The strict pick's lower bound is .6331.
- This is the third model family scored on these 41,175 rows. No untouched period exists in the file. Selection never touched test, but the number is a repeat measurement.
- The intervals cover learner variation in one log. They do not cover refitting or my choice among 48 settings.
- The session-aware arm reads a coarse query-time fact. The shipped protocol forbids query time, so compare it with the published numbers, which use exact time, and not with the strict arm as if they were the same game.
- In the log the bucket comes from the click time. A dashboard knows the render time. The two differ when a learner sits idle on the page past 10 minutes and then clicks.

Wording I would stand behind: "above the best published result we found on this log, on a reused test period". Not "state of the art".

### 1.6 Ship or drop

- **Shipped on 28 Dec: session-aware reranker.** The owner asked for the measured gain to go into the product, which settles the condition below: time since the last visit, in five bands, is allowed input. The agent's note at the time: The gain is large and survives the frozen test. A standard-library scorer reproduces LightGBM on 9,600 scores with a maximum difference of 0.0 and the same order on 400 of 400 lists (`out/mooc_session_portable_check.json`, 300 trees, 1.3 MB). The condition: decide that "time since last visit at render" is allowed product input. The earlier protocol said no.
- **Drop: strict reranker.** +.0045 for a second model and 35 features is a poor trade.
- **Drop for the app, optional for the benchmark: wider shortlist.** The dashboard ranks one next lesson per enrolled course, so its list never reaches 16 items and the width changes nothing a learner sees. With no history the app keeps its ordinary order anyway.
- **Not measured, as before:** app accuracy. The demo has a single local profile and no cohort counts. The log has 7,047 learners. The training period has 6,708 learners and the rows up to the middle of validation have 6,830; all of them feed the visit counts. The trees were fitted on samples of those rows: 79,350 actions by 6,379 learners for the first ranker, and 59,140 actions by 6,072 learners for the second look.

## 2. Course suggestions

### 2.1 What is published

| Benchmark | Best number found | Protocol | Source | Comparable? |
|---|---|---|---|---|
| Open University data, next resource in a module | none | | [dataset paper](https://doi.org/10.1038/sdata.2017.171), [UCI 349](https://doi.org/10.24432/C5KK69) | The search found only dataset pages. Orbit's task on this data is home-made. No published number exists to compare with. |
| MOOCCube, next course | HR@10 .5140, NDCG@10 .2816, HHCoR | Last course as target, 99 random negatives | [IJCAI 2024, Table 1](https://ijcai.org/proceedings/2024/232) | No. Sampled negatives, course enrolments, no cohort calendar. |
| MOOCCourse, XuetangX | HR@10 .8351, NDCG@10 .5635, HHCoR. HRL baseline .8061, .5216 | same | same table | No, same reasons. |
| MOOCCubeX subset, 632 courses | HR@10 .818, NDCG@10 .524 | The page gives two protocol descriptions. I could not confirm which applies. | [Applied Sciences 2025](https://www.mdpi.com/2076-3417/15/18/10024) | No. |

The IJCAI columns were read from a flattened HTML table, so check them against the PDF before quoting. The AAAI 2019 HRL paper page blocked automated reading.

The closest public task to "suggest a next course" is next course on MOOCCube under leave-one-out. I do not recommend chasing it. The repo already rejected MOOCCubeX on licence and size ([evals/nextcourse/README.md](../evals/nextcourse/README.md)), the published numbers rank against 99 sampled negatives, and none of it has the calendar and cohort that drive the Open University result. The fair comparison for this recommender stays internal: paired, same cases, same pool.

Methods that could beat the shipped rule and still run in numpy: fitted trees or a logistic model over contract features. The repo already holds both, in the pacing study. Neural sequence models are the published norm on MOOCCube. The pacing study's history-swap control suggests most of the personal signal here is already captured by 18 hand-built features, so I did not try one.

### 2.2 The gap the repo already knew about

`learning/cohort.py` scored .4486 on 2014B. The pacing study's trees scored .4663 there. Those were separate runs and never paired. The saved tree files in `evals/pacing/models/` were refitted with 2014B included, so they cannot be scored on 2014B. I refitted on the earlier runs with the repo's own `evals/pacing/fit.py` functions and seed.

### 2.3 Candidates

1. **Blend.** Rank the shipped pool by `log(shipped blended share) + b × tree score`. `b` came from out-of-fold scores: leave one module out across the 4,498 fit cases.
2. **Fitted view alone.** Rank the shipped pool by the tree score.

Both use `cohort.rows` for the pool and `cohort.pick` for the choice, so eligibility is the shipped code's. Both switch on only when the catalogue has a calendar, meaning `state.context.week` and at least one `planned_week`. Otherwise the call goes to `cohort.recommend` unchanged.

Not pursued: beating the population reference on simulated catalogues. The recs2 README's own follow-up puts 24.1% of the simulated future in courses the app refuses to suggest. The cold-start gap inside the pool is .038 on at most one learner in nine, so about .004 overall, against an interval half-width of .013 over 12 catalogues. That is not detectable without roughly ten times more catalogues, and the eligibility rule is not for trading.

### 2.4 What I measured

Out of fold on the fit runs, nDCG@3 over 4,498 cases:

| Shipped rule | Trees alone | b = .25 | b = .5 | b = 1 | b = 2 | b = 4 |
|---:|---:|---:|---:|---:|---:|---:|
| .4515 | .4385 | .4637 | **.4638** | .4621 | .4557 | .4489 |

Trees alone lose to the hand-set rule when they have not seen the module. I froze b = .5, then ran 2014B once.

2014B, 5,439 cases, 3,112 learners, 1,000 student-grouped resamples:

| Method | nDCG@3 [95%] | hit@3 | Hits | vs shipped, nDCG@3 | vs shipped, hit@3 |
|---|---|---:|---:|---|---|
| Shipped `learning.cohort` | .4486 [.4378, .4588] | 66.78% | 3,632 | | |
| Trees alone, shipped pool | .4664 [.4555, .4760] | 67.49% | 3,671 | +.0178 [+.0106, +.0246] | +.72 pts [−.26, +1.73] |
| **Blend, b = .5** | **.4740** [.4629, .4841] | 68.38% | 3,719 | **+.0254 [+.0208, +.0299]** | +1.60 pts [+.88, +2.32] |
| Pacing trees, own pool, reproduction | .4663 | 67.48% | 3,670 | +.0177 [+.0105, +.0246] | |
| Pacing logistic, own pool, reproduction | .4610 | 66.59% | 3,622 | | |

- Shipped reproduces the saved .4486 and 3,632 hits. The refitted trees and logistic model reproduce the pacing study's .4663 and .4610.
- Blend minus trees alone: +.0076 [+.0026, +.0130].
- The blend leads the shipped rule in all six modules. CCC has no fit run: .3902 against .3625. Trees alone lose in FFF, .4497 against .4642.
- Hard violations: 0 invalid slots, 0 exceptions, 0 cases where the pool differs from the case's candidates, for every method.
- No calendar, no change: identical lists on 540 of 540 simulated development profiles. The Canvas replay sets `planned_week` to None on every course (`evals/recs2/canvas.py` line 66), so it takes the unchanged path. I did not run Canvas.

### 2.5 What is and is not comparable

- 2014B is a seen split for both parents. The cohort rule was scored there once, and the pacing study chose trees over logistic there. This is a repeat measurement.
- Five of the six 2014B modules also appear in the fit runs.
- The 2014J final split was never loaded here. It is not untouched: the pacing study scored on it once (6,520 cases). A run for the blend would be its second use, and that is the owner's call.
- An item is a page in a module, not a course. Nothing here measures learning.

### 2.6 Ship or drop

- **Ship candidate: the blend**, behind the calendar check. It beats the shipped rule and the trees, and it cannot move catalogues without a calendar. Before calling it shown, score it once on the final split.
- **Drop: trees alone.** Worse out of module, and the hit@3 interval includes zero.
- **Drop as a goal: beating the population reference on simulated catalogues.**
- Reminder: the demo catalogue carries no signals and no calendar, so neither the shipped cohort path nor this one runs in the demo today.

## 3. Reproduce

Next activity: `python -m evals.nextstep.session.score` replays the log through the shipped files and rebuilds three rows of the table in section 1.4 (shipped, width only, session-aware). It needs the Stanford log at `.local/nextstep/mooc.csv` ([source](https://snap.stanford.edu/jodie/mooc.csv), SHA-256 pinned in `evals/nextstep/stream.py`). `python -m evals.nextstep.session.recount` recomputes the same rows from the saved ranks and needs no log. The strict row is not shipped, so neither command rebuilds it; its ranks are in the archived study outputs.

Course suggestions: from the archived folder, `python3 code/oulad_eval.py heldout` after removing `out/oulad_heldout.started`, and `python3 code/oulad_eval.py sim`. They read the repository through `ORBIT_REPO` and the Open University cache through `OULAD_CACHE`. Rerun on 28 Dec by the main session: shipped .4486, blend .4740, 540 of 540 simulated profiles identical.

## 4. What it would take to ship the blend

Keep `learning/cohort.py`, `routing.py`, `suggestions.py` and `recommend.py` byte-identical. Then `evals/recs2/freeze.json`, `evals/profiles/rank-freeze.json`, `evals/profiles/registrations.json` and `evals/pacing/lock.json` stay valid.

1. A new module beside `learning/cohort.py` that ports `code/cohort_fitted.py`. The features in `evals/pacing/features.py` use numpy, and the app's `requirements.txt` has no numpy. Either port `Snapshot` to plain Python or import numpy lazily and fall back to `cohort.recommend`.
2. A tree file fitted on the 2013 runs only (`out/oulad_tree_inner.json`). `evals/pacing/models/personal.json` also saw 2014B.
3. `reason()` still comes from `cohort.py`. Nobody has checked that its sentence stays true when the trees carry a pick.
4. A new eval folder with protocol, freeze and results, and tests modelled on `tests/test_cohort.py`: no calendar means identical lists, pool equality, determinism, no input mutation.
5. Then one run on the 2014J final split. The pacing study has scored on that split once already. Using it again is the owner's decision.

## 5. Not verified

- No fresh holdout for either result. Both headline numbers are repeat measurements on seen splits.
- No app-level effect for either. The demo has no cohort feed, no signals and no calendar.
- The session-aware bucket in a real dashboard, where render time and click time differ.
- Canvas was not run. It takes the unchanged path by construction.
- Published tie and batch rules for SINCERE and CSincere. One citing paper unread.
- The IJCAI table columns, read from flattened HTML.

## 6. Sources and terms

| What | Source | Revision | Terms |
|---|---|---|---|
| Stanford MOOC log, 41 MB | https://snap.stanford.edu/jodie/mooc.csv | SHA-256 `5e296790…1df15a`, Last-Modified 14 Jul 2019. Same pin as the repo. | No explicit licence on the download page. The repo's rights caveat stands. |
| LightGBM, used to fit only | PyPI wheel `lightgbm-4.6.0-py3-none-macosx_12_0_arm64` | 4.6.0 | MIT |
| Open University data | the repo's pinned archive, dev split only | see `evals/nextcourse/README.md` | CC BY 4.0 |
| Papers and the JODIE script | URLs in sections 1 and 2 | fetched 28 Dec 2026 | read only |
