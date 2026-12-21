# Next activity recommendations

Internal, 21 December 2026. [Protocol](PROTOCOL.md) · [Selection](validation.json) · [Lock](lock.json) · [Test scores](scores.json) · [Independent recount and paired intervals](recount.json)

See the [follow-up experiment](challenge/README.md) for the dashboard model that also uses time between visits. This report covers the earlier sequence model, which remains the fallback.

## Decision

Use the sequence model to order up to three enrolled course cards by each course’s next eligible lesson. Keep the existing course plan, continue button and discovery rules. The [dashboard adapter](../../learning/nextstep.py) only reads this profile’s watch events. It collapses consecutive saves of the same lesson and ignores seeks, pauses and help requests. It uses the existing order with fewer than two ready courses, fewer than two distinct watched lessons, no prior visit to a candidate, missing weights or personalisation off. Turning activity off clears the history. No learner data leaves the device.

**No verified state-of-the-art claim.** The [Stanford MOOC file](https://snap.stanford.edu/jodie/) tests the next course activity. The local catalogue has six courses with three videos each. The test has 97 possible targets and a stream of past activity from other learners too. Only the fitted scoring function and feature code transfer. Dashboard accuracy, future course registration, completion and learning gains remain unmeasured. Recheck data rights before distributing the fitted weights outside this prototype. The source provides attribution instructions. I found no explicit commercial licence on the download page.

## Why this comparison

[Kumar, Zhang and Leskovec, KDD 2019](https://snap.stanford.edu/jodie/) released the [anonymised student activity log](https://snap.stanford.edu/data/act-mooc.html). [Ye et al., WWW 2023, Table 3](https://arxiv.org/pdf/2305.03883#page=7) describe full-list prediction and an 80/10/10 chronological split. The later [Sun et al., Tables 3 and 4](https://arxiv.org/pdf/2401.01243#page=19) match the counts of 7,047 learners, 97 targets and 411,749 actions. I found that stronger reference after the local lock. Both papers report MRR and Recall@10. MRR gives full credit for first place, half for second and a third for third. With one recorded target, Recall@10 counts a hit anywhere in the first ten.

| Method | MRR | Top three | Top ten |
|---|---:|---:|---:|
| Published SINCERE | .586 | — | 88.5% |
| Published CSincere | .630 | — | 91.2% |
| Local shuffled order | .0515 | 2.9% | 10.0% |
| All past popularity | .0708 | 6.5% | 16.6% |
| Last distinct visits first | .3301 | 40.4% | 53.8% |
| What usually follows the last activity | .4860 | 61.8% | 89.9% |
| Up to five prior activities, interpolated | .6045 | 72.9% | 91.9% |
| **Orbit, primary** | **.6210** | **75.4%** | **92.7%** |
| List saved before any intervening traffic | .6200 | 75.2% | 92.6% |
| Diagnostic with actual time of next action | .6590 | 77.3% | 92.7% |

The primary result falls .0090 below CSincere on MRR and exceeds its reported Recall@10 by 1.54 percentage points. The papers do not document identical update batches, tie handling or cutoffs to the row. Treat the paper values as context. We have no paired comparison or leaderboard result. The higher timing diagnostic knows how long the next action took. That information is unavailable when suggesting a next step immediately. It never reaches Orbit. [DGS](https://www.dcc.fc.up.pt/~pribeiro/pubs/pdf/ahmad-tmlr2024.pdf#page=16) uses a 60/20/20 split for this dataset. [TGRank](https://github.com/susheels/tgrank/blob/8eebe49b8dd2fe022a3af9be873cef638e00ec2f/train_eval/evaluation.py) ranks sampled subgraphs. Neither is a suitable direct comparison.

## What survived the checks

The test held 41,175 actions by 1,760 learners. Orbit matched 18,461 at rank one, 31,026 in the first three and 38,184 in the first ten. The strongest simple validation rule matched 25,440 in the first three. That is 5,586 extra matches for Orbit, or 13.57 percentage points. Resampling learners together gave a 95% interval of 13.01 to 14.12 points. Against the stronger interpolated sequence model the improvement was 2.44 points [2.19, 2.69]. These intervals describe variation across learners in this one log. They do not cover other courses or retraining.

| Slice | Top-three hits | Rate |
|---|---:|---:|
| First visit to that activity | 11,738 / 15,982 | 73.4% |
| Repeat visit | 19,288 / 25,193 | 76.6% |
| No previous action by that learner, included in first visits | 17 / 124 | 13.7% |

Each row carries equal weight. Frequent users contribute more. We only know what people opened. Nobody saw these suggestions in the data collection. Prior cohort counts update after each second. The stricter version takes a snapshot at test start and only refreshes it after the learner acts. It matched 30,978 of 41,175, 48 fewer than the primary arm. The [recount](recount.py) rebuilt the truth from the CSV, confirmed every list contained all 97 candidates once, and recovered all metrics from saved IDs. No second test run.

## Evidence and reproduction

Read the [split and clock rules](PROTOCOL.md) before running. Only the first three columns enter. Training ended at row 329,400 inclusive, using one-based numbering. The next 41,174 rows were for selection. Within a second no action informs any prediction from that second. Ten targets had no recorded training activity. Tie order is a fixed permutation independent of the target. Counts update online. The fitted trees stay fixed.

The [ranker](../../learning/sequence.py) gives more weight to longer matching paths when it has seen them often. It reranks the first 16 candidates, preserving the order below them. Training sampled every fifth action after a 12,000-row warmup. The first version reached .61765 validation MRR. Counts for repeated visits, newest activity, prior different activity and history length raised it to .62493. Both chosen fits used 220 rounds. The test checked all exported tree scores against the training engine. [Parity](parity.py) separately matched the deployed Python scorer and all 97 positions on 412 validation lists.

Use Python 3.11, NumPy 2.4.2 and CatBoost 1.2.8 in an isolated environment. The app uses the standard library and the [compact scorer](../../content/nextstep.json). From the project root in a fresh checkout containing the original lock and no local replay cache, run the commands below. The held-out step creates an exclusive receipt. A completed checkout needs only the recount. The original selection command was `python3 -m evals.nextstep.score freeze`. It refuses to replace a lock.

```sh
mkdir -p .local/nextstep
curl -fL https://snap.stanford.edu/jodie/mooc.csv -o .local/nextstep/mooc.csv
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m evals.nextstep.train
python3 -m evals.nextstep.parity
python3 -m evals.nextstep.score test
python3 -m evals.nextstep.recount
python3 -m unittest discover -s tests -p 'test_nextstep.py'
```

[Source hash and reader](stream.py) · [Training](train.py) · [Evaluation](score.py). The lock checks fitted splits and leaf values independently of run UUIDs. Keep raw logs, fitted training files and per-action predictions in the ignored cache. The [slide generator](pitch.py) reads the verified aggregate counts and uses ReportLab, fontTools with Brotli, and PyMuPDF. Run `python3 -m evals.nextstep.pitch` to regenerate the slide.
