# What line should the learner see before jumping?

Internal. The app now shows one existing line beneath a possible match. An exact sentence in quotation marks comes from the narration. A picture description carries **On screen**. The query stays local. A single query embedding scores both the chapter and the few candidate lines inside it. No text is generated for a search.

[Decision rules](PROTOCOL.md) · [Predictions sealed before grading](seal.json) · [Reader A](a.json) · [Reader B](b.json) · [Scores](report.json) · [Browser API replay](runtime.json)

## What the two readers agreed on

Two AI reviewers each saw 186 shuffled lists of lines. They could choose several or none. The two orders and IDs differed. They matched 12 and 11 of the 12 planted controls, including all six absent controls each. Only lines selected by both count. The 108 questions were already exposed. The judgements of individual lines are new.

| Given this section | Cases | First sentence | Last sentence | Picture note | Selected line |
|---|---:|---:|---:|---:|---:|
| Primary target supplied | 108 | 72 | 76 | 94 | **106** |
| Primary target returned in the first three | 98 | 65 | 68 | 85 | **97** |
| First alternative before a labelled section was eligible | 52 | 0 | 10 | 3 | 5 |
| First suggestion outside the answer labels | 19 | 1 | 1 | 1 | 1 |

These rows overlap. The first measures line selection under perfect chapter retrieval. It cleared the pre-set gain of eight with a paired gain of 12 over the strongest fixed policy, 95% interval 5 to 20 over 18 lessons. The two reviewers picked exactly the same set of useful lines for 72 of the 108 targets. Both approved the selected line on 18/18 English, 17/18 Hindi, 18/18 Hinglish and 53/54 picture prompts.

For the actual library, 97 of 108 prompts had both a returned primary target and an agreed useful line for that target. The learner still has to choose between up to three results. Earlier suggestions were usually unhelpful. The preview lets a learner see what the result contains. No test here shows that they will choose better or learn more.

## Delivery

[Search](../../learning/lookup.py) narrows the candidates before scoring any chapter or line. [The index](../../content/excerpts.json) contains 182 vectors for 128 complete spoken sentences and 54 diagram descriptions, 124,405 bytes in total. It binds the revision, catalogue and numerical bytes to a checksum. The text comes from the catalogue. Search remains usable when the optional line index is missing or stale.

The [original 686 requests](../profiles/search-flow.json) and [the same requests with previews](runtime.json) produced identical ordered chapter lists. All 994 returned lines matched their own source. Every displayed pair covered by the earlier blind packet matched its sealed prediction. No earlier request revealed a future chapter, even after a rewind. No change to the learner record. Warm median 58.11 ms and 95th percentile 83.49 ms in the local HTTP test client. This timing excludes browser debounce and rendering.

```sh
python3 -m evals.excerpts.judge
python3 -m evals.excerpts.judge --replay
python3 -m evals.profiles.search_flow --preview
```

The first command uses saved decisions. The second needs the original query embeddings. The third needs the local text model and exercises the actual app in a temporary database. To build a separate line index with that model, use `python3 -m scripts.build_excerpts --output .local/new-excerpts.json`.
