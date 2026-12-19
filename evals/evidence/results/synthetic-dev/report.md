# Recommendation eval: dev / focus

Internal only. Synthetic learners; says nothing about real learners. World `7ae5614a8c9d5cc0`, population `db6479b167378c30`, 540 learners, k=3. Intervals are 95% bootstrap over learners (seed 99).

## Ranking

| system | kind | NDCG@3 | Recall@3 | Hit@3 | Next@3 | MRR@3 | coverage | top-course share | hard failures |
|---|---|---|---|---|---|---|---|---|---|
| ceiling | ceiling | 0.629 [0.605, 0.655] | 0.564 | 0.926 | 0.720 | 0.616 | 1.00 | 0.10 | 0 |
| hybrid | baseline | 0.400 [0.374, 0.427] | 0.349 | 0.724 | 0.504 | 0.392 | 1.00 | 0.06 | 0 |
| learning.recommend+catalog | candidate | 0.387 [0.361, 0.415] | 0.337 | 0.689 | 0.483 | 0.384 | 1.00 | 0.09 | 0 |
| evals.baselines.goal+catalog | candidate | 0.384 [0.357, 0.411] | 0.337 | 0.693 | 0.481 | 0.380 | 1.00 | 0.09 | 0 |
| recency | baseline | 0.367 [0.339, 0.394] | 0.328 | 0.659 | 0.463 | 0.358 | 1.00 | 0.10 | 0 |
| interest | baseline | 0.205 [0.183, 0.229] | 0.203 | 0.480 | 0.254 | 0.175 | 1.00 | 0.12 | 0 |
| evals.baselines.initial+catalog | candidate | 0.184 [0.164, 0.204] | 0.188 | 0.474 | 0.222 | 0.147 | 1.00 | 0.11 | 0 |
| popularity | baseline | 0.142 [0.125, 0.161] | 0.143 | 0.387 | 0.139 | 0.098 | 0.18 | 0.30 | 0 |
| order | baseline | 0.087 [0.074, 0.100] | 0.108 | 0.311 | 0.093 | 0.050 | 0.21 | 0.32 | 0 |

Best baseline by NDCG@3: **hybrid**. `ceiling` uses hidden truth and only shows headroom.

### NDCG@3 by cohort

| system | cold | contradictory | diagnostic | returning | seeker | short_time | skip | support | typical |
|---|---|---|---|---|---|---|---|---|---|
| ceiling | 0.614 | 0.636 | 0.525 | 0.674 | 0.660 | 0.580 | 0.620 | 0.672 | 0.684 |
| hybrid | 0.313 | 0.469 | 0.411 | 0.504 | 0.494 | 0.192 | 0.312 | 0.471 | 0.434 |
| learning.recommend+catalog | 0.136 | 0.466 | 0.400 | 0.512 | 0.480 | 0.191 | 0.341 | 0.548 | 0.409 |
| evals.baselines.goal+catalog | 0.143 | 0.447 | 0.410 | 0.492 | 0.484 | 0.188 | 0.347 | 0.545 | 0.397 |
| recency | 0.051 | 0.494 | 0.392 | 0.488 | 0.455 | 0.165 | 0.324 | 0.501 | 0.429 |
| interest | 0.186 | 0.046 | 0.243 | 0.177 | 0.305 | 0.141 | 0.211 | 0.284 | 0.253 |
| evals.baselines.initial+catalog | 0.156 | 0.051 | 0.211 | 0.183 | 0.203 | 0.127 | 0.199 | 0.273 | 0.256 |
| popularity | 0.210 | 0.107 | 0.118 | 0.100 | 0.115 | 0.215 | 0.150 | 0.113 | 0.155 |
| order | 0.051 | 0.076 | 0.097 | 0.080 | 0.121 | 0.063 | 0.119 | 0.109 | 0.066 |

### NDCG@3 by dominant hidden preference process

