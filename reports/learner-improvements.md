# Which improvements earned a place in Orbit?

Internal evaluation, 19 December 2026. [Open the local demo](http://127.0.0.1:8765/) · [Setup](../README.md) · [Compare the results](learner-results.html) · [Earlier evaluation](learner-evaluation.md) · [Research and market sources](../research_notes/december-experiments.md)

**Keep reviewed teaching material, show the source before a jump and use the learner’s own choices to decide what comes next.** The app can do this locally. Automatic drafting still makes substantive mistakes. Search across unedited lectures still misses too many precise moments.

## Why 11 of 36 passed

The original score counted **activities that both AI reviewers thought worth showing**. Eighteen teaching points each called for a question and a worked explanation. The source checks caught format and timing errors. They could accept a perfectly quoted sentence followed by weak teaching.

- Both readers passed 9 of 18 questions and only 2 of 18 explanations. Most weak items repeated the example, changed a number or told the learner the rule again without showing how it affects a decision.
- Of the 25 that missed, 12 were weak to both readers, 10 split the readers, two were wrong and one was missing. One quiz treated sin(π/3) as zero, leaving no correct choice. The other described a correct denominator as an error. [Original rows and diagnosis](../evals/transfer/README.md)
- Deliberate editing helped. When two reviewers who cleared the calibration test independently reread the original and edited versions, they passed 13 and 35 respectively on those same 36 opportunities. These were **known cases with editorial work**. Their judgement on the originals differed from the first pair. [All three readings](../evals/clinic/README.md)

### What changed on new material

We asked a separate solver to work the proposed problem without seeing the key. We tested a second approach that contrasts two plausible explanations when the first author cannot supply an activity. Missing activities still count against each method. All scores below require both reviewers to pass the activity.

| Fresh opportunity set | Original | Best planned alternative on that set | Decision |
|---|---:|---:|---|
| [Further lessons from both teachers](../evals/transfer/README.md) | 6/36 | 3/36 for multiple drafts and selection | Discard this change. |
| [New examples and six further lectures](../evals/workshop/README.md) | 8/36 | 19/36 for author plus solver | Better explanations, 12 blanks. |
| [New subjects and workplace examples](../evals/secondpass/README.md) | 4/36 | 27/36 for author plus solver, 30/36 after filling blanks | Keep for editorial work only. |

Compare **within a row**. The final combined method passed 16 questions and 14 explanations. The fallback added three passes against a requirement of four. At least one reviewer flagged three of its activities as wrong. It also returned material for two of twelve requests where there was nothing to teach. At an estimated 40 seconds per section at the median, it is too slow for a pause. These tests have no human teacher ratings or student outcomes.

## What works when someone pauses

1. **A particular error gets a particular explanation.** Both wrong choices on every first and second question now have distinct feedback linked to the source. We verified 216/216 paths through the app. The [blind checks](../evals/profiles/README.md) prompted 20 hint edits and three changes to later questions. A separate [arithmetic check](../evals/arithmetic/README.md) recomputed 30 supported templates and diagnosed 30 deliberately broken copies. This covers those templates only.
2. **The existing lesson becomes a short replay on demand.** All 54 sections returned an 18-second captioned clip. Median time to make one on this Mac was 0.52 seconds, with 0.71 seconds at the 95th percentile. These [timings](../evals/profiles/replays.json) cover assembling existing footage and reviewed captions. The experimental illustrations stay in [internal examples](../evals/examples/). The user never waits for a new animation to be drawn.
3. **A different question is available a day later.** First attempts, immediate follow-ups, later reviews and hint use are recorded separately. The [216 later submissions](../evals/profiles/later-flow.json) covered every topic and rejected 216 stale submissions from other tabs. The 24-hour interval is a product choice. A correct open-book response cannot establish independent mastery.

## Retrieval

[YouTube Ask](https://support.google.com/youtube/answer/14110396?hl=en), [Vacademy](https://vacademy.io/features/ai-doubt-chatbot/) and [Sana](https://help.sana.ai/en/articles/188079-smart-reviews) document related question, source and review workflows. We used those workflows to set tests. We did not run a head-to-head vendor benchmark.

The [short-film index](../evals/find/README.md) combines narration, diagram descriptions and three sampled frames per chapter. It reuses a local [EmbeddingGemma 2](https://huggingface.co/google/embeddinggemma-2) text query for ranking and source previews. Both tests searched the same 18 films. The correct chapter appeared in the visible top three for **92/108** and **98/108** answerable questions. The second author saw the written picture notes. The two tests produced suggestions for **3/8** and **5/30** absent topics. Reversing the sampled frames gave almost identical scores. This is weak evidence for understanding motion.

The [preview check](../evals/excerpts/README.md) asked what a searcher would actually see. Among 98 requests where the intended chapter appeared, the readers agreed on 97 relevant previews, compared with 85 for always showing the diagram description. Earlier related suggestions were much weaker, just 5/52. The app says “Possible matches” and shows a source sentence or a labelled description. The [686-request replay](../evals/excerpts/runtime.json) preserved every ranking and verified 994 source lines. No future section appeared after a rewind. Median warm server time was 58 ms, excluding browser debounce and rendering.

**Unedited lectures remain experimental.** On 54 distinct recordings from Dr Gajendra Purohit and 3Blue1Brown we ran [three separate tests](../evals/lecture/README.md). In a 30-recording library, 31/108 searches found a passage within 30 seconds. On twelve different lectures, adding generated descriptions found 36/96 target times versus 31/96 for matched captions. A blind reviewer found a wrong field in 16/36 sampled descriptions. On twelve further lectures, a stricter cutoff reduced premature suggestions from 59 to 13 out of 96 but sacrificed 27 correct results. A [local reranker](../evals/relevance/README.md) tied the archive at 25/48 on development and added 376 ms. We retained the developer [caption tool](../scripts/recordings.py) and excluded these changes from learner search.

## Recommendations and storage

[New simulations](../evals/profiles/README.md) used 2,592 learners in twelve catalogues. Across the 1,676 profiles with an eligible stated interest, the mean share represented by the first three suggestions rose from **62.3% to 71.6%**. nDCG@3, which rewards putting future choices first, rose from .361 to .370. A popularity reference did better at .383 but frequently suggested courses without a reachable new lesson. The learner planner passed all 5,976 route checks. When goal and behaviour conflicted, the new score dipped from .443 to .438.

Three different historical checks limit the interpretation.

- [Canvas registrations](../evals/profiles/registrations.json) from [Canvas Network, Instructure, Inc.](https://doi.org/10.7910/DVN/1XORAL) contained no stated interests or playback signals. All 6,207 previously seen development rankings stayed identical, with 1,033 hits. We have no evidence that this new ranking change increases actual enrolment.
- [Open University resource use](../evals/pacing/README.md) showed that a trained model using personal history alongside cohort patterns predicted 4,513 of 6,520 next-week openings within three suggestions. Using the cohort alone gave 4,291. A resource opening differs from a course registration.
- [ASSISTments maths practice](../evals/knowledge/README.md) showed that individual answer history helped predict 53,876 first attempts by 821 unseen learners. Log loss fell from .595 for item difficulty to .544 for a logistic model. A recurrent neural model scored .547 and was less well calibrated. Lower is better. We used no external learner records or fitted weights in Orbit.

The local app keeps time ranges and settings in a compact profile and writes answers to [separate SQLite rows](../learning/storage.py). This reduces the data rewritten during playback. It has not demonstrated lower total disk usage or faster writes. A seek can change position. It cannot award watch time or a passed answer. The learner can hide a recommendation and can clear optional activity. Research reports and tests stay outside the learner server.

## How to check the work

Run `python3 -m evals.develop` to challenge changes on familiar examples. Run `python3 -m evals.verify` for the saved comparisons or add `--cached` for the original machine’s wider replay. The [setup guide](../README.md#developer-checks) lists the media, browser and test commands. Replaying a score checks reproducibility. A new performance claim needs unused material.

The next useful evidence would come from people. A subject teacher could first rate shuffled items, including the borderline ones. Then compare the same learners’ answers on genuinely different problems a week later, tracking voluntary help and missed follow-ups. Until that happens, the demonstrated outcomes are better navigation, more specific feedback and different recommendations.
