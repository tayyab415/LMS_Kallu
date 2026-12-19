# Searching the 18 original short films

Internal. [Study design](PROTOCOL.md) · [Question writers' instructions](probes/PROTOCOL.md) · [Development choice](freeze.json) · [First test](results/test.json) · [Second test](../discovery/results.json) · [Results through the learner API](../profiles/search-flow.json)

## What the learner gets

The dashboard searches every chapter. **Search so far** restricts the index to completed chapters in the current lesson, even after a rewind. It returns up to three possible matches. Each links to the beginning of the chapter. A [source preview](../excerpts/README.md) helps the learner check it first. Opening a result gives no watch or practice credit.

A local [query encoder](../../learning/encoding.py) runs once. The [stored chapter vectors](../../content/moments.json) give equal weight to the title with spoken and visual notes, and three pooled picture embeddings sampled at 17%, 50% and 83% through the chapter. Each half uses 256 dimensions. A weighted sum is stored in half precision, so runtime needs the text model only. The [scorer](../../learning/find.py) uses dot products and a development cutoff of 0.710569. Inputs and encoder revision are checked. No raw user query is saved. If the model is unavailable, course titles and transcript navigation still work.

## Two question sets, one catalogue

The first author wrote 54 answerable development requests and four missing topics for six lessons. The first test covers the other twelve lessons. A second author then wrote [108 answerable prompts and 30 near misses](../discovery/AUTHOR.md) across all 18 lessons. That author saw the written visual notes. This favours text retrieval. The second test has one exact repeat. Neither test contains real learner queries.

| Search method | First test, first /108 | First test, three /108 | Second test, first /108 | Second test, three /108 |
|---|---:|---:|---:|---:|
| BM25 | 56 | 73 | 76 | 87 |
| Notes with picture descriptions | 74 | 90 | 93 | 104 |
| Three pooled frames | 46 | 60 | 40 | 61 |
| Ordered video, 768 dimensions | 49 | 70 | 50 | 75 |
| Video and notes together, 768 dimensions | 84 | 98 | 89 | 100 |
| **Current index** | **77** | **92** | **86** | **98** |

The table counts the actual displayed suggestions. Rejections count as misses. Before filtering, the current index ranked an acceptable section first on 82/108 in the first test, compared with 56 for BM25. Only the primary label counted in 79 of those 82. The correct chapter appeared somewhere in three for 101, falling to 92 after filtering. Of 100 shown first choices, 23 missed. The application also showed suggestions for 3/8 missing topics and 5/30 on the second test.

| Current index, within three shown | English | Hindi | Hinglish | Visual |
|---|---:|---:|---:|---:|
| First test | 31/36 | 14/18 | 13/18 | 34/36 |
| Second test | 17/18 | 15/18 | 13/18 | 53/54 |

We compared 98 variants on development and froze the choice before the first test. The stronger combined video and notes result on that test led to one [planned comparison on the second set](../discovery/PROTOCOL.md). It gained two displayed hits, below the three required. Its paired 95% interval for the change was −1.9 to +6.5 percentage points. It returned 6/30 absent topics. Excluding the repeated prompt preserved the two-hit difference, 99 versus 97 of 107. We kept the small index.

The ordered video control ranked the correct section first 53 times before filtering on the first test. Reversing its three frames gave 54. Median forward versus reverse cosine was .9990. This check gives no basis to claim motion understanding. The strength of notes alone on the second set also rules out attributing the full gain to the images.

## When a learner pauses

[686 local requests](../profiles/search-flow.json) reproduced both whole-library results. Restricting to the target lesson at the end of the primary section found it in 94 and 98 of 108 cases. Just before the first acceptable chapter ended, 140 requests had at least one older chapter available. Of these, 100 attracted a different suggestion. No response contained future evidence. Older material can be related but still unhelpful. This is why the interface offers navigation with a source line and keeps grading separate. See the [blind excerpt study](../excerpts/README.md) for the relevance check.

To check the saved studies on the original machine, run `python3 -m evals.find.run verify`, `python3 -m evals.discovery.run verify` and `python3 -m evals.profiles.search_flow --preview`. To run the app, only the [optional search setup](../../README.md#search-ideas-and-pictures) is needed. The [long recording comparison](../lecture/README.md) asks a different question.
