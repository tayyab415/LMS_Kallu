# Lecture search probes: dev set

`dev.json` holds 141 learner search queries for retrieval over the 12 older YouTube lessons in `evals/teachers/gp.json` (6 Laplace lessons, Hindi speech) and `evals/teachers/threeblue.json` (6 linear algebra lessons, English). These lessons have 41 marked sections.

- File: `evals/lecture/probes/dev.json`
- SHA256: `82a27c868529a79382f014943d95a77f8bc7b3cf8fa8f229df2a53d93327ada6`
- Written 18 Dec 2026 by hand. No model, retrieval run or network call was used.

## Format

A JSON list. Each row is `{id, kind, q, lesson, topic, at, why}`.

- `id`: `ld001` to `ld141`.
- `kind`: `en`, `hi` (Devanagari), `hinglish` (Roman script), `visual` or `unknown`.
- `lesson`: lesson `id` from the teacher file. `topic`: zero-based index into that lesson's `chapters`. `at`: focus second inside that section.
- `why`: what the moment is and how its time was checked.
- `unknown` rows have `lesson`, `topic` and `at` set to null.

## Counts

| kind | rows |
|---|---|
| en | 41 (one per section) |
| hi | 21 |
| hinglish | 20 |
| visual | 41 (one per section) |
| unknown | 18 |
| total | 141 |

By source: 54 rows for the Laplace lessons, 69 for the linear algebra lessons, and 18 unknown. Every section has one `en` query and one alternate query. The alternates switch between `hi` and `hinglish` from one section to the next, in file order (gp-01 section 0 is `hi`). Each alternate asks about a different detail from the English query in the same section. Queries run 9 to 18 words, with a median of 15.

## How times were checked

- **Exact (46 rows):** the `en`, `hi` and `hinglish` rows for the linear algebra lessons. `at` is the start of the sentence in the official timed captions (`english_sentence_timings.json`).
- **Approximate (77 rows):**
  - All 54 Laplace rows. Text rows use YouTube's Hindi auto-captions, whose snippets start about every 2 to 3 s. The moment was read from 20 s bins, then pinned to a snippet, so allow ±10 s. Three rows allow ±15 s; their `why` says so.
  - The 23 linear algebra `visual` rows. They use storyboard tiles or the checked frame annotations in the teacher file, which give times to about ±5 s.
- **Visual rows:** each of the 41 has evidence. Thirty-five tiles were opened and viewed (`.local/teachers/frames/*.png`): all 18 Laplace sections and 17 linear algebra sections. The other 6 linear algebra rows use the filmmaker's checked "Real video frames" annotation at the stated second. No visual query was skipped.

## Checks run (local scratch script, all passed)

1. 141 rows. IDs run in sequence. Every row has exactly the seven keys. The three target fields are null only on `unknown` rows.
2. Every `at` falls inside its section's `start`–`end`.
3. Every text row has a token that appears in the captions near `at`: ±15 s for the Laplace lessons, −2/+15 s for linear algebra. Every frame-based visual row names a tile that exists, and the tile's second falls inside the section. Every annotation-based visual row matches a `~N s` time in that section's `visual` note.
4. Every query has 5 to 18 whitespace-separated words.
5. No duplicate queries after lowercasing and removing punctuation.
6. No run of 5 words is shared with any lesson title, section title, section text, visual note, concept, trap or caption track.
7. No query contains a creator name, the words "chapter", "episode", "video" or "lecture", a video ID, a lesson ID or a time code.
8. Script check: `hi` rows contain Devanagari. `en`, `hinglish` and `visual` rows contain none.
9. Section coverage: one `en` and one alternate per section, with the `hi`/`hinglish` alternation held.

The near-miss terms were also searched across all 12 caption tracks. "Eigenvalues" appears once, at 628 s in the linear algebra transformations lesson, in a list of coming topics. That moment is outside every marked section and teaches nothing.

## Near misses (`unknown`)

There are 18 adjacent topics: Z-transform, Fourier series, Dirac delta, Bessel J0, beta function, Bromwich inversion, Fourier transform of a Gaussian, eigenvalues, Gram–Schmidt, SVD, LU factors, quaternions, z-scores, integration by parts, trace and eigenvalues, Rodrigues' formula, De Moivre's theorem and Hermitian eigenvalues. Thirteen are in English, 3 in Hinglish and 2 in Hindi.

To exclude topics from the 18 later lessons, only their titles were read, from `evals/{transfer,workshop,secondpass}/sources/{gp,threeblue}.json`. Those lessons cover periodic functions, change of scale, ODEs, PDEs, heat and wave equations, three probability distributions, inverse matrices, column and null space, nonsquare matrices, dot and cross products, recovering an input, derivatives, the product and chain rules, and limits. Topics close to these were avoided: partial fractions, rank, Cramer's rule, cofactor expansion, error functions, binomial and Taylor series.

## Limitations

- The later lessons were checked by title only. A later lesson could still touch a near-miss topic in passing.
- The Hindi auto-captions contain transcription errors, so Laplace times rest on garbled text plus the section summary. The token checks confirm the words are near `at`; they do not prove the exact second.
- The timeline tiles are 320×180. Small printed details, such as the exact denominator on some slides, were not legible. Visual queries describe only what could be read.
- Many queries contain mathematical expressions that also appear on screen, such as `t cos 2t` or `(1, −2)`. These are the subject of the question, not copied wording. The 5-word check still passed on every row.
- One person wrote all the queries; no second annotator checked them. The phrasing has not been tested with real learners.
- No full transcripts or frames are committed. The scratch builder and validator are not committed either.
