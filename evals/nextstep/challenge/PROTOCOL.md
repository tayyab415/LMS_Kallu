# Can past behaviour close the gap?

21 December 2026. [Sun et al., Tables 3 and 4](https://arxiv.org/pdf/2401.01243#page=19) report .630 MRR and .912 Recall@10. Seek a strict improvement on both for the [Stanford MOOC log](https://snap.stanford.edu/jodie/). Check later papers separately. No claims of a record on this local replay.

Use the [original split](../PROTOCOL.md), target pool, ties, inclusion of cold starts and same-second exclusion. The final 41,175 events are a **reused test**. Earlier aggregate scores have been seen. Fit only on the first 329,400 actions. Select by MRR on the next 41,174 actions subject to Recall@10 above .912. Lock the code, choice and weights before one new test comparison. Never select on test. Report the gap to the original saved predictions with a paired learner bootstrap, including failures on unseen activities.

No event label, action attributes, current query time, future delay or ordinal ID feature may enter the scorer. Only past activity identifiers, their observed gaps and completed cohort statistics. Check an immediate list separately by holding the list unchanged between actions by that learner. Confirm the exported scorer, recount the ranks from saved permutations and keep raw logs local. Keep the first scorer available for older local profiles. Avoid transferring the offline number to dashboard effectiveness.

## Selection details before scoring

Compare the past timing fit at 120, 220 and 380 rounds with a second fit that counts simultaneous events against their shared earlier history at 120, 220, 380 and 580 rounds. The original sequential counts remain available in both. Maximise validation MRR among candidates clearing Recall@10. Save both validation curves. Check the top 16 reranked scores against native inference for every event. Estimate 95% intervals with 2,000 resamples of whole learners, seed 20261221. The published numbers have no corresponding per-learner file here. Only the local comparisons are paired.
