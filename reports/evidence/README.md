# Evidence for the combined pull request

Captured on 28 Dec 2026 from the `integration/orbit-combined` branch, against a throwaway
server started with ten simulated classmates (`--classmates 10`) and a staff code.

| File | What it shows |
| --- | --- |
| `walkthrough.mp4` (1 min 57 s), `walkthrough.gif` (same, faster) | Learner dashboard and course order, a YouTube lecture playing inside Orbit, an explanation on pause, the Hindi page, then the teacher signing in, the class of 12, one student, rejecting a question, booking a live class, importing a Zoom attendance report, and the learner seeing that class. |
| `01-learner-dashboard.png` | Dashboard with the course order and its reason open. Retaken after the ranking change. |
| `02-course-with-lecture-credit.png` | A lecture course with the creator's credit. |
| `03-lecture-playing.png` | A lecture playing in the creator's own YouTube player, Orbit's controls under it. |
| `04-lecture-explanation.png` | The explanation for a finished section. |
| `05-teacher-class-of-12.png` | Teacher overview: Asha, Ravi and ten simulated students, each labelled. |
| `06-teacher-one-student.png` | One simulated student's page. |
| `07-teacher-question-review.png` | Question review beside the source moment. |
| `08-teacher-live-class.png` | A booked class. The meeting links are simulated and say so. |
| `09-teacher-attendance.png` | A Zoom attendance report matched to the class list. |
| `10-teacher-class-hindi.png` | The teacher overview in Hindi. |
| `11-learner-sees-live-class.png` | The booked class on the learner's dashboard. |
| `12-learner-dashboard-hindi-phone.png`, `13-course-hindi-phone.png` | Hindi at 390 px. |
| `15-why-this-order.png` | The dashboard after three visits in this session: the order now also uses how long the learner has been away, and says so. The starter history has no clock, so `01` shows the earlier sentence. |
| `14-teacher-lecture-source.png` | Question review for a YouTube lecture: creator credit, section notes and a link to the section on YouTube. Added after the audit. |

## How it was made

`python scripts/evidence.py shots` writes every screenshot except 03 and 04.

YouTube does not play a lecture to a browser driven by a script. The stream never arrives; the
same check fails the same way on the lectures branch before the merge, so it is not a change in
this pull request. Screenshots 03 and 04 and the video were therefore recorded in a normal
browser window against the same server setup, with the steps scripted in the page.

## Next-answer estimate, 29 Dec 2026

Written by the browser suites on the `feature/answer-model` branch (`tests/run_teacher_ui.py`,
`tests/run_ui.py`), not by `scripts/evidence.py`.

| File | What it shows |
| --- | --- |
| `16-teacher-next-answer-estimate.png` | A student's page with "Next answer, estimated": "About N in 10" per topic, the number of answers it rests on, and the line saying it has not been checked on this class. |
| `17-teacher-estimate-phone.png`, `18-teacher-estimate-hindi.png` | The same page at 390 px, and in Hindi. |
| `19-review-order.png` | A learner's profile with two reviews due: the missed topic first, the sentence about the estimate, and the reworded activity switch. |

## Meeting links (29 Dec 2026)

Written by `tests/run_teacher_ui.py` with Zoom pointed at a local stand-in (`tests/provider_fake.py`).
No picture here comes from a real Zoom or Google account: the link and the three names are the
stand-in's replies.

| File | What it shows |
| --- | --- |
| `20-live-classes-real-meeting.png` | Live classes with Zoom shown as connected: the new class carries "Real meeting" and a `zoom.us` link, the older one keeps "Simulated link". |
| `21-attendance-fetched.png` | The same class after "Fetch attendance from Zoom": two names matched to students, one not on the class list. |
| `22-real-meeting-phone.png` | The first screen at 390 px. |

Added 30 Dec 2026, from the same suite and the same stand-in. The stand-in answers the way Zoom's own
API definition says a free account is answered: HTTP 400 with code 200.

| File | What it shows |
| --- | --- |
| `meetings/zoom-free-plan.png` | "Fetch attendance from Zoom" on a free Zoom account. The teacher reads that attendance needs a paid plan. The list fetched earlier stays. |
| `meetings/zoom-free-plan-hindi.png` | The same message in Hindi. |

The check of the real services without an account has no pictures. Its evidence is a saved result:
[what the live servers answered](../../evals/meetings/results/2026-12-30.json), explained in
[evals/meetings/README.md](../../evals/meetings/README.md).

## Ask and voice, from the real service

Captured on 29 Dec 2026 from `feature/chat-voice` by `python -m evals.ask.evidence`. One throwaway server
with the chat and speech service connected, Chrome driven by a fixed script. Nothing was edited afterwards.
The words of every answer are in `ask/answers.json`.

