# Orbit on long lectures

**Partly.** On four held-out lectures, Orbit found the full supporting passage in the first three results for **31 of 48** questions. It almost never stayed quiet before the answer. It suggested something on **47 of 48** early searches and **21 of 24** absent topics. No search method passed. Use the results as places to look. A match alone gives little assurance that the lecture has answered the question.

- **No leaks observed.** All 498 checks of the frozen search stayed inside the correct lecture and pause, including rewinds. Both controls passed the same checks. An irrelevant passage from the past still counts as a false suggestion.
- **Sections improved, but remain approximate.** Vocabulary changes beat a four-minute timer. Boundary F1 within 30 seconds rose from 0.24 to 0.34.
- **Speed missed the target.** Warm median time was 655 ms against a target below 500 ms. First use of a question took 1,014 ms at the median.
- **Practice looked promising on the three development lectures.** Model judges passed and solved 25/25 quizzes and caught 25/25 planted defects.

## One held-out run

| Search | First of 48 | Top 3 of 48 | Early of 48 ↓ | Absent of 24 ↓ | Median / p95, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| BM25 keywords | 16 | 22 | 39 | 18 | 1.5 / 14 |
| Archive encoder | 22 | 31 | 47 | 21 | 1,396 / 3,239 |
| Frozen encoder with vector reuse | 22 | 31 | 47 | 21 | 655 / 1,774 |
| Required | ≥24 | ≥34 | ≤12 | ≤6 | median <500 |

The frozen search passed the language floor of 8/16 in each language. It found 12/16 in English, 9/16 in Hindi and 10/16 in Hinglish. BM25 found 10, 1 and 11 respectively. The encoder helped most on Hindi questions written in Devanagari.

Compared with BM25, the frozen search gained 18.75 percentage points in top-three hits (paired 95% interval +12.5 to +25). It also gave 16.7 points more early suggestions (0 to +29.2) and 12.5 points more absent suggestions (0 to +25). That rules out a preference for Archive under the study rules. Reuse returned exactly the same results as Archive on all 498 calls. All four paired differences against Archive were zero.

Each question was asked one second before its evidence started and two minutes after it ended, capped at the lecture end. Absent topics were queried at the end. A single result had to contain the complete labelled interval. We used whole cues in 36-second windows every 12 seconds, with centres at least 30 seconds apart.

The 120 timed searches included 48 immediate repeats. Only the question vector can be reused. Of 72 first uses, 95% finished within 2,219 ms for the frozen search. The Mac was under heavy, variable load. The methods ran in sequence. The timing gap cannot be attributed entirely to caching. Encoder startup took 5.7 seconds. Preparing 821 windows from scratch took 21.2 minutes across four lectures. That averaged 460 seconds per video hour. Loading the saved indexes averaged 0.21 seconds per video hour for the frozen search. Both costs are outside query timing.

## Finding teaching transitions

| Split and method | F1 within 15 s ↑ | F1 within 30 s ↑ | WindowDiff ↓ |
| --- | ---: | ---: | ---: |
| Development, timer | 0.154 | 0.340 | 0.458 |
| Development, vocabulary | 0.350 | 0.531 | 0.384 |
| Test, timer | 0.144 | 0.242 | 0.495 |
| Test, vocabulary | 0.177 | 0.340 | 0.404 |

Each lecture has equal weight. WindowDiff counts the share of sliding windows with a different number of boundaries from the reference. The vocabulary rule met all three conditions. It gained at least 0.05 F1 at 30 seconds, held up at 15 seconds and reduced WindowDiff. It took 0.54 seconds per video hour on test. The app’s authored chapters were outside this comparison.

## What changed on development

Three lectures supplied 36 answerable questions, 36 early attempts and 18 absent topics. Counts include abstentions as misses.

| Method | First | Top 3 | Early suggestions | Absent suggestions | Hindi top 3 | Median / p95, ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25, original | 14 | 19 | 30 | 12 | 3/12 | 1 / 4 |
| Archive, original | 20 | 23 | 30 | 11 | 7/12 | 705 / 3,392 |
| Archive, replay | 20 | 23 | 30 | 11 | 7/12 | 770 / 2,938 |
| 1. Reuse the last vector | 20 | 23 | 30 | 11 | 7/12 | 743 / 1,812 |
| 2. Add keyword scores | 20 | 22 | 31 | 12 | 6/12 | 398 / 908 |
| 3. Replay after declining calibration | 20 | 23 | 30 | 11 | 7/12 | 331 / 787 |

1. **Keep vector reuse.** Every result matched Archive across 336 calls, including rewinds. The app remembers one question vector per lecture in memory. It filters and ranks again on each seek. The median fell slightly against the same-run control. It was higher than in the original run. Machine load varied a lot. The same settings later measured 331 ms.
2. **Drop fusion.** It lost one Hindi hit and made both false-suggestion rates worse. Its top-three change against Archive was −2.8 percentage points (paired 95% interval −8.3 to 0).
3. **Keep the old cutoff.** We tried 525 pairs of minimum score and lead over the visible average. None reached 70% top-three accuracy. Of the 247 pairs that met both silence limits, the best found 14/36 answers. The best eligible pair (0.74, 0) tied the existing rates. No pair kept the required hits and reduced either error rate.

The frozen search uses the existing encoder and its per-result cutoff of 0.73928 (rounded). It reuses the last vector. The app still falls back to BM25 without the optional encoder. Search arguments and returned fields are unchanged.

## Practice items and limits

Blind model judges checked 25 AI-drafted quizzes from the three playable lectures. They solved all 25 to the keyed answer. All 25 passed six checks. The finished sections supported the question, exactly one option was correct, the key was right, distractors were plausible, the explanation was correct and useful, and the quote was verbatim and relevant. The judges flagged all 25 copies with one planted defect each. These results cover these quizzes only. Explanation cards and learning gains were outside the study.

Seven lectures from MIT OpenCourseWare and NPTEL ran 33–48 minutes each, 4.50 hours in total. This sample leaves the longest part of the 30–60 minute range untested. Courses and speakers can repeat across splits. Only English captions supplied evidence. Hindi and Hinglish questions tested cross-language retrieval. No video, slides or audio entered the search.

Model annotators from a different family wrote the search questions. Model judges from that family reviewed the quizzes. A second reader adjudicated the lecture labels. Boundary agreement within 30 seconds was 0.92–1.00 F1. Treat that as an upper bound. Some second readers saw a summary of the first reader’s boundaries. No students or teachers took part.

See the [protocol and dated addendum](PROTOCOL.md) and [aggregate results](results.json). Intervals use 10,000 paired resamples of whole lectures, seed 18122026. Three or four lectures give little information about uncertainty. A new claim needs new lectures. The private reports preserve the original baseline, each development step, calibration grid, freeze, reservation and one test run.
