# Blind lecture search test

The JSON file contains 132 requests. Its SHA-256 digest covers the UTF-8 bytes of `test.json`, including the last newline.

`b6faa1820be9245bc47a144ed7a568dc637f910828bff7d5441e9f94a1b04ff0`

## Coverage

| Request | Count |
| --- | ---: |
| English question | 36 |
| Hindi in Devanagari | 18 |
| Hinglish in Roman script | 18 |
| Visual request in English | 36 |
| Near miss | 24 |
| Total | 132 |

All 18 held-back videos contribute both marked sections. Each section has an English question, a request for a different detail in Hindi or Hinglish, and a visual request. Hindi and Hinglish alternate across sections. The near misses include eight requests in each language. The file mixes the requests so adjacent rows never share a video.

Only `q` is learner input. Keep all other fields private when testing. No other question sets, grades or search implementation informed this set. No retrieval or scoring ran.

## Evidence and timing

The six source lists under `evals/{transfer,workshop,secondpass}/sources/` define the 36 intervals. I matched video IDs and durations against the local cache metadata. Each timed row points to a specific cue in `why`. All 108 focus seconds are approximate.

- For 72 spoken details, `at` is the rounded midpoint of a caption covering the detail. The evidence gives its start in seconds. Each section's two spoken targets are at least 10 seconds apart.
- For 36 visual details, I inspected the cached storyboards. The sheet and tile numbers start at zero. Count tiles across each row, then down the sheet. Multiply the overall tile index by the sampling interval. For 24 frames I used the interval in `cadence.json`. For 12 transfer frames I rounded the reciprocal of the storyboard frame rate to the nearest whole second.
- Two sections had blank visual notes. Their timed frames show distinct cues. Those requests use only visible layout or markings. Small symbols in low-resolution previews can be unreadable.

Captions can drift, especially around spoken equations. The storyboard samples only part of the video. A focus second locates an example and does not establish the exact start or end of an explanation.

## Checks on the saved file

A local scratch script verified the following.

- All 132 IDs are consecutive and unique. All requests are unique before and after case, punctuation and Unicode normalization. Lengths range from 8 to 17 words.
- Every positive has a valid video and zero-based section index. Its focus falls in exactly one marked interval, including the start and excluding the end. All 72 caption references and 36 frame references resolve. Each near miss has null values for `lesson`, `topic` and `at`.
- The script checked for source IDs, author names, full lesson or section titles, episode references and timestamps. I reviewed the wording for answer hints, natural phrasing and differences between adjacent sections.
- No request shares five consecutive words with another request or with the checked text. The comparison covered the held-back descriptions, visual notes, titles and 4,414 caption segments joined in video order, plus the permitted titles for the other 12 videos. Tokenization kept Devanagari vowel marks with their letters.

## Limits

I screened near misses against the 18 held-back videos using the marked material, caption tracks and chapter headings. For the other 12 videos I used only the lesson titles. An unlisted aside or a caption error could hide a match. The checks do not establish semantic uniqueness across every spoken or on-screen detail.
