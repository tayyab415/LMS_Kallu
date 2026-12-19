# Hindi caption sources

Private retrieval test. We used positions 6, 7, 8, 9, 11 and 15 in [Dr Gajendra Purohit’s probability playlist](https://www.youtube.com/playlist?list=PLU6SqdYcYsfIdsgzEZPlEz2PIn3gWgBtq). Each [listed source](sources.json) was checked against its public watch page, duration in whole seconds, playlist position, channel ID and presence of Hindi automatic captions. No full media or previews were collected.

Direct, anonymous subtitle requests returned empty responses. [FreeTranscriptAPI](https://freetranscriptapi.com/docs) returned Hindi timings for each public video ID. Its response gives the title, language and timed text. It omits the ID, so we compare the full title and language. The [adapter](fetch.py) keeps the original overlaps and trims eight cue ends that exceeded the declared duration. We did not verify the 2,248 cues against speech. Automatic Hindi captions can misread a sign or a mathematical term.

Run `python3 -m evals.pause.gp.fetch` to check local data, or add `--fetch` for public requests. File hashes protect against caption drift. The helper for anonymous requests lives in [the preceding capture](../../moments/gp/fetch.py). Only the source references, code and checksums are tracked.
