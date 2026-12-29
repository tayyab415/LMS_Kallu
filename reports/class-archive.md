# The class archive: what was built and what it measured

Internal. Names models and vendors. Nothing here goes into pitch material as written.

29 and 30 Dec 2026, branch `feature/archive`. The client's brief asks for "archival of class & study material". Before this branch a finished class could only point at a lesson already in the catalogue. Nothing could be uploaded.

## What a trainer and a trainee can do now

A trainer opens *Archive* on the teacher page and adds a file to a course: a class recording (MP4, WebM, M4A, MP3, WAV) or a document (PDF, DOCX, PPTX, plain text). The file can be filed under the live class it belongs to. The page shows each item's state, how many passages were read, and the text itself under "What was read". The trainer can rename, move and delete.

A recording gets its words one of two ways. The trainer attaches a captions file (VTT or SRT, as Zoom exports). Or, with the speech service connected, the page shows the recording's minutes and the price and the trainer starts a transcription. A transcription that stops keeps what it finished and resumes.

A trainee opens *Archive* and sees the material of the courses they have joined. Search looks inside every item. A result opens the document at its page or the recording at its minute. A recording plays beside its transcript and a transcript line seeks to it. A document reads page by page with the original one tap away. A class on the dashboard links to its recording and handout.

The tutor reads the archive too, from any lesson of the course and from an open item. A paragraph from a handout cites its page. One from a recording cites its minute. The server finds the quote in that page or minute before the page shows it, the same check a lesson quote gets.

## How it is put together

| Part | File | Note |
| --- | --- | --- |
| Storage, reading, passages, search, transcription | `learning/archive.py` | 1,200 lines. Tables `archive`, `archive_parts`, `archive_vectors` in the app's SQLite file. One background worker. |
| Routes for the trainer and the trainee | `learning/archive_routes.py` | Every route starts `archive_`. Uploads are streamed, sized and checked by content. |
| Tutor sources from the archive | `learning/server.py`, `learning/ask.py` | `/api/ask` takes an archive item in place of a lesson. |
| Trainee pages | `web/archive.js`, `web/archive.css` | List, search, document reader, recording player. |
| Trainer page | `web/teacher-archive.js` | Upload form, states, what was read, rename, move, delete. |
| Sample material | `scripts/archive_sample.py`, `tests/fixtures/archive/` | A handout (PDF), a Hindi circular (PDF), notes (DOCX), slides (PPTX), a narrated class of 2 min 16 s with captions. |
| Tests | `tests/test_archive.py`, `tests/archive_ui.cjs` | 87 tests and a 21-step browser suite. |
| Evaluation | `evals/archive/` | Two question sets, the public documents list, results, evidence scripts. |

Speech-to-text is Sarvam `saaras:v4` through `learning/speech.py`, at ₹0.49 a minute on 29 Dec 2026 prices. The tutor is the same `gemma4` chat model as Ask. The encoder for search by meaning is EmbeddingGemma-2 as a 4-bit ONNX file (166 MB), the same one the lesson search already loads. It runs on the server's own processor and sends nothing anywhere.

## Reading documents

Detail and sources: [research_notes/archive-reading.md](../research_notes/archive-reading.md).

- The sample files are read letter for letter: **101 of 101 sentences**, 18 of them Hindi (handout 45, Hindi circular 18, notes 13, slides 25). The check compares each sentence as written in `scripts/archive_sample.py` with what the reader got from the built file.
- A Hindi PDF printed from Chrome lost its vowel signs under plain extraction. The reader now uses the Unicode text the file notes beside its glyphs. poppler and PDFium were tried on the same page and both left stray spaces inside Hindi words.
- Eleven public government PDFs, 152 pages in all, were read as a test of files nobody here made. Two kinds of Hindi cannot be read from the file and are now left out instead of shown wrong: legacy fonts such as Kruti Dev (6 pages of one circular), and Hindi the file gives back scrambled (26 pages of a Word-made bilingual report). The item says which pages, to the trainer and to the trainee. Three pages across two files have no text at all.
- A scan with no text is stored and opened but not searched, and says so.

## Search

Search ranks passages two ways and merges the lists.