| File | What it shows |
| --- | --- |
| `ask/ask-real-service.mp4` (46 s, no sound) | The session below from the first question to the declined one. A frame that sat still is held for at most 4 seconds. |
| `ask/01-ask-open.png` | The Ask tab on a film lesson before any question, with four starters for the section being watched. |
| `ask/02-film-answer.png` | A typed question. Two paragraphs, each citing a section, with the quote and a replay link. Answered in 3.3 s. |
| `ask/03-listening.png`, `ask/listen-english.mp3` | Listen pressed. The button reads Stop. The clip is what the trainee heard. |
| `ask/04-test-and-marking.png` | "Test me" set a question. The trainee answered that Earth's shadow causes the phases. The tutor marked it wrong and cited the eclipse lesson for where the shadow does apply. |
| `ask/05-worked-derivation.png` | A lecture. L{e^(-3t) cos 2t} worked in steps, citing the shifting rule and the table result from another lesson. |
| `ask/06-picture-of-working.png`, `ask/listen-formula.mp3` | A picture of handwritten working with a sign error. The tutor finds the wrong line and gives 4!/(s-3)^5. The clip is the first piece of that answer with its formulas spoken. |
| `ask/07-roman-hindi.png` | A question in Roman Hindi, answered in Roman Hindi with the same citations. |
| `ask/08-outside-the-course.png` | A cricket question. The tutor says it is outside the course and writes nothing else. |
| `ask/09-hindi.png`, `ask/listen-hindi.mp3` | The Hindi page, a Hindi question, a Hindi answer and its voice. |
| `ask/10-hindi-phone.png` | The same at 390 px. |


## The class archive, from the real service

Captured on 30 Dec 2026 from `feature/archive` by `python -m evals.archive.evidence`. One throwaway server
with the speech and chat service connected and the on-device encoder loaded, Chrome driven by a fixed
script. Nothing was edited afterwards. The search results and the words of every answer are in
`archive/answers.json`. The material is the sample set in `tests/fixtures/archive/`.

| File | What it shows |
| --- | --- |
| `archive/archive.mp4` (no sound) | The whole session: a trainer adds a handout, a recording, a Hindi circular, notes and slides, has the recording transcribed, then a trainee searches, opens a page and a minute, and asks six questions. A frame that sat still is held for at most 4 seconds. |
| `archive/trainer-handout-read.png` | The handout after upload: "Searchable · 5 passages" and, under "What was read", the text of each page. |
| `archive/trainer-transcript-offer.png` | A recording with no captions. The page states the minutes and the price before anything is spent. |
| `archive/trainer-transcribed.png` | The same recording after the trainer pressed the button: "Words from speech recognition", six passages with their times. The 2 min 16 s class took about 6 seconds. |
| `archive/trainer-archive.png` | The trainer's archive with five items. |
| `archive/trainee-dashboard.png` | The trainee's dashboard. The class links to its recording and its handout. |
| `archive/trainee-archive.png` | The trainee's archive, by course. |
| `archive/search-by-words.png` | "pass mark": page 4 of the handout, with the matching words marked. |
| `archive/search-by-meaning.png` | "What score do I need to clear the exam?" shares no word with the page. Page 4 is first, labelled "Close in meaning". |
| `archive/search-hindi-question-english-page.png` | The same question in Hindi finds the English page first. |
| `archive/search-english-question-hindi-page.png` | "Is dinner provided, and is it vegetarian?" finds page 1 of the Hindi circular first. |
| `archive/document-at-page.png` | A result opened: the handout at page 4. |
| `archive/ask-cites-the-page.png` | Asked beside the handout how the test is marked. Two paragraphs, each citing page 4 with its quote. |
| `archive/ask-english-from-a-hindi-circular.png` | An English question answered in English from the Hindi circular, quoting the Hindi sentence it rests on. |
| `archive/ask-not-in-the-material.png` | The Wi-Fi password is not in the material. The tutor says so and writes nothing else. |
| `archive/recording-search-inside.png` | The recording beside its transcript, with "rhodopsin" searched inside it. |
| `archive/ask-cites-the-minute.png` | Asked which star lies down and left of Orion's Belt. The answer cites 0:37 to 1:01 of the recording, and "Replay from 0:37" moved the player to 37 seconds. |
| `archive/ask-hindi-from-the-recording.png` | A Hindi question answered in Hindi from the Hindi part of the recording, as the speech service heard it. |
| `archive/ask-roman-hindi.png` | A Roman Hindi question answered in Roman Hindi with quotes from the recording. |

Across languages, search does not always put the right page first: see the measured rates in
[the report](../class-archive.md#measured). The two pictures above are cases where it did.

The browser suite `python tests/run_archive_ui.py` also writes screenshots of every state, including the
refusals and the phone layouts, to the ignored `.local/archive-ui/`. Those use stand-in services.

Two of those screenshots are kept here, because they show states the review of pull request #9 found wrong.
They come from the browser suite on the fixed code, with stand-in services.

| File | What it shows |
| --- | --- |
| `archive/review/document-scan.png` | A scan opened by a trainee. It showed "Page 0 of 0" with two dead buttons. It now shows its note, the original file and "1 page", with no page turner. |
| `archive/review/document-cut.png` | A deck longer than the server reads (the limit is set to six slides for this check). The page says Search and Ask cover it up to slide 6. |
