# What will a learner open next?

In an offline replay of [Stanford’s public MOOC data](https://snap.stanford.edu/data/act-mooc.html), Orbit placed the learner’s next activity in its first three suggestions 79.4% of the time. That’s 32,703 matches across 41,175 actions. Its first suggestion was right 51.3% of the time, 21,133 actions.

## What changed

Orbit now takes a second look at its first suggestions before it orders a learner's courses, and that look notes how long the learner has been away. It reads the time away as one of five bands, from under ten minutes to more than three days. The top-three figure rose from 76.8% to 79.4%, 1,063 more matches on the same actions. The time away accounts for 829 of them.

## Show the dashboard

As Asha, first play a few seconds of **Reading contour lines**, then **Why the Moon changes shape**, then **Mixing coloured light**, in that order. The sample student's starter history has no clock, and Orbit does not invent one, so it needs three visits made now. Then, under **My courses**, open **Why this order?**. It says the order uses the lessons watched, the time between visits and how long it has been since the last one. Show how a learner can turn off personalisation and still follow the course plan.

## How to read the numbers

Orbit scored 0.6692 on mean reciprocal rank and 93.82% on top-ten matches. The [published comparison](https://arxiv.org/pdf/2401.01243#page=19) reports 0.630 and 91.2%, the best published result we found on this public log. Rank gives more credit for earlier matches. A match in first place earns one point, second place earns half a point and third place earns a third.

The test covered 1,760 learners and 97 possible activities, including repeats. When we resample learners, Orbit’s rank score stays between 0.663 and 0.675 and its top-ten figure between 93.4% and 94.2%. Both ranges sit above the published figures.

## What not to claim

- Say “above the best published result we found on this public log”. Don’t say record or state of the art. No leaderboard exists for this task.
- This is Orbit’s third measurement on the same test period. No setting was chosen on it, but it is a repeat measurement.
- The study may have refreshed its predictions at different times, and we have no per-learner results for it. The comparison is context, not a head-to-head test.
- The test measured recorded choices. It did not measure learning gains or new course enrolments.
