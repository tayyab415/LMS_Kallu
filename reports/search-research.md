# Can Orbit's search be made better? 28 December 2026

**Nothing I tested should replace the current search.** One idea is worth a follow-up: tell the learner when a closer match comes later in the lecture.
As a rule that hides results, it cut suggestions made before the topic had been taught by about half, on old and new questions. It also lost correct hits and missed one of its two frozen gates by one hit.
A second model beside the current one tied it on lectures and gained 0.018 nDCG on one of three typed-Hindi columns. That is too little for 53 MB and a second index.
Topics that are absent from the whole lecture remain unsolved.

Internal document, written by a research agent working in a scratch folder. Nothing from it is in the app. No paid service, hosted model or cloud machine was used. There is no transcript text here.

The prototype code, protocol, freeze file and outputs are not in Git. They sit in the ignored folder `.local/research/2026-12-28/search-sota/` on the Mac that ran them. Paths below such as `proto/…` refer to that folder. The main session did not rerun this study: its numbers are the agent's, and it recommends no change to the app.

## 1. Measured results

Hit: one of three shown passages contains the whole evidence interval. "Early": the app shows something one second before the topic starts. "Absent": it shows something for a topic the lecture never covers. Lower is better for early and absent. Intervals are paired 95% bootstraps over questions, 10,000 draws, seed 18122026.

### Baseline reproduced
The pause study replays exactly: 120 development and 240 test trials. My scorer gives the same counts as the saved ones for the current search (test: 60/96 hits, 59/96 early, 25/48 absent).

**The long-lecture test could not be re-scored.** Its question labels are not on this Mac or in any Git ref; only totals are saved (31/48 hits, 47/48 early, 21/24 absent). I wrote 72 new questions for the same four lectures. Counts below are not comparable with those totals.

### Bed 1: pause test, 8 lectures (repeat measurement; this split was scored on 18-19 December)
| Method | Hits, 2 min after | Early | Absent, at end | Absent, at half time | Hits, 30 s after |
|---|---|---|---|---|---|
| Current | 60/96 | 59/96 | 25/48 | 17/48 | 59/96 |
| Look-ahead | 56/96, -4.2 pp [-8.3, -1.0] | 30/96, -30.2 pp [-39.6, -20.8] | 25/48 | 11/48, -12.5 pp [-22.9, -4.2] | 53/96, -6.3 pp [-11.5, -2.1] |
| Blend | 59/96, -1.0 pp [-5.2, +3.1] | 59/96 | 25/48 | 17/48 | 59/96 |
| Both | 55/96, -5.2 pp [-11.5, +1.0] | 27/96, -33.3 pp [-42.7, -24.0] | 25/48 | 10/48 | 53/96 |

### Bed 2: fresh holdout, 4 long lectures (protocol and labels hashed first, scored once)
| Method | Hits, 2 min after | Early | Absent, at end | Absent, at half time | Hits, 30 s after |
|---|---|---|---|---|---|
| Current | 26/48 | 35/48 | 6/24 | 4/24 | 29/48 |
| Look-ahead | 24/48, -4.2 pp [-10.4, 0.0] | 19/48, -33.3 pp [-47.9, -20.8] | 6/24 | 4/24 | 25/48, -8.3 pp [-16.7, -2.1] |
| Blend | 28/48, +4.2 pp [-4.2, +12.5] | 35/48 | 6/24 | 4/24 | 29/48 |
| Both | 26/48, 0.0 pp [-10.4, +10.4] | 17/48, -37.5 pp [-52.1, -25.0] | 6/24 | 4/24 | 25/48 |

### Frozen gates
| Candidate | Gate | Result |
|---|---|---|
| Look-ahead | Early interval below zero on both beds; at most 3 of 96 and 2 of 48 hits lost | **Fail.** Early passes twice. Hits lost: 4 of 96 (fail), 2 of 48 (pass) |
| Blend | Hits rise with an interval above zero on one bed, fall on neither | **Fail.** No interval above zero, one hit lost on bed 1 |

### Typed Hindi: rebuilt IndicQA/MIRACL test, 635 sealed questions, 50,953 passages (repeat measurement; opened 21 December)
Settings were chosen on 417 tuning questions and hashed before this run. nDCG@10:
| Question form | App encoder | + Orbit key layer | + second model | Second model minus Orbit layer |
|---|---|---|---|---|
| Devanagari | 0.635 | 0.723 | 0.727 | +0.004 [-0.005, +0.012] |
| Typed Roman Hindi | 0.502 | 0.688 | 0.691 | +0.003 [-0.007, +0.013] |
| Mixed | 0.616 | 0.634 | 0.652 | **+0.018 [+0.009, +0.027]** |