**By words.** BM25 over the passage's words. Hindi spellings are folded (nukta, chandrabindu, nasal consonant or dot), common plural and case endings are stripped, and a Roman Hindi question is also read as English through the app's word list. The result marks the passage's own matching words.

**By meaning.** Each passage gets a vector from the on-device encoder when it is read. A question's vector is compared with them. The 12 nearest above a similarity of 0.60 count. This finds the same thing asked in other words or in the other language. It is on only when the encoder's files are on the machine. Without them search is by words, as before.

**Merged.** Reciprocal rank fusion (k = 60), with the best match by words kept first. On the main question set that best word match was right 45 times in the 46 it existed. A search of one or two words that the archive holds is treated as a lookup and answered by words alone. A result found only by meaning is labelled "Close in meaning".

### Measured

The archive under test holds the five sample items and the eleven public documents in one course: 16 items, 379 passages. Every question goes through the route the browser uses. "Top 3" means a passage that holds the answer is among the first three results.

Main set, 66 answerable questions. The merge rule and the 0.60 floor were chosen on this set.

| Kind | Questions | Words only: first / top 3 | Words and meaning: first / top 3 / top 8 |
| --- | --- | --- | --- |
| Direct, English | 32 | 30 / 31 | 31 / 32 / 32 |
| Reworded, English | 8 | 3 / 3 | 7 / 8 / 8 |
| Hindi on Hindi material | 10 | 8 / 8 | 10 / 10 / 10 |
| Roman Hindi | 6 | 4 / 4 | 4 / 5 / 5 |
| Hindi question, English material | 5 | 0 / 0 | 1 / 4 / 5 |
| English question, Hindi material | 5 | 0 / 0 | 2 / 3 / 5 |
| **All** | **66** | **45 / 46** | **55 / 62 / 65** |

Held-out set, 33 answerable questions. I wrote these after the rules were committed (`99cbe0b`) and ran them once before changing anything. Later changes (the lookup rule for one or two typed words, a longer list of Hindi helper verbs that are not search terms) did not move these numbers. On the main set the helper-verb change cost search by words one Hindi question, which search by meaning still finds first.

| Kind | Questions | Words only: first / top 3 | Words and meaning: first / top 3 / top 8 |
| --- | --- | --- | --- |
| Direct, English | 8 | 7 / 8 | 7 / 8 / 8 |
| Reworded, English | 8 | 0 / 2 | 6 / 8 / 8 |
| Hindi on Hindi material | 5 | 5 / 5 | 5 / 5 / 5 |
| Roman Hindi | 4 | 4 / 4 | 4 / 4 / 4 |
| Hindi question, English material | 4 | 0 / 0 | 0 / 3 / 4 |
| English question, Hindi material | 4 | 0 / 0 | 0 / 3 / 4 |
| **All** | **33** | **16 / 19** | **22 / 31 / 33** |

A search takes 3.5 ms by words and 52 ms with meaning (median, on this M2 Mac, 379 passages). Making the vectors took about 0.33 s a passage, in the background, after the item is already searchable by words.

What the numbers say:

- Reworded questions are where meaning matters: 5 of 16 found by words, 16 of 16 with meaning (both sets, top 3).
- Across languages the right passage is in the top three for 13 of 18 questions and in the top eight for 18 of 18. It is first for only 3 of 18. The encoder is the limit here: its own ranking, with no words mixed in, put the right passage first for 4 of the 10 main-set questions.
- For a question nothing in the archive answers, search by meaning still returns its nearest passages (0 of 10 came back empty, against 8 of 10 by words alone). The encoder cannot tell "about this topic but not answered" from "answered". The label "Close in meaning" is the page's honesty about that, and the tutor is the part that says the material does not cover it.

## Transcripts

The sample class is 2 min 16 s of narration, five parts English and one Hindi, made with the text-to-speech service from a script. It was transcribed by `saaras:v4` in 6 seconds for ₹1.13. The table is the final run.

| Language | Words | Errors, strict | Errors after normalising |
| --- | --- | --- | --- |
| English | 387 | 27 (7.0%) | 0 |
| Hindi | 57 | 10 (17.5%) | 2 (3.5%) |

