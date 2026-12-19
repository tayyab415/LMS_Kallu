# Learner-profile benchmark (internal, developer-only)

**Question.** How well can a learner's own history predict whether their next first attempt is correct? What should a small local profile store? This benchmark tests that on one real public dataset. It does not show that the result carries over to our learners or our content.

- Protocol, frozen before any result, with three dated amendments: [PROTOCOL.md](PROTOCOL.md)
- Sources and dataset terms: [SOURCES.md](SOURCES.md)
- Settings: [config.json](config.json). Dev selection: [results/dev/selected.json](results/dev/selected.json)
- Final results: [results/final/results.json](results/final/results.json). Receipt chain: [receipts.jsonl](receipts.jsonl)
- Leakage tests: [../../tests/test_knowledge.py](../../tests/test_knowledge.py)

## Data

ASSISTments 2009–10 skill-builder, corrected file (US middle-school maths, anonymised, research-use terms). After cleaning: 268,325 first attempts on main problems by 4,194 learners. Splits are by learner: train 2,518 learners / 160,107 rows; dev 855 / 54,342; final 821 / 53,876. The final split was opened once, after freeze.

## Final results (821 unseen learners, 53,876 attempts)

Log loss is primary (lower is better). Gain is relative to the item-difficulty prior. Differences are paired and resampled by learner (2,000 draws).

| Model | Uses own history | Log loss | AUC | ECE | Cal. slope | Gain vs item |
|---|---|---|---|---|---|---|
| global rate | no | 0.6425 | 0.500 | 0.068 | – | −8.1% |
| item prior | no | 0.5946 | 0.683 | 0.017 | 1.02 | 0 |
| neural, no history (`gru0`) | no | 0.6031 | 0.670 | 0.036 | 0.92 | −1.4% |
| last outcome | yes | 0.5697 | 0.725 | 0.013 | 0.99 | 4.2% |
| success/failure counts (PFA) | yes | 0.5626 | 0.733 | 0.009 | 0.99 | 5.4% |
| Elo ability (1 number) | yes | 0.5520 | 0.745 | 0.006 | 1.01 | 7.2% |
| logistic, counts + recency (`lr`) | yes | 0.5445 | 0.755 | 0.006 | 1.00 | 8.4% |
| `lr` + prior help (`lr_help`) | yes | **0.5440** | 0.755 | **0.004** | 1.00 | **8.5%** |
| GRU over history (`gru`) | yes | 0.5470 | 0.754 | 0.037 | 0.93 | 8.0% |

Pre-registered decisions ([results.json → decisions](results/final/results.json)):

- **Own history has value: yes.** `item − lr_help` = +0.051 nats [95% CI 0.042, 0.060]. The dev-chosen best (`gru`) reaches +0.048 [0.039, 0.058].
- **Prefer the neural model: no.** `lr_help − gru` = −0.003 [−0.006, 0.000]: the GRU is slightly worse and less well calibrated (ECE 0.037 vs 0.004). On dev the GRU looked 0.006 nats better, but its epochs were early-stopped on dev, so that number was optimistic, as the protocol warned.
- **Prior help adds information: yes, but very little.** `lr − lr_help` = +0.0006 [0.0001, 0.0010]. Help is entangled with failure here: any help marks the problem wrong. Inside the two subgroups (help used before on this skill vs not), neither difference is distinguishable from 0.
- **Prior mistakes carry information: yes.** Dropping failure counts costs 0.0028 [0.0018, 0.0038]. Dropping success counts costs more: 0.0096 [0.0077, 0.0114].

Breakdown by prior attempts (log loss: item / Elo / `lr_help` / GRU):

| Prior attempts | Rows | Learners | item | Elo | lr_help | GRU |
|---|---|---|---|---|---|---|
| 0 | 821 | 821 | 0.676 | 0.674 | 0.639 | 0.647 |
| 1–4 | 3,019 | 793 | 0.605 | 0.549 | 0.547 | 0.543 |
| 5–19 | 8,200 | 690 | 0.620 | 0.541 | 0.532 | 0.528 |
| 20–99 | 17,620 | 412 | 0.617 | 0.566 | 0.555 | 0.554 |
| 100+ | 24,216 | 137 | 0.565 | 0.542 | 0.537 | 0.546 |

The gain arrives fast: after 1–4 attempts the logistic model already cuts log loss by 0.058 nats against item difficulty. At 0 attempts the logistic models beat the item prior only because first attempts are harder than average. That is a position effect, not personal knowledge.

**Temporal check** (fit on events before the 70th-percentile `order_id`, score later events of unseen learners): `lr_help` 0.5559, GRU 0.5561, Elo 0.5513, item 0.5888. Own history still helps: `item − lr_help` = +0.033 [0.019, 0.052]. Logistic and GRU tie (−0.0002 [−0.005, 0.004]). Elo is best on this check, but its calibration slope is 1.12. All gains are smaller than in the main split, which matches the 2026 temporal-drift caveat in SOURCES.md.

