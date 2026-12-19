# Learner-profile benchmark protocol (frozen before any model result)

Internal, developer-only. Written 18 Dec 2026, before any model was fitted. The only things inspected before writing this were column names, value counts, row counts, and a check that `opportunity` rises with `order_id`. No outcome was compared across models. The hash of this file and `config.json` is the first entry in `receipts.jsonl`.

## Question

Given only what a learner has done so far in one practice system, how well can we predict whether their next first attempt is correct? How much of that comes from their own history, as opposed to how hard the item is? This informs what a small local learner profile should store. The data is US middle-school maths, so the answer does not transfer to our users without new evidence.

## Data

`config.json → dataset`. Source, terms and checksum are in `SOURCES.md`. The loader refuses to run if the SHA-256 differs.

Cleaning (fixed):
1. Keep `original == 1` (main problems). Scaffolding sub-steps are help, not new items. Their occurrence is already captured by `first_action == 2` on the main problem.
2. Drop `attempt_count == 0`. No answer was submitted, so the outcome is undefined (7,133 rows).
3. Target `y = correct`. This is first-attempt correctness without help: ASSISTments marks a problem wrong if help was requested first.
4. `help = (hint_count > 0) or (first_action in {1, 2})`. Help is only ever read from *earlier* rows.
5. Order is `order_id` within a learner. Skills: `skill_id` split on `_` into components. A missing skill becomes the component `none`. The skill group is the joined string.
6. These are never features: `user_id` (beyond grouping), `teacher_id`, `school_id`, `student_class_id`, `assignment_id`, `ms_first_response`, `overlap_time`, `answer_text`, `answer_id`, `attempt_count`, `hint_count`, `bottom_hint` and `first_action` of the current row. The data has no demographics. We do not use time-on-task or other engagement signals, and we do not claim learning from them.

## Splits and leakage controls

- **Unseen learners (primary).** `sha256(salt + user_id) mod 100`: 0–59 train, 60–79 dev, 80–99 final. A learner is in exactly one split.
- **Prefix-only features.** Every feature for event t uses events < t of the same learner, plus item and skill identity of t. Tests perturb the current and future rows and assert that the features of earlier rows do not change.
- **No simultaneous labels.** One row per learner-problem-attempt. Multi-skill problems are one row, never duplicated per skill (the pyKT leakage).
- **Item and skill priors** come only from fitting learners. Fitting rows get 5-fold out-of-fold priors (folds by learner), so a row never sees its own label through the item rate.
- **The neural model is causal by construction.** The hidden state at t is fed events 0..t−1. A test asserts that changing event ≥ t leaves the prediction at t unchanged.
- **Temporal check (secondary).** A global cut at the 70th percentile of kept `order_id` values. Models fit on fitting learners' events before the cut. Scoring covers held-out learners' events at or after the cut, with their own earlier events as history. This guards against item rates learned from "future" cohorts. It assumes `order_id` increases with time. The file has no timestamp; `opportunity` is monotone in `order_id` within every learner-skill.
- **Final gate.** The code will not build features for final learners unless the hashes of code, config, protocol and the dev selection match the latest `freeze` receipt.

## Models (all output P(y_t = 1))

No personal information:
- `global`: training base rate.
- `item`: logistic calibration of the smoothed item prior logit. The item rate shrinks toward the skill-group rate (strength `item_k`), and that shrinks toward global (strength `skill_m`).
- `gru0`: the neural model below with the history path removed (skill embedding + item logit only).

Uses the learner's own observed prefix:
- `last`: item logit + last outcome on any shared skill + last outcome overall.
- `counts` (PFA-style): item logit + log1p prior successes and failures on the item's skills.
- `elo`: item logit + an online ability estimate θ (Elo/1PL). θ starts at 0. After each answer, θ += K/(1 + a·n)·(y − σ(θ − b_item)), with b_item = −item logit. Pelánek 2016.
- `lr` (Best-LR-style): counts + overall log1p successes and failures + last-5 accuracy + has-history flag + last outcomes (skill, overall) + log1p prior attempts on the same item + last outcome on that item.
- `lr_help`: `lr` + log1p prior help count on the item's skills and overall.
- `gru`: a GRU over prior events (skill-group embedding + outcome ∈ {right, wrong, wrong-with-help}). The head reads hidden state + current skill embedding + item logit.

Ablations, each on `lr_help`: `lr_help_nofail` (drop failure counts), `lr_help_nosucc` (drop success counts).

Logistic models use sklearn `LogisticRegression(lbfgs, L2, C)` with standardised inputs. GRU: Adam, BCE, batches of learners, seed fixed.

## Dev tuning (the only thing allowed to change before freeze)