Strict counts every difference. The service writes "1200" where the script says "twelve hundred", "millimeters" for "millimetres", and Hindi without nuktas and with "20 से 30" for "बीस से तीस". Normalising treats those as the same word. The two Hindi errors left are "ना" for "न" and "आईपीएस" for "आईपीस" (eyepiece). The service does not return the same words every time: two earlier runs on the same file had one Hindi error. Search inside the transcript put the right passage first for 16 of 19 questions and in the top three for 19 of 19.

This is clean synthetic speech from a script. It says nothing about a real classroom recording with noise, accents and people talking over each other.

## The tutor on the archive

Each question was asked from a lesson of the course, as a trainee who has not opened the file would ask it. A question passes if the answer cites the right page or minute, states the fact (a fixed pattern per question), and is in the asker's language. An unanswerable question passes if no archive passage is cited as its answer.

| Set | Passed | Right place cited | Quotes claimed / passed the check | Median, slowest | Cost |
| --- | --- | --- | --- | --- | --- |
| Main, 72 questions | 71 | 65 of 66 | 81 / 81 | 0.94 s, 3.4 s | ₹7.59 |
| Held-out, 37 questions | 35 | 33 of 33 | 40 / 40 | 0.77 s, 2.5 s | ₹3.82 |

All 18 questions across languages passed: a Hindi question answered in Hindi from an English page, and the reverse, each quoting the page in its own language.

These are the final runs, saved as `evals/archive/results/2026-12-30.json` and `2026-12-30-held-out.json`. I read every flagged answer.

- **"bus kitne baje nikalti hai?"** (main) was answered with the return bus (22:15) from the Hindi circular, not the outbound bus (18:30) from the handout. The answer says it is the return bus. The question is ambiguous and the outbound bus's page was not among the passages found.
- **"kya laser pointer la sakte hain?"** (held-out) was asked in Roman Hindi and answered in Hindi script. The answer is right and cites the right page. The language is not the asker's.
- **"How many telescopes does the observatory own?"** (held-out, unanswerable) got: the material does not state the total, it only says each group of four shares one. That is a good answer. The rule counts it as a miss because it quotes a page.

The model is not deterministic. The main set scored 71, 71, 69 and 71 across four runs on the same questions. In the run that scored 69 (saved as `2026-12-29.json`) two correct answers used words the patterns did not expect: "the steadiness of the air" where the pattern wanted "steady", and "the illuminated part" where it wanted "lit". Both patterns were widened before the final run. The held-out set scored 35, 36 and 35. Its very first run scored 32 because I had labelled its four Roman Hindi questions as English. Their answers came back in Roman Hindi, which is right, so with the labels corrected that run is 36.

Two faults were found by reading answers, and fixed:

- A short Roman Hindi answer ("Wapsi ki bus 22:15 baje chalegi.") was tagged as English, so the English voice would have read it. The tag now also uses the fact that the question was in Roman Hindi. In the final runs every answer written in Roman Hindi was tagged as such.
- A correct paragraph was labelled "Beyond the course" because its quote skipped a sentence of the page. A quote may now be several sentences of one section with the gap marked, each one found word for word.

## Found in review and fixed

The review of pull request #9 (30 Dec) found six faults. Each now has a test that fails on the reviewed code.

| Fault | What happened | Now |
| --- | --- | --- |
| Header on archive pages | Search, the language switch and "restore samples" threw an error on an archive page, because the header asked the page for things only a lesson player has. | The header asks only for what a page offers. A recording comes back at the same second after a language change. |
| Two uploads at once | Each upload measured the free space before its bytes were counted, so two could together pass the archive's size. | Room is set aside when the page declares the file, and checked again as a file grows past what was declared. A file that fails, is removed or never arrives gives its room back. |
| Two transcription requests | Two requests for one recording both took its minutes from the allowance. Only one transcript was made. | The recording's state is claimed first, so the second request is refused and takes nothing. |
| Long files | A reader stopped at 1,500 pages, slides or parts (or 4 million characters) and the item looked complete. A long text file cut inside a letter was refused as "not UTF-8". | The item records that it was cut short. The trainer and the trainee are told how far Search and Ask reach. The text file is read up to the cut. |
| Delete during reading | An item deleted while its file was still being read got its passages written back, with no item left to delete them through. | Passages are written only if the item still exists, checked in the same transaction. Deleting removes the row, passages and vectors together. |
| Scans | A file with no readable text showed "Page 0 of 0" with two dead buttons. | The page shows its note, the original file and the page count, with no page turner. |

