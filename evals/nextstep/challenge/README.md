# Past timing and the next activity

Internal, 21 December 2026. [Selection rule](PROTOCOL.md) · [Validation and hashes](lock.json) · [Test](scores.json) · [Independent recount](recount.json)

## Result

The selected model exceeded both point estimates in [Sun et al., Table 4](https://arxiv.org/pdf/2401.01243#page=19). The published MRR lies within our learner bootstrap interval. The paper used different software and may have refreshed lists at different times. These results do not establish a world record.

| Method | MRR | Top three | Recall@10 |
|---|---:|---:|---:|
| Published CSincere | .630 | — | 91.2% |
| [Earlier Orbit](../recount.json) | .62097 | 31,026 / 41,175 | 92.74% |
| [Orbit with past timing](recount.json) | .63502 | 31,640 / 41,175 | 92.99% |
| [List held until the learner acts](recount.json) | .63402 | 31,596 / 41,175 | 92.90% |

Both challengers only use past information. The first reached .63735 validation MRR. The second reached .63929 with 580 rounds and won selection. The final run matched 19,204 actions at rank one and 38,290 in the first ten. The 95% intervals from resampling 1,760 learners were .62872 to .64110 for MRR and 92.55% to 93.40% for Recall@10. They reflect variation within this one activity log. They exclude retraining and model selection uncertainty.

Against our earlier model on the same rows, MRR rose .01405 [95% interval .01241, .01567] and Recall@10 rose .257 percentage points [.149, .366]. There were 614 more top-three matches. These comparisons use per-learner pairing. The published results do not support pairing.

Of the 15,982 first visits to an activity, 11,950 were in the first three (74.8%). For repeats the count was 19,690 of 25,193 (78.2%). The cold start remains weak at 18 of 124 (14.5%). The app keeps its ordinary ordering when it has no usable history.

The [audit](recount.py) rebuilt the targets from the CSV, checked every 97-item permutation and independently recounted both sets of recommendations. The exported tree computations matched native scores for every reranked candidate. All 412 sampled validation rankings matched the Python scorer used by the app. [The slide](../../../pitch/orbit-activity-results.pdf) uses the main result. Keep the [source rights caveat](../README.md) with the internal record.

## Which comparison is credible?

[Stanford’s MOOC log](https://snap.stanford.edu/data/act-mooc.html) records actions on 97 course activities. The [JODIE release](https://snap.stanford.edu/jodie/) has 411,749 actions. The papers by [Ye et al., Table 3](https://arxiv.org/pdf/2305.03883#page=7) and [Sun et al., Tables 3 and 4](https://arxiv.org/pdf/2401.01243#page=19) rank a learner’s next activity with a chronological 80/10/10 split. Sun et al. report .630 MRR and .912 Recall@10. They describe batch prediction. Their exact tied-time policy, evaluation batch boundaries and per-event predictions are unavailable here.

The search through 21 December 2026 included full-text paper searches, Hugging Face papers, and the [SINCERE](https://api.openalex.org/works?filter=cites:W4367046753,to_publication_date:2026-12-21) and [CSincere](https://api.openalex.org/works?filter=cites:W4387164576,to_publication_date:2026-12-21) citation lists. The [2025 DGNPP paper](https://arxiv.org/pdf/2508.13219#page=10) mentions MOOC but gives no MOOC column in its main table. [DGS](https://www.dcc.fc.up.pt/~pribeiro/pubs/pdf/ahmad-tmlr2024.pdf#page=16) uses 60/20/20. [TGRank](https://github.com/susheels/tgrank/blob/8eebe49b8dd2fe022a3af9be873cef638e00ec2f/train_eval/evaluation.py) ranks a different candidate set. The literature search can miss unindexed or unpublished work. There was no official leaderboard submission.

## Method

We already knew aggregate results for the [earlier model](../README.md) on the same 41,175 test actions. The test measures improvement on that public benchmark. It is no longer a fresh holdout. Only validation selected the new weights. The first 329,400 events supply training. We use every fourth event after the first 12,000 to fit the trees. All earlier actions update counts after their second ends. The next 41,174 actions determine which model to export.

The [first challenger](../../../learning/pace.py) estimates which paths learners take after short and long gaps in their past visits. The second also counts several actions within one second against the same earlier history. Both use a fixed permutation to break ties, score all 97 activities and rerank the first 16. Neither sees the next click time or attributes, dropout status or the numerical order of lesson IDs. The immediate version saves a list at the test boundary and refreshes it only when that learner acts. The main version can use intervening past activity from other learners.

## What reaches the learner

The [dashboard](../../../learning/nextstep.py) uses viewing times only when activity is enabled. The local server records the time of a watch update. Consecutive watch updates in one lesson count as a single visit. Three timestamped visits across at least two lessons and a previously visited eligible option are needed to use the new scorer. Earlier profiles retain the sequence fallback until enough visits accumulate. Turning activity off clears the history. Course plans, grades, interests and the separate new-course ranking stay unchanged. The six-course demo has no cohort feed. The offline test measures behaviour on a public course log. It does not establish app accuracy, enrolment prediction or better learning.

## Reproduction

Use the [original environment and verified input](../README.md). Keep the original predictions in the ignored cache for the paired audit. On a clean replay, create the working folder and run the commands below from the project root. The lock includes the exported trees. The original selection command was `python3 -m evals.nextstep.challenge.score freeze`. It refuses to replace an existing lock. On this checkout use the recount alone to verify saved rankings. The test refuses to repeat a completed run.

```sh
mkdir -p .local/pace2
export PYTHONPATH=.local/nextstep/lib OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m evals.nextstep.challenge.fit
python3 -m evals.nextstep.challenge.fit --groups
python3 -m evals.nextstep.challenge.parity
python3 -m evals.nextstep.challenge.score test
python3 -m evals.nextstep.challenge.recount
python3 -m unittest discover -s tests -p 'test_nextstep*.py'
```