Grid in `config.json → dev_grid`. Each setting is chosen by dev log loss: `item_k`, `C` per logistic model, Elo `K`, GRU hidden size and learning rate. GRU epochs use early stopping on dev log loss (patience 2, max 20), and the best epoch is recorded. Dev GRU numbers are therefore optimistic.

**Stop criteria.** At most 3 dev rounds. A new round is allowed only for a bug fix or a grid change written into `results/dev/` with a reason. Stop when a round improves the best dev log loss of every model by < 0.0005, or after round 3. Then run `freeze`.

## Final run (once)

1. `freeze`: hash code + config + protocol + dev selection and append a receipt.
2. `final`: refuse if the hashes differ from the freeze or a `final` receipt already exists (a rerun is recorded as `reproduce` and must give the same results hash). Fit on train + dev learners with the frozen settings. GRU uses the recorded best epoch count. Score final learners once. Write `results/final/` and append the receipt.
3. Nothing is tuned after this. Any later change starts a new, separately labelled protocol version and cannot replace these results.

## Metrics

Primary: row-weighted log loss on final learners. Also: Brier, AUC, ECE (10 equal-count bins), calibration intercept and slope (logistic refit of y on logit p), learner-macro log loss, and `gain_vs_item = 1 − LL/LL_item`. Breakdown by prior attempts: 0, 1–4, 5–19, 20–99, 100+.

Uncertainty: paired learner-cluster bootstrap (2,000 resamples, seed 7) of row-weighted log-loss differences, giving the 95% percentile interval.

## Pre-registered decisions

- **Personal history has value** if the best history model beats `item` by ≥ 0.005 nats on final, with the 95% interval of `item − model` above 0.
- **Prefer neural over logistic** only if `gru` beats the best logistic model by ≥ 0.003 nats with the interval above 0 and a calibration slope within [0.9, 1.1]. Otherwise recommend the logistic model: smaller, inspectable, and it runs anywhere.
- **Prior help adds information** if `lr_help` beats `lr` with the interval above 0.
- **Prior mistakes carry information beyond successes** if `lr_help_nofail` is worse than `lr_help` with the interval above 0. Report the size against `lr_help_nosucc`.

## Negative controls (pre-registered expectations)

- **NC1 mismatched history.** Each final learner's outcome and help sequence is replaced by another final learner's (random derangement, cycled to length), keeping the learner's own items. History models scored this way should not beat `item` by more than 0.002 nats. If they do, the "personal" signal is not personal.
- **NC2 permuted labels.** Refit `lr_help` on training labels shuffled across rows. Final log loss must be ≥ `global` − 0.001.
- **Leak canary (tests only).** A feature built from the current row's help must be caught by the prefix-invariance test.

## Amendment 1 (18 Dec 2026, before any model result; receipt `protocol-amend`)

- "Best history model" and "best logistic model" in the decisions above are chosen by **dev** log loss and recorded in `selected.json`, never on final rows. This prevents selection on the scored set.
- The temporal cut is the 70th percentile of `order_id` over the fitting and scored rows of that run. Dev therefore never reads final learners' rows, not even their order ids.
- Dev runs drop final learners right after the split is assigned.

## Amendment 2 (after dev round 1; final not opened; receipt `protocol-amend`)

- **Elo grid.** The best K in round 1 was the grid edge (0.8), so K now also tries 1.6 and 3.2. This counts as a grid change under the stop rules.
- **NC2 supplement (added after seeing dev).** On dev, NC2 with seed 11 gained 0.0019 nats over `global`, failing the 0.001 tolerance. Ten more permutation seeds gave gains from −0.0004 to +0.0022 (mean +0.0004). This is consistent with noise from the train/dev base-rate gap (0.673 vs 0.689). The pre-registered NC2 criterion stays unchanged and is reported as is. The final report adds the 10-seed distribution (seeds 100–109) as a disclosed post-hoc supplement. The supplement is read as passing if the mean gain is ≤ 0.001.
- **Dev observation, no change.** `gru0` (no history) was worse than `item` on dev: it overfits skill identity across learner cohorts. It is kept as specified. Personal-value decisions compare against `item`, not `gru0`.

## Amendment 3 (after dev round 2; final not opened)

- **GRU learning-rate grid.** The best GRU learning rate in rounds 1–2 was the grid edge (0.003), so 0.01 is added. Round 3 is the last dev round allowed; freeze follows regardless of the outcome.
- **Logistic C.** C also sat at the grid edge (10), but the dev log-loss differences across C were < 1e-6 nats, so C is left unchanged.

## Limits known in advance

One US maths tutor, 2009–10, ages roughly 11–14. Skill-builder sets end after three correct in a row, so sequences are cut by success, which biases history features. Help and correctness are entangled: any help marks the problem wrong. No timestamps. The final split is one sample of learners. These results say what a profile could predict in this setting, not what will happen with our users.
