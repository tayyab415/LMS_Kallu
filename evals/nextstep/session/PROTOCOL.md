# Next-activity ranker: second-stage reranker on the Stanford MOOC log

Written 28 Dec 2026, **before any candidate was fitted or scored**. At this point only the
shipped ranker had been replayed (validation .639294, test .635019, both equal to the saved
numbers) and the position of the truth in the backoff order had been counted on validation.

## Data and split

`https://snap.stanford.edu/jodie/mooc.csv`, SHA-256 `5e296790…1df15a` (the repo's pin).
Only learner, activity and second enter. Split, tie rule, 97-item full ranking, cold starts
and same-second exclusion are the repo's (`evals/nextstep/PROTOCOL.md`), unchanged:
train rows 0–329,399, validation 329,400–370,573, test 370,574–411,748.

**The test period is a reused test.** Two earlier Orbit models were scored on it and their
aggregates are known. There is no untouched period left in this file. Any test number here is
a third measurement on the same rows, not a first look.

## Candidates (fixed now)

One idea, two information sets.

1. **Strict** (same information as the shipped ranker: past activity IDs, their past gaps,
   completed cohort counts). A LambdaRank tree model reranks the first W items of the backoff
   order. Inputs: the shipped model's raw score, the backoff position, 20 of the shipped
   features, and new past-only features: cohort counts over 500 and 10,000 recent transitions,
   order of discovery (which new activity learners open after their newest one), the learner's
   own decayed counts and last successors, and sitting structure from past gaps.
   No feature may use the query time, the time of the latest cohort event, or the numeric
   order of activity IDs.
2. **Session-aware.** Strict plus one coarse fact a dashboard knows when it renders: how long
   since this learner's last action, in five buckets (<10 min, <1 h, <8 h, <3 d, longer).
   Under 10 minutes nothing finer is revealed. This is weaker than what JODIE-style models
   receive (they take the exact elapsed time), and stronger than the strict set. It is reported
   as a separate arm and never mixed with the strict claim.

Grid: W in {16, 24}; trees fitted on (a) train rows with `n % 8 == 2` only, or (b) those plus
the first half of validation (rows 329,400–349,986); rounds in {300, 600, 900}.
The shipped trees were fitted on rows with `n % 4 == 0`, so their scores are out of sample on
every row used here. LightGBM 4.6.0, lambdarank, 63 leaves, learning rate .05, at least 100
rows per leaf, feature fraction .7, seed 17. No other settings are tried.

## Selection and the one test run

Select on the **second half of validation** (rows 349,987–370,573, never used for fitting):
the highest MRR among settings whose Recall@10 is not below the shipped ranker's on the same
rows. One strict pick and one session-aware pick. Every setting's score is reported.

Then freeze (model files and code hashes written to `out/mooc_freeze.json`) and score the
test period **once per pick, two runs in total**. No other model is scored on test.

Report per pick: MRR, top one, top three, Recall@10 with counts over 41,175; the paired
difference against the shipped ranker on the same rows; 95% percentile intervals from 2,000
resamples of whole learners, seed 20261221. The published .630 / .912 has no per-learner file,
so it is never paired.

## Claim rule

"Better than shipped" needs a paired MRR difference whose interval excludes zero on test and no
loss in Recall@10. "Above the published numbers" needs the whole learner interval above .630
and .912, and is still a statement about one log with a reused test period, not a record.
If the picks do not beat the shipped ranker, report that and stop.

## Amendment A1 (28 Dec 2026, written while the grid was still running, before any test run)

Seen at this point: 9 of the 24 grid settings on the selection half (strict arm only). Fitting on
train rows alone got worse with every extra 300 rounds (W16: −.0026, −.0076, −.0114 MRR against
shipped). Adding early validation rows turned 300 rounds positive (+.0015). W24 lifted Recall@10
from .9404 to about .949. Reading: the shipped trees were fitted in the train period, so their
score is optimistic on train-period rows even where the row itself was not a training row, and a
second stage fitted there learns to over-trust it.

Added settings, same LightGBM parameters, same selection half and same selection rule:

- fitted on **early validation only** (rows 329,400–349,986, where the shipped score is out of
  sample in time), rounds in {100, 200, 300, 600};
- fitted on train + early validation, rounds in {100, 200}.

Both arms, both widths. This raises the number of settings compared on the selection half from
24 to 48, so the selection-half score of the pick is optimistic; only the test run counts, and it
is still one run per pick. No further settings after this.

## Amendment A2 (28 Dec 2026, before any test run)

A check on the selection half, made while the grid was running: the shipped trees, unchanged,
applied to the first 20 and the first 24 items of the backoff order instead of the first 16
scored MRR .6435 and .6444 against .6415, and Recall@10 .9446 and .9468 against .9404
(20,587 rows, `out/mooc_width_ablation.json`). So much of the W24 gain is the wider shortlist,
not the new features.

Added to the single test pass as a third, parameter-free row: **shipped trees on the first 24**.
It is an ablation of the strict pick, needs no fitting, and is reported with the same paired
intervals. Widths above 24 were not built and are not tried.
