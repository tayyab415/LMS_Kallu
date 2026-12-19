# Recommendation eval: holdout / final

Internal only. Synthetic learners; says nothing about real learners. World `719db22e1a4f36cb`, population `c6b2eac198a41465`, 720 learners, k=3. Intervals are 95% bootstrap over learners (seed 99).

## Ranking

| system | kind | NDCG@3 | Recall@3 | Hit@3 | Next@3 | MRR@3 | coverage | top-course share | hard failures |
|---|---|---|---|---|---|---|---|---|---|
| ceiling | ceiling | 0.590 [0.569, 0.610] | 0.525 | 0.922 | 0.704 | 0.566 | 1.00 | 0.07 | 0 |
| hybrid | baseline | 0.367 [0.344, 0.390] | 0.330 | 0.689 | 0.467 | 0.353 | 1.00 | 0.07 | 0 |
| recency | baseline | 0.366 [0.342, 0.390] | 0.322 | 0.656 | 0.467 | 0.355 | 1.00 | 0.10 | 0 |
| learning.recommend+catalog | candidate | 0.352 [0.329, 0.374] | 0.313 | 0.675 | 0.421 | 0.336 | 1.00 | 0.13 | 0 |
| evals.baselines.initial+catalog | candidate | 0.205 [0.186, 0.224] | 0.202 | 0.478 | 0.250 | 0.173 | 1.00 | 0.15 | 0 |
| interest | baseline | 0.183 [0.163, 0.202] | 0.179 | 0.417 | 0.212 | 0.154 | 1.00 | 0.12 | 0 |
| popularity | baseline | 0.133 [0.119, 0.148] | 0.148 | 0.376 | 0.143 | 0.090 | 0.18 | 0.30 | 0 |
| order | baseline | 0.080 [0.069, 0.092] | 0.087 | 0.256 | 0.096 | 0.060 | 0.15 | 0.32 | 0 |

Best baseline by NDCG@3: **hybrid**. `ceiling` uses hidden truth and only shows headroom.

### NDCG@3 by cohort

| system | cold | contradictory | diagnostic | returning | seeker | short_time | skip | support | typical |
|---|---|---|---|---|---|---|---|---|---|
| ceiling | 0.487 | 0.687 | 0.543 | 0.657 | 0.604 | 0.508 | 0.539 | 0.667 | 0.612 |
| hybrid | 0.270 | 0.347 | 0.373 | 0.400 | 0.468 | 0.188 | 0.312 | 0.509 | 0.434 |
| recency | 0.065 | 0.462 | 0.362 | 0.443 | 0.460 | 0.206 | 0.328 | 0.542 | 0.428 |
| learning.recommend+catalog | 0.180 | 0.416 | 0.337 | 0.450 | 0.330 | 0.210 | 0.278 | 0.543 | 0.424 |
| evals.baselines.initial+catalog | 0.226 | 0.080 | 0.309 | 0.195 | 0.181 | 0.136 | 0.114 | 0.280 | 0.328 |
| interest | 0.242 | 0.049 | 0.220 | 0.187 | 0.228 | 0.125 | 0.155 | 0.173 | 0.267 |
| popularity | 0.124 | 0.099 | 0.116 | 0.138 | 0.147 | 0.223 | 0.158 | 0.109 | 0.088 |
| order | 0.065 | 0.066 | 0.067 | 0.070 | 0.065 | 0.149 | 0.047 | 0.117 | 0.075 |

### NDCG@3 by dominant hidden preference process

| system | affinity | goal | popularity | progression | recency | short | support |
|---|---|---|---|---|---|---|---|
| ceiling | 0.622 | 0.661 | 0.436 | 0.510 | 0.713 | 0.502 | 0.723 |
| hybrid | 0.433 | 0.428 | 0.249 | 0.304 | 0.493 | 0.165 | 0.519 |
| recency | 0.456 | 0.384 | 0.158 | 0.289 | 0.587 | 0.174 | 0.575 |
| learning.recommend+catalog | 0.444 | 0.375 | 0.173 | 0.244 | 0.532 | 0.198 | 0.581 |
| evals.baselines.initial+catalog | 0.227 | 0.291 | 0.146 | 0.153 | 0.216 | 0.125 | 0.286 |
| interest | 0.182 | 0.288 | 0.175 | 0.142 | 0.179 | 0.138 | 0.145 |
| popularity | 0.099 | 0.102 | 0.137 | 0.151 | 0.124 | 0.246 | 0.080 |
| order | 0.084 | 0.066 | 0.066 | 0.054 | 0.074 | 0.142 | 0.106 |

### Paired NDCG@3 difference (system − baseline, same learners)