| system | affinity | goal | popularity | progression | recency | short | support |
|---|---|---|---|---|---|---|---|
| ceiling | 0.710 | 0.640 | 0.515 | 0.544 | 0.767 | 0.479 | 0.716 |
| hybrid | 0.507 | 0.413 | 0.288 | 0.296 | 0.587 | 0.168 | 0.484 |
| learning.recommend+catalog | 0.498 | 0.390 | 0.183 | 0.278 | 0.597 | 0.159 | 0.562 |
| evals.baselines.goal+catalog | 0.493 | 0.394 | 0.198 | 0.281 | 0.577 | 0.149 | 0.553 |
| recency | 0.463 | 0.336 | 0.172 | 0.301 | 0.580 | 0.129 | 0.536 |
| interest | 0.243 | 0.272 | 0.175 | 0.173 | 0.223 | 0.093 | 0.239 |
| evals.baselines.initial+catalog | 0.189 | 0.236 | 0.181 | 0.170 | 0.166 | 0.123 | 0.239 |
| popularity | 0.136 | 0.119 | 0.238 | 0.110 | 0.088 | 0.233 | 0.111 |
| order | 0.073 | 0.071 | 0.079 | 0.113 | 0.111 | 0.047 | 0.111 |

### Paired NDCG@3 difference (system − baseline, same learners)

| system | baseline | mean diff [95% CI] | wins / ties / losses | sign test p | worst cohort |
|---|---|---|---|---|---|
| ceiling | order | 0.542 [0.516, 0.571] | 486 / 34 / 20 | 3.4e-117 | diagnostic (0.427) |
| ceiling | popularity | 0.487 [0.458, 0.514] | 457 / 52 / 31 | 2.7e-98 | short_time (0.366) |
| ceiling | interest | 0.424 [0.395, 0.454] | 438 / 64 / 38 | 2.6e-87 | diagnostic (0.281) |
| ceiling | recency | 0.263 [0.237, 0.289] | 373 / 101 / 66 | 4.6e-53 | diagnostic (0.133) |
| ceiling | hybrid | 0.229 [0.205, 0.255] | 363 / 105 / 72 | 8.5e-48 | diagnostic (0.113) |
| evals.baselines.initial+catalog | order | 0.097 [0.072, 0.123] | 217 / 209 / 114 | 1.6e-08 | contradictory (-0.025) |
| evals.baselines.initial+catalog | popularity | 0.042 [0.013, 0.070] | 213 / 168 / 159 | 0.0059 | short_time (-0.088) |
| evals.baselines.initial+catalog | interest | -0.021 [-0.041, -0.001] | 122 / 273 / 145 | 0.18 | seeker (-0.103) |
| evals.baselines.initial+catalog | recency | -0.182 [-0.214, -0.152] | 114 / 154 / 272 | 5.2e-16 | contradictory (-0.443) |
| evals.baselines.initial+catalog | hybrid | -0.216 [-0.245, -0.186] | 95 / 130 / 315 | 1.2e-28 | contradictory (-0.418) |
| evals.baselines.goal+catalog | order | 0.297 [0.267, 0.328] | 346 / 124 / 70 | 5.7e-45 | cold (0.091) |
| evals.baselines.goal+catalog | popularity | 0.241 [0.206, 0.276] | 337 / 83 / 120 | 6.5e-25 | cold (-0.067) |
| evals.baselines.goal+catalog | interest | 0.178 [0.148, 0.208] | 280 / 167 / 93 | 7e-23 | cold (-0.043) |
| evals.baselines.goal+catalog | recency | 0.017 [-0.000, 0.034] | 136 / 288 / 116 | 0.23 | contradictory (-0.047) |
| evals.baselines.goal+catalog | hybrid | -0.016 [-0.035, 0.002] | 135 / 262 / 143 | 0.67 | cold (-0.171) |
| learning.recommend+catalog | order | 0.300 [0.271, 0.332] | 344 / 126 / 70 | 1.6e-44 | cold (0.085) |
| learning.recommend+catalog | popularity | 0.245 [0.210, 0.280] | 337 / 83 / 120 | 6.5e-25 | cold (-0.074) |
| learning.recommend+catalog | interest | 0.182 [0.151, 0.212] | 281 / 161 / 98 | 1.4e-21 | cold (-0.050) |
| learning.recommend+catalog | recency | 0.020 [0.004, 0.038] | 142 / 289 / 109 | 0.043 | contradictory (-0.028) |
| learning.recommend+catalog | hybrid | -0.013 [-0.030, 0.005] | 133 / 263 / 144 | 0.55 | cold (-0.177) |