The second model alone scored 0.491 / 0.289 / 0.416. I set no ship gate for this table in advance, only the selection rule. The key layer runs in evals, not in the app, and the app searches English captions, so the mixed gain has no feature to land in today.

### After scoring: descriptive only
Counts I looked at after both beds were open. They suggest what to build next and prove nothing.

**Label instead of hide.** Keep today's passages and add a "closer match later" line when the rule fires. No hits are lost. The line would appear in:
| Situation | Bed 1 | Bed 2 | Meaning |
|---|---|---|---|
| Topic not taught yet | 57/96 | 29/48 | Correct |
| Of those, app is silent today | 28/37 | 13/13 | Replaces a bare "no match" |
| Topic taught 2 min ago | 8/96 | 5/48 | Misleading |
| Topic taught 30 s ago | 12/96 | 9/48 | Misleading |
| Topic never covered, at half time | 21/48 | 9/24 | **Wrong if worded as a promise** |

- **A stricter score floor is worse.** Matching look-ahead's early count that way leaves 41/96 hits against 56/96 on bed 1, and 16/48 against 24/48 on bed 2. It does remove more absent-topic suggestions (9/48 and 3/24).
- **The app's Hinglish step.** The app turns Hinglish into English words before searching; the tables above do not. With that step, the 16 answerable Hinglish holdout questions give 8 hits and 13 early now, and 8 hits and 6 early with look-ahead.
- **Cost.** The rule plus ranking takes under 0.03 ms per search in the prototype. Embedding a question takes about 47 ms.

### Dropped on development data (4 lectures, 48 answerable, 24 absent; current search: 25 hits, 32 early, 13 absent)
| Idea | Result |
|---|---|
| Score floor adjusted by a query cohort | AUC for early .639-.658, for absent .600-.636. The plain top score gives .664 and .641 |
| Show only when two encoders agree | 22 hits, 27 early, 6 absent at the loosest setting; 15 hits at the tightest |
| Add keyword-key score | 24-27 hits; not pursued |
| Second model blended, 123 other lecture questions | 72 hits before, 72 after |

A cross-encoder reranker was tested earlier in the repo (`evals/relevance`): it tied at 25/48 and added a median 376 ms. I did not repeat it.

## 2. Research

"Comparable" means the same questions, corpus and metric as ours. **None of these is**, so this report makes no state-of-the-art claim.

