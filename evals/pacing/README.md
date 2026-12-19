# Does an individual's recent work help pick the next resource?

Internal. A separate [protocol](PROTOCOL.md) extended the [time-ordered replay](../nextcourse/README.md). It uses [OULAD](https://doi.org/10.24432/C5KK69), by Kuzilek, Hlosta and Zdrahal at the Open University, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The models were fitted to earlier activity from that dataset. Nothing in the learner app imports this study or its weights.

**Result.** A model with personal history placed something the learner first opened in the following week in the top three on 4,513 of 6,520 cases. Its cohort counterpart did so on 4,291. The cohort model still removes each learner's previously opened items. Both have exactly the same pool to rank. The estimated improvement in the primary ranking metric is **0.0298**, with a student-grouped 95% bootstrap interval of **0.0242 to 0.0353**. [Final scores](../nextcourse/results/final.json) · [additional paired calculation](paired.json)

## The single final comparison

There are 3,964 learners in seven modules in 2014J. A person may supply several prediction windows. Every window has at least one new resource opened and averages about 167 available candidates. nDCG@3 rewards placing the chosen resources earlier in a three-item list. Hit@3 counts cases with any relevant resource there.

| Method | nDCG@3 | 95% interval | Hit@3 |
|---|---:|---:|---:|
| Random expectation | .0254 | .0249–.0260 | .061 |
| Course ranker applied to resources | .0680 | .0636–.0726 | .133 |
| All prior demand | .1138 | .1076–.1201 | .212 |
| Resource type | .1300 | .1246–.1373 | .245 |
| Co-opens | .1723 | .1651–.1803 | .304 |
| Schedule | .3926 | .3825–.4027 | .586 |
| Recent demand | .4279 | .4179–.4388 | .631 |
| Weighted peer rule from development | .4466 | .4369–.4571 | .653 |
| Boosted trees with cohort data | .4550 | .4458–.4655 | .658 |
| Same training with personal features | .4848 | .4759–.4957 | .692 |

The personal model wins 1,523 paired comparisons, loses 1,059 and ties 3,938. Against recent demand the difference is +.0570 [.0498, .0646]. Each module contributes a positive difference against the cohort model, though one is under .001. This last breakdown is exploratory. The future-popularity diagnostic at .4771 sees next week's cohort counts but ignores personal history. It is neither a baseline nor an upper bound. The replay's additional field `recall@3` divides by the smaller of three and target count. It measures attainable hits, so we leave it out of the table.

## What was learned on development

[Data and measurements](development.json) · [Feature construction](features.py) · [Fit and export](fit.py) · [Portable scorer](score.py)

Validation on 2014B used 5,439 windows from 3,112 people. The logistic model improved from .4423 to .4610 with individual history. Shallow boosted trees improved from .4370 to .4663. Giving those trees somebody else's history while preserving exclusions brought them back to .4210. A recent-traffic rule scored .4271. The tree won selection against the logistic model by .0053, above the specified .002 margin. I repeated the fit before locking. The JSON model files and development scores had identical hashes both times.

Training is limited to earlier presentations and cutoff dates. The model sees type, planned release week, recency of cohort interest and co-open neighbourhoods. Personal features include co-open overlap with prior resources, type preferences and the difference between a resource's release date and the learner's recent work. Historical inputs end strictly before the cutoff. Identifiers are for joins and ties. We trained each arm independently. The comparison captures both the new features and refitting the trees.

## Rechecking

- `python3 -m evals.pacing.final --verify` checks the [lock](lock.json), official result, single execution receipt and consistency of the paired mean on this checkout with the original local cache. No additional evaluation occurs.
- `python3 -m pytest tests/test_pacing.py tests/test_nextcourse.py` runs 29 local tests including injected current and future events, eligibility, history swaps, negative weights, stable exports, pairing and the held-back split boundary. The tests use synthetic examples.
- Historical sequence in an empty experiment directory after preparing the replay was `python3 -m evals.pacing.fit`, `python3 -m evals.pacing.final --freeze`, then `python3 -m evals.pacing.final --confirm-holdout`. The last command made the one official comparison. It retained returned rankings in memory only, joined them back to the same cases, and exactly reproduced both original bootstrap summaries before computing the additional paired interval. The lock prevents retraining that experiment in place. The combined outputs contain no individual history.

A student must first be active to enter this sample. Dates are presentation bins. Resource availability comes from scheduled week where supplied. There are seven modules in one 2013–14 institution. The result estimates **which material people open in a structured class**. It says nothing about retention. The local catalogue has neither cohort traffic nor this timetable. Do not use these weights to select its courses or to estimate knowledge.
