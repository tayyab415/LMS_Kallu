# Does the profile change the next useful action?

Internal, 19 December 2026. [Practice protocol](PROTOCOL.md) · [Ranking protocol](RANKING.md) · [Frozen configuration](rank-freeze.json) · [New simulation results](ranking.json) · [Checks on the current code](routing-replay.json)

## From a mistake to a different question

We replayed the [previous](before/results.json) and [current](after.json) routes through Flask in temporary stores. Each of 54 topics has two immediate questions, each with two wrong alternatives. All 216 mistakes preserved the gap in both versions. The new version adds a specific note and a timestamp for all 216. It distinguishes the two errors on all 108 questions. A pass on an unrelated topic could not clear the gap in any of the 108 checks.

Different strings might still say the same thing. Two AI readers took complementary halves of the bank. Each saw a note and both mistaken choices, without the other note. They matched [207 of the original 216](content.py) to the intended error. A separate [blind solve](later-votes.json) agreed with 54 of 54 later keys. After reviewing flags, we changed 20 notes and three later questions. A [fresh mixed review](followup-votes.json) matched all 23 revisions and 23 unchanged controls. We clarified the wording of one mirror question afterwards. This is a review of material from the same small catalogue. It does not measure later recall by learners.

[The clock test](later-flow.json) advances a test clock across the 24-hour cutoff. Of 216 later submissions, 108 were correct and 108 were deliberately missed. The server rejected all 216 stale submissions from a second tab. We exercised 108 hints, 108 postponements and 108 dismissals without awarding a pass. This delay is a product choice. We have no evidence that it is optimal. The profile separates first tries, follow-ups and later reviews. A closed review and a played clip confer no knowledge credit.

[The replay test](replays.json) requested a clip at every topic, checked a byte range and examined the media. All 54 were silent 18-second H.264 clips with 432 frames. On this Mac, a first request took 521 ms at the median, 711 ms at the 95th percentile and 891 ms at most. The median repeat was 0.92 ms. The [renderer](../../learning/clips.py) uses a completed part of the existing film and three prepared captions. These times exclude network transfer to another device and do not measure generation of new footage.

## Which courses appear first?

The [ranker](../../learning/suggestions.py) considers explicit interests and readiness. Recent distinct courses can help a related subject compete. Additional suggestions get a small bonus for covering another stated interest. The [application](../../learning/routing.py) removes hidden and unavailable options before giving a reason. Hiding is reversible and preserves the course map.

We froze the rules after tuning on 540 simulated profiles. We then sampled 12 new catalogues, each with 216 simulated learners. No course ID, learner ID or nonempty profile overlapped earlier samples. Empty profiles naturally repeated. nDCG@3 rewards placing relevant future choices earlier among three results. An interest counts only when the catalogue has an eligible match. The interest column averages the share covered for the 1,676 applicable profiles.

| Method | nDCG@3 | Any future choice in three | Interests represented |
|---|---:|---:|---:|
| Previous ranker | .3608 | 67.7% | 62.3% |
| Current ranker | .3702 | 68.4% | 71.6% |
| Without activity | .3553 | 67.5% | 78.9% |
| Without stated interests | .3628 | 67.3% | 35.1% |
| Another learner’s interests | .3515 | 65.4% | 36.1% |
| Population reference | .3834 | 71.5% | 68.2% |

- The paired nDCG gain was .0094, with a 95% interval of .0033 to .0163 from resampling whole catalogues. Ten of twelve improved. The change in any hit was less certain, +0.7 percentage points with an interval of −0.5 to +1.8.
- Interest coverage improved in all twelve catalogues, +9.3 percentage points with an interval of +7.2 to +11.5. Using activity traded some coverage for better prediction. When behaviour conflicted with interests the previous ranker scored .443 and the new one .438.
- The population reference had access to other learners’ demand. It had the best raw ranking score. The eligibility check flagged 1,630 recommendations with no reachable new lesson and 34 entirely known courses. Those counts overlap. The two app rankers had zero hard failures. We also checked 5,976 plans.
- The [routing corrections](replay_routing.py) fixed [seven focused regressions](../../tests/test_suggestions.py), including millisecond rounding and seek spam. Replaying the same simulations changed none of the 2,592 rankings or 5,976 plans. These are familiar scenarios from a simulated population.

The [Canvas Network replay](registrations.json) covers 6,207 previously seen 2015 Q1 choices from [Canvas Network, Instructure, Inc.](https://doi.org/10.7910/DVN/1XORAL). It has enrolments alone, without stated interests or playback activity. All ordered lists stayed identical, with 1,033 hits and nDCG@3 of .0973 in both versions. See the [earlier held-out comparison](../../reports/learner-evaluation.md) for the older engines. Separate studies ask which [page a learner will open](../pacing/README.md) and whether a [first attempt will be correct](../knowledge/README.md). Each has its own data, controls and interpretation. No fitted coefficients or raw records entered Orbit.

## Storage and reproduction

The [SQLite store](../../learning/storage.py) writes new answers to a separate table, leaving old answers alone when playback advances. At 108 submitted answers the editable profile went from 23,354 bytes to 13,078 plus 108 answer rows. This is the size of the rewritten record only. In this small test the median write increased from 1.48 to 1.58 ms. We cannot claim an overall reduction in storage or latency. The [playback and search replay](../excerpts/README.md) tests another boundary. Searching cannot update progress.

Run from the project root. Use temporary stores for tests. The first five commands check existing data without a network request. The registration comparison also needs the ignored public data cache from [the fetcher](../replay/fetch.py).

```sh
python3 -m evals.profiles.delivery
python3 -m evals.profiles.later_flow
python3 -m evals.profiles.rank verify
python3 -m evals.profiles.replay_routing
python3 -m evals.profiles.revisions
python3 -m evals.profiles.registrations
```