| Topic | Published result | Source | Against our tests |
|---|---|---|---|
| Romanized Indic retrieval | 421 Tamil, Telugu and Hindi queries. BGE-M3 nDCG@10: native .665, romanized .427, English .570. mE5-large: .655, .390, .548 | [2612.23682](https://arxiv.org/abs/2612.23682) | Closest in kind. Different languages, queries and corpus; I found no public test set |
| Closing that gap | Fusing romanized, transliterated and LLM-English queries: .509, closing 34.4%. Without the LLM: .457, 12.5%. Rule-based transliteration, gated: .385, below doing nothing | same | The best recipe needs an LLM per query, which breaks our laptop-only limit |
| Small Indic encoder | Roman-to-native R@1 .931 on Dakshina; BGE-M3 .534 | [indic-e5-small card](https://huggingface.co/cidcodes/indic-e5-small) | Self-reported word matching. It did not carry over: .289 on our typed questions |
| Code-switched retrieval | Drops of up to 27%; vocabulary expansion only partly helps | [2604.17632](https://arxiv.org/abs/2604.17632) | Other language pairs, not Hinglish |
| Lecture moments | 52.3 h, 902 queries. nDCG@10: BM25 .55, text encoder .64, multimodal plus reranker .84 at about 1.55 s on an A100 | [2512.00360](https://arxiv.org/abs/2512.00360) | Searches a whole course with no pause; needs a GPU |
| Lecture timestamps | EduVidQA, n=269, top 5, within 30 s: dense .402, plus BM25 .442, plus summary prior .457 | [2609.01846](https://arxiv.org/abs/2609.01846) | Looser hit rule, more passages, no pause |
| Abstaining on scores | Calibrated linear confidence: 37.4 average nAUC; top score alone 27.5; top-two gap 21.5 | [2402.12997](https://arxiv.org/abs/2402.12997) | Reranking sets, different metric. Our cohort version did not help |
| Abstaining in RAG | Confident-wrong rate 39.5% to 20.6% at 50% coverage | [2609.22056](https://arxiv.org/abs/2609.22056) | Answers multi-hop questions |
| Better retrieval, worse refusal | Rewriting plus reranking lowered correct abstention for all 12 models tested | [2610.28340](https://arxiv.org/abs/2610.28340) | Supports measuring refusals apart from hits |
| Asked before the evidence | Defines the task and penalises early answers | [2603.08620](https://arxiv.org/abs/2603.08620) | Same problem as our "early" case, with video models. I read a search summary only |

I found no published method for our exact case: a recorded lecture, a pause, and later captions already on disk.

## 3. Candidates, by expected gain per unit of complexity

1. **Look-ahead.** If the best passage centred after the pause beats the best finished passage by more than 0.01 cosine, a closer match lies ahead. No new model or index. It uses one fact about the unseen part of the lecture, which departs from the repo's rule of scoring only visible passages. It cannot work for live classes.
2. **Blend.** Rank by the app encoder plus 0.2 x indic-e5-small. Adds 53 MB and a second index.
3. **Second model on typed Hindi.** The same model beside the key layer.

indic-e5-small: MIT licence, revision `ffd733c5a6bf7176ac423d683da51a1fae3462a8`, 47M parameters, 3.5 ms per query on this Mac.

## 4. Recommendation

- **Keep** the current ranking and score floor.
- **Drop** the blend, second model, cohort floor, encoder agreement and hide-the-results rule.
- **Consider** the look-ahead label, off by default. The owner must first accept showing one hint about unseen material. Then test it on new questions, ideally labelled by someone else, with a limit on wrong labels for never-covered topics set in advance.
- **Recover or rebuild the long-lecture labels.** Until then nobody can re-score 31/48, 47/48 or 21/24 on this Mac.

## 5. Patch plan for the label (branch `pr2-mvp-upgrade`, read at `82fb412`)

A sketch of step 1 agrees with the frozen prototype on 192/192 holdout trials (`proto/sketch.py`). It has not been run in the app.

1. `learning/lectures.py`: add `LectureSearch.comes_later(query, until, margin=.01)`. It reuses the cached query vector and returns only true or false. Add `Pack.comes_later`; the BM25 fallback returns false.
2. `learning/server.py`, `/api/find` (line 266): call it with the same glossed phrase and `until`, inside the existing `try`. Add `later` to the JSON for recorded lectures only.
3. `web/discovery.js`: when `found.later` is true, show the new line above the hits, or in place of `search.status.noneHere`.
4. `web/strings/en.js` and `web/strings/hi.js`: add `search.status.later`. Suggested English: "A closer match may come later in this lecture." Do not write "This is covered later"; at half time the rule fired for 30 of 72 topics that are never covered.
5. `tests/test_lectures.py` and `tests/test_scoped_search.py`: hits are identical with and without the flag; no later text or timestamp appears in the response; the flag is false at the end, before any passage has finished, and in fallback mode.
6. `evals/pause/`: add the flag's five counts from section 1.

## 6. Reproduce

Run from the archived folder. The commands read caches in the repo's `.local/` and rewrite only files under `out/`. Two of them need a checkout of the lectures branch beside the folder (`lectures-branch/`) and the second model's files, which were not archived.

| Number | Command |
|---|---|
| Frozen files unchanged | `grep -E "^[0-9a-f]{64}" FREEZE.txt \| shasum -a 256 -c -` |
| Baseline replay, 120 + 240 trials | `(cd lectures-branch && python3 -B -m evals.pause.run verify --replay)` |
| Development counts | `python3 -B proto/evaluate.py pause-dev` |
| Bed 1 | `python3 -B proto/evaluate.py pause-test` |
| Bed 2 | `python3 -B proto/evaluate.py holdout` |
| Typed Hindi | `python3 -B proto/typed.py test` |
| Label counts, stricter floor, Hinglish step | `python3 -B proto/posthoc.py pause-test` and `python3 -B proto/posthoc.py holdout` |
| Patch sketch, 192/192 | `python3 -B proto/sketch.py` |

## 7. Limits

- I wrote both the method and the holdout questions. The labels were fixed before scoring, but nobody else checked them.
- Bed 2 has four lectures and bed 1 has eight. The early drop also holds when resampling lectures: [-50.0, -16.7] pp and [-43.8, -17.7] pp.
- Bed 1 and the typed-Hindi split had been opened before. Only bed 2 is fresh.
- The desktop GPU was unreachable, so no larger model was tried.
- Lecture captions are MIT OpenCourseWare and NPTEL, CC BY-NC-SA 4.0. They stay in `holdout/` and must not go into a commit or a pitch.
