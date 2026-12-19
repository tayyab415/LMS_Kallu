# Find probes: protocol

Internal only. This is a blinded test of one question: when a learner describes what they need, does search land on the right moment in the 18 short course videos? No model, retriever or embedding has been run against these probes yet.

## What counts as the right moment

Each lesson is about 25 seconds long and has three timed chapters of 8 to 11 seconds (`content/catalog.json`). One chapter is one teaching point, so there are 54 in all. A chapter's start time is the timestamp the player seeks to. Finding the right chapter therefore means finding the right timestamp, to within one chapter.

Each probe lists `targets` as `lessonid.chapterindex`, with indices starting at zero. The first target is the most specific chapter that answers the probe. Any further targets are acceptable alternatives, either because the video repeats that picture or because another chapter answers the same need. Unknown probes have no targets.

## Basis

- Video answer localisation treats a health question as answered when the system returns the time span that shows the answer. MedVidQA has 3,010 hand-written questions with timestamped answers ([Gupta et al. 2022](https://arxiv.org/abs/2201.12888)), and TREC 2024 added a corpus-wide search step ([overview](https://arxiv.org/abs/2412.11056)). This is the same task at a smaller scale.
- Moment retrieval papers score the top result by temporal overlap: R1 at IoU 0.5 and 0.7, plus mAP on QVHighlights ([Lei et al. 2021](https://arxiv.org/abs/2107.09609)). Our chapters are fixed and short, so a chapter match is the IoU check, and no span regression is needed.
- Writers who can see the answer passage produce questions that share its words. That bias favours keyword search ([Lee et al. 2019](https://arxiv.org/abs/1906.00300), section on SQuAD). For that reason each probe was written as a learner's need, and the validator rejects any 4-word run copied from the target chapter.
- A useful finder must say "not covered" when that is true. The 12 unknown probes stay within the six subjects, but no lesson answers them.

## The set

| Split | Lessons | Teaching points | Answerable | Unknown | Total |
|---|---|---|---|---|---|
| dev | First lesson of each course (6) | 18 | 54 | 4 | 58 |
| test (sealed) | Second and third lesson of each course (12) | 36 | 108 | 8 | 116 |

Each teaching point has three probes:
- **en:** a conceptual English question in a learner's own words.
- **hi / hinglish:** a short learner-style paraphrase. The script alternates chapter by chapter in catalogue order: Devanagari Hindi, then Latin Hinglish. Each split has an even 50:50 balance.
- **visual:** what the learner remembers seeing or moving on screen. These were written after inspecting 1-frame-per-second contact sheets of every `media/*.mp4`. They do not come from titles or narration. Contact sheets were kept in `.local/find-authors/`, which git ignores, and never left the machine.

Probes are shuffled within each file, and ids (`fd001`, `ft001`) carry no label information.

## How to score a system

Run each probe as a query against the full 18-lesson catalogue, not only its own split, and keep the top 5 chapters. Then report the following, by split and by kind:

- **Chapter hit@1 and hit@3:** a hit means any target appears in the top results.
- **Lesson hit@1:** a hit means the lesson of any target appears first. The gap between lesson and chapter hit shows whether the system finds the right video but the wrong moment.
- **MRR@5** over chapters.
- **Strict hit@1:** a hit means only the first (primary) target counts. Report it alongside the lenient score.
- **Seek error:** the absolute seconds between the returned chapter start and the primary start. Report the median.
- **Unknown probes:** the share correctly declined, alongside the share of answerable probes wrongly declined. Choose the abstention threshold on dev only.
- Give Wilson 95% intervals. Each test kind has 36 probes, so one probe is 2.8 points.

## Blinding rules

1. Tune and inspect errors on `dev.json` only.
2. Do not open `test.json` queries while building. Run it once per frozen system, and record the system's commit hash before the run.
3. `MANIFEST.json` holds the SHA-256 of both files, and the tests fail if either changes. Any edit to the test file after a scored run invalidates that run.
4. Report only aggregates from test runs. Error analysis that quotes test queries turns them into dev material.

## Hygiene checks

`python3 -m evals.find.probes.validate` and `tests/test_find_probes.py` check:
- the schema, unique ids and valid targets;
- that primary targets fall inside their split;
- exactly one en, one paraphrase and one visual probe per teaching point;
- script alternation and script purity;
- the counts of unknown probes;
- no chapter ids or 2-word titles in queries;
- no 4-word runs copied from the target chapter's narration, visual note or titles;
- no near-duplicate queries (token Jaccard of 0.7 or more);
- no overlap between dev and test queries;
- no images beside the probes;
- that the manifest matches the files.

Mutation tests plant each fault and confirm the validator reports it. Test messages give rule names and ids, not sealed queries.

## Limitations

- One author wrote every probe after reading the narration. No real learner wrote any of them, and no native Hindi speaker has reviewed them. The share of query content words found in the target chapter is 0.20 to 0.28 for en probes and 0.18 to 0.19 for visual probes. Hindi probes score 0 because the narration is in English. That level still favours keyword search more than truly cold queries would.
- Visual probes are only as fine as one frame per second. Several chapters reuse a picture: the opening of the shutter and aperture lessons, the two halves of the moon-phase lesson, the dot and frame in the framing lesson, the 60%/40% bars in the rates lesson and the trend line. Those probes list the other chapter as an alternative, so strict hit@1 is the harder number for them. Test has 15 probes with alternatives and dev has 5. Six probes accept a chapter from another lesson.
- Every catalogue chapter has a written `visual` note. A text retriever that indexes those notes can answer visual probes without seeing any frames. Report which fields were indexed.
- The material is 18 short synthetic lessons. Results do not carry over to long lectures, where one chapter can cover several minutes.
- The 12 unknown probes are too few for a precise abstention rate. Treat them as a smoke test.