NDCG cross-check against sklearn.metrics.ndcg_score: 4860 rows, max abs diff 2.22e-16.

## Lesson plans

| system | contexts | needed coverage | needed precision | waste s | first useful | revisit recall | vs order_fill coverage | hard failures |
|---|---|---|---|---|---|---|---|---|
| order_fill | 1218 | 0.876 [0.849, 0.901] | 0.554 | 392 | 0.426 | 1.000 | – | 0 |
| order_fill_verified | 1218 | 0.880 [0.854, 0.906] | 0.588 | 333 | 0.459 | 1.000 | 0.004 [-0.007, 0.016] | 0 |
| ceiling | 1218 | 1.000 [1.000, 1.000] | 1.000 | 0 | 1.000 | 0.718 | 0.124 [0.099, 0.151] | 0 |
| evals.baselines.initial+catalog | 1218 | 0.932 [0.913, 0.952] | 0.597 | 338 | 0.476 | 1.000 | 0.056 [0.037, 0.077] | 0 |
| evals.baselines.goal+catalog | 1218 | 0.943 [0.926, 0.961] | 0.605 | 333 | 0.504 | 1.000 | 0.067 [0.046, 0.090] | 0 |
| learning.recommend+catalog | 1218 | 0.943 [0.926, 0.961] | 0.605 | 333 | 0.504 | 1.000 | 0.067 [0.046, 0.090] | 0 |

### Plan guardrails (contexts affected)

| system | plan_empty | plan_incomplete | plan_missed_revisit | plan_skip_on_practice |
|---|---|---|---|---|
| order_fill | 0 | 0 | 0 | 0 |
| order_fill_verified | 0 | 0 | 0 | 0 |
| ceiling | 321 | 122 | 42 | 66 |
| evals.baselines.initial+catalog | 0 | 0 | 0 | 0 |
| evals.baselines.goal+catalog | 0 | 0 | 0 | 0 |
| learning.recommend+catalog | 0 | 0 | 0 | 0 |

Hard: plan_type, plan_unknown_lesson, plan_duplicate, plan_over_budget, plan_prereq_unmet, plan_rewatch, seek_invariance, nondeterministic, mutated_input, exception. Others are warnings.

## Reasons

| system | n | hard failures | warnings | sample |
|---|---|---|---|---|
| evals.baselines.initial+catalog | 540 | – | {'reason_digit': 34} | Matches your interest in Standard forms. You have what you need to start. |
| evals.baselines.goal+catalog | 540 | – | {'reason_digit': 19} | Matches your interest in Handling exceptions. It helps to cover Foundations first. |
| learning.recommend+catalog | 540 | – | {'reason_digit': 19} | Matches your interest in Standard forms. |

## Ranking guardrails

| system | failures | warnings | p50 ms | p95 ms |
|---|---|---|---|---|
| ceiling | – | {'rec_unreachable': 252} | 0.00 | 0.01 |
| hybrid | – | {'rec_unreachable': 235} | 0.06 | 0.08 |
| learning.recommend+catalog | – | – | 0.36 | 0.42 |
| evals.baselines.goal+catalog | – | – | 0.36 | 0.41 |
| recency | – | {'rec_unreachable': 83} | 0.06 | 0.07 |
| interest | – | {'rec_unreachable': 199} | 0.04 | 0.05 |
| evals.baselines.initial+catalog | – | {'rec_unreachable': 27} | 2.63 | 3.06 |
| popularity | – | {'rec_unreachable': 528} | 0.01 | 0.01 |
| order | – | – | 0.00 | 0.00 |