Reading the same code again for the same kinds of fault found three more, also fixed and tested:

- Minutes set aside for a transcript were lost if the recording was deleted before its turn came, or if its sound could not be cut into pieces. They now come back.
- An item deleted while its file was still arriving left the upload with a server error. It now gets a plain refusal and leaves no folder behind.
- Search kept each passage's word counts in memory. A search that overlapped a captions upload could keep counts for the old passages. The counts are now checked against the passages each time.

None of this changes how search ranks or what the tutor is given. The free part of the evaluation was run again on the fixed code: reading is the same, and all 72 questions get the same rank as before, by words and by words and meaning. No paid run was repeated.

## Checks

| Check | Result |
| --- | --- |
| Python suite | 868 passed, 483 subtests |
| Saved experiment checks (`evals.verify`) | 21 of 21 |
| Archive browser suite | 21 steps, 21 accessibility scans clear, no browser errors, no request left the machine |
| Ask, learner, teacher, lecture, lecture-library browser suites | passed (12, 55, 52 and 8 scans clear; lecture library clean) |
| Lecture player and offline recovery | 15 checks passed; passed |

## Decisions worth knowing

- **Scope grew during the build.** The agreed scope left search by meaning out and said the measurement would decide. The measurement found reworded and cross-language questions failing by words (3 of 8 and 0 of 10 in the top three), so I added it, under Tayyab's instruction to take the work through to finished. I also added exact Hindi PDF reading and the detection of unreadable Hindi, because the first reader showed wrong Hindi text.
- **Wrong text is worse than no text.** Hindi that cannot be read from a file is left out and the page says so. It is never shown, searched or quoted.
- **The best word match stays first.** A passage that shares the question's own words is the surer sign. Pure fusion put the right passage first 3 fewer times on the main set.
- **Meaning is optional.** The app starts and searches without the encoder. An encoder that fails turns itself off and search carries on by words.
- **Vectors wait their turn.** A file just uploaded is read before another file's vectors are finished, so a long document does not hold up the next upload.
- **The encoder was not compared with others.** It is the one already in the app. A comparison of encoders, and a reranker for cross-language first place, belong with `ml-intern` and have not been run.

## Not shown, and limits

- No trainer or trainee has used it. The material is a sample I wrote, plus public documents used only as other material in the search.
- Speech-to-text ran on synthetic speech only. A real class recording has not been transcribed.
- Scans and legacy-font Hindi are not read. That needs OCR and font conversion, which are roadmap items.
- One item is read up to 1,500 pages, slides or parts, or 4 million characters. A longer file says where the reading stopped and has to be split to be covered in full.
- Room for an upload and the transcription allowance are counted in the server's memory. That is right for one server process, which is how the app runs.
- Across languages the right passage is seldom first in the list. The tutor is not affected, because it reads the top eight.
- Search by meaning returns something for almost any question on the topic. It does not know when the archive has no answer.
- Roman Hindi rests on a word list. "baje" (o'clock) and "nikalti" (leaves) are not in it, and one question missed for that reason.
- A Hindi speaker has not reviewed the Hindi sample text, the Hindi interface strings or the Hindi answers.
- Recordings are not fetched from Zoom or Meet. The trainer uploads the file.
- An item's vectors include its title. Renaming an item does not remake them.
- The archive lives on the server's disk in one SQLite file and one folder. That is right for a pitch and one institute. Many sites would need object storage and a search service.

## Spend

About ₹60 on the archive, estimated from list prices: sample narration ₹4.8, question runs ₹45.8 (four main runs, four held-out runs, one trial), transcription ₹4.5, evidence ₹5.3. The running total is about ₹247 of the ₹300 cap. Check dashboard.sarvam.ai for the exact figure.
