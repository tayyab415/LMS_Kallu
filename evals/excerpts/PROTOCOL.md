# Can the learner check a search result before playing it?

Internal integration study. 18 December 2026. The [API replay](../profiles/search-flow.json) returned earlier alternatives even when no labelled chapter had finished. We want to help a learner inspect a possible match. A search result remains a suggestion and cannot alter grades. This test measures the relevance of a displayed excerpt. It cannot measure the learner's decision.

## Fixed comparison

Keep all chapter rankings and display cutoffs unchanged. For each returned section split the narration at sentence boundaries and keep the complete diagram description as a separately labelled option. Take the single line with highest cosine similarity to the same local query vector. Encode these lines once, without titles, using the same document prefix, 256 dimensions, half precision and first-index tie breaking. No additional model use at search time. Do not use any request, question, answer or profile when creating the document vectors. Do not generate or edit the lines.

Use the 108 answerable requests in the [second author set](../discovery/queries.json). The requests are already exposed. The new judgements of which line to show are independent. For each query take the primary target and assess which of its lines would help a learner recognise the specific step or picture. Count any target that has no adequate line as a miss. Compare with showing the first spoken sentence, the last spoken sentence, or always showing the picture description. These baselines all see the same correct chapter. Also report results restricted to primary targets actually returned to the learner and by query category. Never use query type to select the line.

Mix in the top earlier alternative, where present, and the first displayed result of each global search where the first choice was unlabelled. Deduplicate identical request–chapter pairs. Score those groups separately. An earlier line can be relevant to a question even if the subsequent explanation is stronger. Reviewers judge only whether the text helps recognise the requested moment. They must be able to pick none. Do not use the grades to change the chapter labels.

## Decision

Save a hash of the methods, inputs and predictions before grading. Two reviewers see the question, lesson and section titles and all shuffled candidate lines. Hide whether the section is a target and which line any method selected. Mix in six easy positive and six absent controls. Require each reader to get ten of twelve exactly, with at least five of six absent controls correct. A line counts as useful only if both agree. Record how often their sets agree and report the two individual rates. Keep scores separate from earlier retrieval accuracy.

Require at least eight more jointly useful target excerpts than the strongest fixed line policy across 108 target cases. Require at least 60 useful excerpts, no degradation of more than two hits in any of the English, Hindi, Hinglish or visual groups compared with that same fixed baseline, no changes to the ordered result IDs and no departure from the supplied text or time boundary. Show the matched estimate with 10,000 resamples over primary lessons (seed 181226). If unsuccessful, keep the existing navigation without automatic excerpts. No second attempt on these judgements.