**Not pre-registered, so no interval.** Learner-averaged log loss favours the GRU (0.549 vs 0.558). The row-weighted primary favours `lr_help` because 137 heavy learners supply 45% of rows. The GRU may therefore suit learners with short-to-medium histories. That is unconfirmed.

## Negative controls

- **NC1, another learner's history.** Each learner's outcome and help sequence was swapped for another learner's, with items kept. Every history model got much worse than the item prior (gain −0.024 to −0.204 nats). Pass: the signal is personal and not an artefact of item order.
- **NC2, labels permuted in training.** Log loss was 0.6437, against the global rate's 0.6425. Pass. The disclosed post-hoc supplement over 10 seeds had a mean gain of −0.0003 and a maximum of +0.0010. Pass. On dev the single pre-registered seed had narrowly failed (+0.0019); amendment 2 explains why.
- **Leak canary (tests).** A feature that peeks at the current row's help is caught by the prefix-invariance test.

## Leakage controls (all tested in `tests/test_knowledge.py`)

- Splits by learner, deterministic, disjoint.
- Features read only earlier rows. Changing the current or any later outcome or help leaves earlier and current features unchanged. This is tested on prefix counts, every design matrix and Elo.
- The GRU is causal: a changed outcome at t or later inputs do not move the prediction at t.
- Multi-skill problems stay as one row, so there are no duplicated simultaneous labels.
- Item priors for training rows are out-of-fold by learner. Evaluation priors never see evaluation labels.
- The cleaner keeps only `user, order, item, skill, correct, help`. Teacher, school, class, timing and demographics cannot reach a model; the data has no demographics anyway.
- The final run is locked until code, config, protocol and selection hashes match the freeze receipt.

## Practical recommendation for a local learner profile (a hypothesis, not a transfer claim)

1. **Store answer history, not engagement.** Per skill: first-try right, first-try wrong, help used, last outcome. Overall: the same counts plus the last 5 outcomes. That is about 6 small integers per skill. These feed `lr_help`, the best-calibrated model here.
2. **Pair it with item difficulty.** Item difficulty alone explains much of the predictable variance, and the 2026 literature makes the same point. With no pooled data, use author-set difficulty until real answers accumulate.
3. **Use a logistic model, not a neural one.** It matched or beat the GRU on every pre-registered test, is calibrated, and each weight can be read. A minimal fallback is one Elo number per learner: about 84% of the logistic gain (0.043 of 0.051 nats).
4. **Record failures and help separately.** Failures matter. Help adds little here, but it is free to store and may matter more where help does not automatically mark an answer wrong.
5. **Do not ship these coefficients.** They come from US middle-school maths in 2009–10. Treat a predicted probability as "chance of getting the next item right", not as "mastered", and refit on our own learners before using any threshold (see arXiv 2610.00095 in SOURCES.md).

## Limits

- One dataset and one subject, in a tutor that stops a set after 3 correct in a row. Sequences are cut by success, which shapes the count features.
- Help and correctness are entangled by the tutor's rule.
- No timestamps, so the temporal check relies on `order_id` order.
- 821 final learners, and 137 heavy learners dominate the row-weighted metric.
- The GRU got a fair but small grid: 2 sizes × 3 learning rates, one seed, no ensembling. A larger search could close the gap, though not on the evidence here.
- The data's terms permit research use only. It cannot appear in the product, demo or pitch.

## Verify independently

```bash
# 1. Get the data (64,412,812 bytes) into the ignored cache and check the checksum
mkdir -p .local/knowledge/raw
curl -L -o .local/knowledge/raw/skill_builder_2009_corrected.csv \
  "https://drive.usercontent.google.com/download?id=1NNXHFRxcArrU0ZJSb9BIL56vmUt5FhlE&export=download&confirm=t"
shasum -a 256 .local/knowledge/raw/skill_builder_2009_corrected.csv   # 162ef8d2…a6e5da

# 2. Leakage tests (synthetic data, ~3 s)
OMP_NUM_THREADS=1 python3 -m pytest -q tests/test_knowledge.py

# 3. Receipt chain, code-vs-freeze hashes, results-vs-receipt hash
python3 -m evals.knowledge.run verify

# 4. Re-run the final (~30 s, one thread). It appends a `reproduce` receipt
#    and reports whether the results hash matches the original final.
OMP_NUM_THREADS=1 python3 -m evals.knowledge.run final
```

Environment used: Python 3.11.4, numpy 2.4.2, pandas 2.3.3, scikit-learn 1.8.0, torch 2.10.0 (CPU, 1 thread), from the existing Anaconda base. Nothing was installed.