| system | baseline | mean diff [95% CI] | wins / ties / losses | sign test p | worst cohort |
|---|---|---|---|---|---|
| ceiling | order | 0.509 [0.486, 0.535] | 633 / 49 / 38 | 3.7e-140 | short_time (0.359) |
| ceiling | popularity | 0.456 [0.431, 0.482] | 610 / 51 / 59 | 2.3e-116 | short_time (0.285) |
| ceiling | interest | 0.407 [0.382, 0.433] | 564 / 106 / 50 | 3.5e-111 | cold (0.245) |
| ceiling | recency | 0.223 [0.201, 0.246] | 456 / 181 / 83 | 2.3e-63 | support (0.125) |
| ceiling | hybrid | 0.223 [0.200, 0.245] | 450 / 186 / 84 | 1.7e-61 | seeker (0.136) |
| evals.baselines.initial+catalog | order | 0.125 [0.103, 0.148] | 310 / 291 / 119 | 1e-20 | short_time (-0.013) |
| evals.baselines.initial+catalog | popularity | 0.072 [0.048, 0.097] | 290 / 230 / 200 | 5.6e-05 | short_time (-0.087) |
| evals.baselines.initial+catalog | interest | 0.023 [0.006, 0.041] | 200 / 356 / 164 | 0.066 | seeker (-0.046) |
| evals.baselines.initial+catalog | recency | -0.161 [-0.188, -0.134] | 152 / 195 / 373 | 1.8e-22 | contradictory (-0.381) |
| evals.baselines.initial+catalog | hybrid | -0.161 [-0.185, -0.137] | 131 / 211 / 378 | 8.5e-29 | seeker (-0.287) |
| learning.recommend+catalog | order | 0.272 [0.247, 0.297] | 439 / 203 / 78 | 4.9e-62 | short_time (0.061) |
| learning.recommend+catalog | popularity | 0.218 [0.190, 0.248] | 438 / 129 / 153 | 8.6e-33 | short_time (-0.013) |
| learning.recommend+catalog | interest | 0.169 [0.141, 0.197] | 359 / 215 / 146 | 9.7e-22 | cold (-0.062) |
| learning.recommend+catalog | recency | -0.014 [-0.031, 0.002] | 177 / 353 / 190 | 0.53 | seeker (-0.131) |
| learning.recommend+catalog | hybrid | -0.015 [-0.034, 0.004] | 200 / 308 / 212 | 0.59 | seeker (-0.139) |

NDCG cross-check against sklearn.metrics.ndcg_score: 5760 rows, max abs diff 2.22e-16.

## Lesson plans

| system | contexts | needed coverage | needed precision | waste s | first useful | revisit recall | vs order_fill coverage | hard failures |
|---|---|---|---|---|---|---|---|---|
| order_fill | 1663 | 0.922 [0.901, 0.941] | 0.596 | 324 | 0.451 | 1.000 | – | 0 |
| order_fill_verified | 1663 | 0.918 [0.898, 0.937] | 0.632 | 262 | 0.489 | 1.000 | -0.004 [-0.014, 0.007] | 0 |
| ceiling | 1663 | 1.000 [1.000, 1.000] | 1.000 | 0 | 1.000 | 0.704 | 0.078 [0.059, 0.099] | 0 |
| evals.baselines.initial+catalog | 1663 | 0.961 [0.947, 0.974] | 0.634 | 268 | 0.500 | 1.000 | 0.039 [0.020, 0.060] | 0 |
| learning.recommend+catalog | 1663 | 0.968 [0.956, 0.979] | 0.638 | 264 | 0.528 | 1.000 | 0.046 [0.026, 0.067] | 0 |

### Plan guardrails (contexts affected)

| system | plan_empty | plan_incomplete | plan_missed_revisit | plan_skip_on_practice |
|---|---|---|---|---|
| order_fill | 0 | 0 | 0 | 0 |
| order_fill_verified | 0 | 0 | 0 | 0 |
| ceiling | 357 | 149 | 51 | 67 |
| evals.baselines.initial+catalog | 0 | 0 | 0 | 0 |
| learning.recommend+catalog | 0 | 0 | 0 | 0 |

Hard: plan_type, plan_unknown_lesson, plan_duplicate, plan_over_budget, plan_prereq_unmet, plan_rewatch, seek_invariance, nondeterministic, mutated_input, exception. Others are warnings.

## Reasons

| system | n | hard failures | warnings | sample |
|---|---|---|---|---|
| evals.baselines.initial+catalog | 720 | – | {'reason_digit': 77} | Covers Key terms (part 1), which you need for Advanced written communication: toolkit. |
| learning.recommend+catalog | 720 | – | {'reason_digit': 77} | Covers Key terms (part 1), which you need for Advanced written communication: toolkit. |

## Ranking guardrails

| system | failures | warnings | p50 ms | p95 ms |
|---|---|---|---|---|
| ceiling | – | {'rec_unreachable': 485} | 0.01 | 0.01 |
| hybrid | – | {'rec_unreachable': 461} | 0.07 | 0.09 |
| recency | – | {'rec_unreachable': 368} | 0.06 | 0.08 |
| learning.recommend+catalog | – | – | 0.41 | 0.46 |
| evals.baselines.initial+catalog | – | {'rec_unreachable': 217} | 3.70 | 4.35 |
| interest | – | {'rec_unreachable': 558} | 0.05 | 0.06 |
| popularity | – | {'rec_unreachable': 701} | 0.01 | 0.01 |
| order | – | {'rec_unreachable': 644} | 0.00 | 0.01 |
