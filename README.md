# Orbit

A local learner demo for the AI-based LMS brief. [Open Orbit](http://127.0.0.1:8765/) · [MVP upgrade, 20 Dec](reports/mvp-upgrade.md) · [Latest findings](reports/learner-improvements.md) · [Learner profile research](reports/learner-profile-research.md) · [Earlier evaluation](reports/learner-evaluation.md) · [Original walkthrough](explainers/learner-explainer/orbit.mp4) · [Captions](explainers/learner-explainer/orbit.srt)

## Start the demo

Use Python 3.11 and FFmpeg with `ffprobe` and H.264 support. Six courses, 18 short narrated films, WebVTT captions, two local typefaces, the reviewed practice sets and the lesson index are already here.

```sh
python3 -m pip install -r requirements.txt
./start.sh
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). **The six film courses work offline.** The two lecture courses stream from YouTube. Run `ORBIT_LECTURES=off ./start.sh` for the film catalogue alone. The default setup uses reviewed material and makes no remote model requests. Use `./start.sh --port 8766 --storage .local/rehearsal` and a separate browser profile for an isolated rehearsal. Cookies are shared across ports on the same host.

- A new browser starts with Asha’s sample record. Resume the Moon lesson at 0:13. Pause with **K**, try **Test yourself**, and keep the question open while replaying the lesson. After a miss, read the feedback for that choice and jump to its source. A different question on the same topic can clear the review. Repeating a revealed answer earns no credit.
- Choose **Explain a topic** and select a completed section. The explanation opens beside the paused lesson: a still from that section, three step cards and the lesson evidence with **Replay this part**. **Play the 18-second clip** turns the section into a silent captioned clip on request. The cards need no video encoder.
- Open the student menu from the avatar and switch to **Ravi**. He has the same number of passed checks as Asha but missed a different topic, so his next steps and their reasons differ. His interface, course text, questions, feedback and captions are in Hindi. Use **English | हिन्दी** in the header to switch any student. Search accepts English, Hindi and Hinglish. **Restore the sample students** brings Asha and Ravi back after **Start fresh**.
- The server prints `Teacher view: http://127.0.0.1:8765/teacher  (code NNNNNN)` at startup. Use `--teacher-code` to fix the code for a rehearsal. The teacher view shows both students, compares them side by side, separates results with help from results on their own, and reviews every question beside its source moment: approve, edit the wording or reject. **Live classes** schedules a Zoom, Google Meet or Microsoft Teams class. With no meeting account connected, the meeting link is simulated and labelled. [Connect Zoom or Google Meet](#meeting-providers) and a new class gets a real meeting. The calendar invite, the provider's attendance export import and the recording link are real. A scheduled class appears on the learner's dashboard. **Sign out** before handing the browser to a learner.
- Add `--classmates 10` to fill the teacher's class with ten simulated students beside Asha and Ravi (up to 30). Each is an ordinary learner record written by [`learning/mockclass.py`](learning/mockclass.py) and is labelled "Simulated student" in the teacher view. A learner can never open or see one.
- Open **The night sky** and use **Plan my time**. Choose 30 seconds, a minute or no limit. Try or skip the three questions. The suggested path uses whole lessons. Every lesson remains available on the course map.
- Open the profile from the avatar. Watched time, lessons watched, checks passed and topics to revisit stay separate. Hide or restore a suggestion. **Practice history** separates first tries, follow-ups and later reviews. A new problem becomes available 24 hours after the last eligible check on a topic. Opening its hint is recorded separately. **Start fresh** clears this browser’s learner record and preserves the activity preference.
- Hover, focus or tap the course overlay to see progress and what comes next. Press **?** for shortcuts. **Space/K** plays or pauses, **J/L** moves ten seconds, arrows move five seconds or adjust volume, **M** mutes, **C** toggles captions, **T** changes theatre mode and **F** toggles full screen. Double-tap either side to seek on touch devices.

## Next-answer estimate

Orbit times each practice and review answer on the server and keeps the time with the answer while the profile's activity switch is on. From a learner's earlier answers, the gaps between them and those times, [`learning/answers.py`](learning/answers.py) estimates how likely the next answer on a topic is to be right. When two or more reviews are due, a missed topic still comes first, then the one the estimate rates lowest. In the staff view a student's page shows "About N in 10" per topic, with the number of answers it rests on. The estimate has not been checked on Orbit's own learners and the page says so. On a public benchmark the model as the app runs it scores AUC .717, against .646 for a running average and .771 for the published method: [what was built and what holds](reports/answer-model.md) · [numbers and method](evals/answers/README.md).

## Dashboard suggestions

When **Why this order?** appears under **My courses**, open it to see how viewing order, the time between visits and the time since your last visit guide the first three cards. Orbit uses each course’s next eligible lesson and keeps your lesson plans intact. In your profile, switch off activity to clear the local viewing events and their timestamps. Two offline studies measure next activity prediction on a public dataset: the [first ranker](evals/nextstep/challenge/README.md) and the [second look that reads the time away](evals/nextstep/session/README.md). They do not establish learning gains.

## Meeting providers

Out of the box every live class gets a placeholder link on a reserved `.example` domain, labelled simulated. Set one provider's values in the environment before `./start.sh` and each new class on that provider gets a real meeting. Classes saved earlier keep their placeholder. Microsoft Teams is always simulated.

**No real meeting has been made yet, because no Zoom or Google account is connected.** What has been checked without one: every request Orbit sends matches Zoom's and Google's own machine-readable API definitions (`tests/test_meetings_contract.py`), the live servers know each address, method and grant type Orbit uses (`python -m evals.meetings.probe`, 9 of 9 on 30 Dec 2026), and the whole flow passes against a local stand-in for each provider (`tests/test_meetings.py`). The method and its limits are in [evals/meetings/README.md](evals/meetings/README.md). The sources, the limits of free accounts and the step-by-step account setup are in [research_notes/meeting-integrations.md](research_notes/meeting-integrations.md).

| Variable | What it is |
|---|---|
| `ORBIT_ZOOM_ACCOUNT_ID`, `ORBIT_ZOOM_CLIENT_ID`, `ORBIT_ZOOM_CLIENT_SECRET` | The three values on the **App credentials** page of a Zoom Server-to-Server OAuth app |
| `ORBIT_ZOOM_USER` | The host's Zoom sign-in email. Required: Zoom's page for this app type says to name the user and not to use `me` |
| `ORBIT_GOOGLE_CLIENT_ID`, `ORBIT_GOOGLE_CLIENT_SECRET` | A Google Cloud OAuth client of type **Desktop app**, with the Google Meet REST API enabled |
| `ORBIT_GOOGLE_REFRESH_TOKEN` | Printed once by `python3 -m scripts.google_meet_consent` after you sign in |
| `ORBIT_TIMEZONE` | Optional, for example `Asia/Kolkata`. Set it when the server's clock is not in the teachers' time zone |

- **Zoom** needs the scopes `meeting:write:meeting:admin` and `meeting:delete:meeting:admin`. A free Basic account caps each meeting at 40 minutes. **Fetch attendance from Zoom** also needs `meeting:read:list_past_participants:admin` and a Pro plan or higher. On a free account the teacher is told it needs a paid plan. Zoom returns nothing for a meeting only one person joined, unless the account setting for one-person meetings is on.
- **Google Meet** needs the scope `https://www.googleapis.com/auth/meetings.space.created`. Google's quickstart asks for a Workspace account. A consent screen left in "Testing" issues a refresh token that stops after 7 days.
- **Live classes** in the teacher view shows each provider as connected or not. A real link carries a **Real meeting** label. If a connected provider refuses or does not answer, the class is not saved and the teacher sees why. Orbit never swaps in a placeholder.
- **Delete class** cancels the Zoom meeting too. If Zoom cannot be reached the class is still deleted and the teacher is told the meeting remains. Google has no call to delete a Meet link, so it keeps working.
- Keep these values out of the project folder and out of Git. Orbit reads them from the environment on each call, keeps tokens in memory and writes none of them to the database or a log. Values that are only partly set refuse new classes on that provider.

## Ask and voice

*Ask* is the fourth tab beside every lesson. With no service connected it answers from the course's own words: the matching sections, quoted, with replay. Prepared explanations can still be listened to, because their 144 clips ship in `media/voice/`.

With `SARVAM_API_KEY` in the environment, `./start.sh --live` connects the tutor and the voice:

- A trainee types, speaks, attaches a picture or attaches the paused frame. The answer comes in English, Hindi or Roman Hindi to match the question.
- A paragraph from the course cites a section and quotes it. The server finds the quote in that section before the page shows it. Anything else is labelled "Beyond the course".
- *Listen* reads an answer aloud, a piece at a time. "Test me" sets one question and marks the reply.
- The server keeps no question, picture or recording.

| Option | Default | Meaning |
| --- | --- | --- |
| `--questions N` | 300 | Most answers, and most spoken questions, for this process. |
| `--speech N` | 60000 | Most characters read aloud for this process. |
| `--course-only` | off | The tutor may not add a paragraph of its own. |

Each trainee is also limited to 15 questions, 20 spoken questions and 40 clips in any five minutes. Typed answers cost about ₹0.10 each on 29 Dec 2026 prices, and reading 700 characters aloud about ₹1.40. [What was built and measured](reports/chat-and-voice.md) · [pictures and a recording](reports/evidence/README.md#ask-and-voice-from-the-real-service).

`python scripts/voice_pack.py` lists prepared explanations with no clip and costs nothing. Add `--make` to record them, which costs money. An explanation with formulas is read from its written spoken form in `content/spoken.json`. `--score` compares every clip's transcript with its words again, with no calls.

## Class archive

A trainer adds class recordings and study material to a course from the *Archive* tab of the teacher page. A trainee finds them on their own *Archive* page, searches inside all of them, and asks the tutor about them.

- **What can be added.** Recordings: MP4, WebM, M4A, MP3, WAV. Documents: PDF, DOCX, PPTX, plain text. The file must be what its name says. An item can be filed under the live class it belongs to, and then the class on the trainee's dashboard links to it.
- **Where the words come from.** A document is read page by page, or slide by slide. A recording takes its words from a captions file (VTT or SRT, as Zoom exports) or, with the speech service connected, from a transcription the trainer starts after the page has shown the minutes and the price.
- **Hindi.** A PDF printed from a browser is read letter for letter. Hindi set in a font from before Unicode, or given back scrambled by the file, is left out and the item says which pages. A scan with no text is kept and opened but not searched.
- **Search.** By the words of a passage, with Hindi spellings and plurals folded together and Roman Hindi read as English. When the on-device encoder's files are in `.local/gemma` (see [Search ideas and pictures](#search-ideas-and-pictures)), also by meaning: the same thing asked in other words, or in the other language. Such a result is labelled "Close in meaning". The server prints which search is on when it starts.
- **Ask.** The tutor reads the archive of the course from any lesson and from an open item. A paragraph from a handout cites its page, one from a recording cites its minute, and the link opens there. The quote is found in that page or minute before it is shown.
- **How much is read.** Up to 1,500 pages, slides or parts of one file, or 4 million characters. A longer file is kept whole and opens whole, and the item tells the trainer and the trainee where the reading stopped. Split the file to have all of it searched.
- **Who sees what.** A trainee reaches only the archive of a course they have joined. Only a signed-in trainer adds, renames, moves or deletes.

| Option | Default | Meaning |
| --- | --- | --- |
| `--archive-mb FILE TOTAL` | 200 2000 | Largest upload, and the size of the whole archive, in MB. |
| `--transcribe MINUTES` | 0 | With `--live` and `SARVAM_API_KEY`: minutes of recordings this process may put into words. 0 leaves transcripts to captions files. |

Transcription cost ₹0.49 a minute on 29 Dec 2026 prices. `python scripts/archive_sample.py` rebuilds the sample handout, Hindi circular, notes, slides and narrated class in `tests/fixtures/archive/`; the narration costs about ₹5 and the rest nothing. [What was built and measured](reports/class-archive.md) · [pictures and a recording](reports/evidence/README.md#the-class-archive-from-the-real-service).

## Real lectures

Two more courses use real lectures: **Laplace transforms** (six lectures from Dr.Gajendra Purohit’s [Laplace Transform 2.O](https://www.youtube.com/playlist?list=PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG) series, in Hindi) and **Essence of linear algebra** (six lectures from [3Blue1Brown](https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab)).

**The lectures are embedded from YouTube and belong to their creators.** Orbit plays them in YouTube’s own player and stores no video, audio, frames or captions. Each lesson page names the channel and links to the original video. The section notes, questions and explanations in [content/lectures.json](content/lectures.json) and [content/lecture-bank.json](content/lecture-bank.json) are Orbit’s own words.

- **Orbit’s controls sit in a strip under the picture.** They drive YouTube’s player and cover none of it.
- **These lessons need a connection.** The rest of the app still starts and works offline. If the embed is blocked, the lesson shows its section list with a **Watch on YouTube** link at each start time. Mark a section as watched and its questions open.
- **Each lesson uses three sections of its lecture.** Only seconds played inside those sections count. A lesson is watched at 90% of them. Intros, sponsor messages and other examples neither help nor hurt.
- **A section opens for practice once it has been played.** The pause must be past its end and 90% of it must have played. A seek moves the pause point and earns nothing. A mark made without the embed opens practice and adds no watch time.
- **Search inside these lectures is off.** Title search finds them. Their sections are not in the on-device index.
- `python3 -m evals.lectures.check` checks all 120 answer keys. It recalculates 106 and compares the other 14 with separately recorded judgments. [The checker](evals/lectures/check.py) explains how.

## Search ideas and pictures

Searching by title always works. For optional on-device search inside videos, stop the app, install the text encoder once, then restart. This downloads [four pinned files](scripts/setup_search.py) totalling about 207 MB. The check verifies the local files without downloading anything.

```sh
python3 -m pip install -r requirements-search.txt
python3 -m scripts.setup_search
python3 -m scripts.setup_search --check
./start.sh
```

Try “Why do photos blur?” from the dashboard. In a lesson, open **Transcript → Search so far**. An empty search lists recent sections. A query searches only sections finished by the current position, including after a rewind. A quoted line is narration. **On screen** describes the picture. A result is a navigation suggestion and can be wrong. Search phrases stay local and are excluded from the learner record.

For a separate developer experiment, the [recording tool](scripts/recordings.py) accepts WebVTT files. The file stem identifies the recording. Building replaces the selected snapshot. The search reads one question per line and returns up to three passages. The optional time limit requires a recording ID.

```sh
python3 -m scripts.recordings --index .local/demo.npz build media/*.vtt
printf '%s\n' 'What is a waxing Moon?' | python3 -m scripts.recordings --index .local/demo.npz search --lesson phases --until 30 --evidence
```

This tool uses raw captions. Its [long lecture tests](evals/lecture/README.md) show why it remains separate from the reviewed short lessons.

## Lecture library

Optional full-length lectures (30 to 40 minutes each, from MIT OpenCourseWare and NPTEL) for the local demo:

```sh
python3 scripts/lectures.py fetch   # download the originals into .local/lectures/raw
python3 scripts/lectures.py build   # write .local/lectures/pack.json, videos and captions
```

When `.local/lectures/pack.json` exists, the server prints `Lecture library: N lectures` and lists the lecture courses beside the short ones. Start with `--no-lectures` to leave them out. Their questions and explanations are drafts: a learner gets one only after it is approved in the teacher view. **Search so far** in a lecture searches its captions up to the pause.

A teacher's decision holds for the exact question, choices, answer, explanation and source quote it was made on. Change any of them afterwards and the item is a draft again, a shipped question included. A shipped question no teacher has decided on is served as shipped. Decisions saved before quotes were covered are carried over only for the shipped questions, against [the frozen list](content/reviewed.json) of what shipped then. For a lecture pack, an earlier approval comes back as a draft with the teacher's wording kept, and an earlier rejection stays.

A Hindi question is read by position against its English one: the English answer number picks the Hindi choice. So a translation of a question, an entry question, an explanation or a set of notes is served only as the exact pair on [the list of checked translations](content/translated.json). If the English item or its translation is rebuilt, that item is served in English until the translation has been checked against it (same order of choices, same answer, each note under its choice) and `python3 scripts/translated.py` has written the list again. If the list is missing or cannot be read, everything is served in English.

An entry check is marked by choice number too. Each answer is sent with the name of the question as the learner read it, so a check left open while its course is rebuilt is not marked: it starts again with the questions as they are now.

The lecture videos and transcripts are licensed CC BY-NC-SA 4.0. They stay in the gitignored `.local/` folder, each lesson shows its credit, and they are for the local demo only: never in the repository and never in pitch material.

## What runs where

[The local server](learning/server.py) binds to loopback. A browser cookie identifies an anonymous record in `.local/orbit/learners.sqlite3`. The [profile builder](learning/learner.py) exposes the summary while keeping attempts, played ranges, activity and answer keys on the server. Player settings stay in browser storage. This is a single-machine prototype with no accounts, hosted service, real student records or gaze tracking.

A scrub can unlock practice up to a reached timestamp. Only played intervals count towards viewing. Duplicate intervals never add time. At 90% a lesson counts as watched. That status does not award a passed check. The played intervals are reported by the learner's own browser. The server checks their shape and bounds and cannot confirm that the film was on screen, so watch time is a study record and not proof of attendance. Checks are marked on the server. Recent distinct lessons and optional replay, transcript and help activity can influence recommendations. Turning off activity clears those events. Course choices, settings, answers and resume points remain.

[Recommendations](learning/routing.py) use a local [planner](learning/recommend.py) and [precomputed text vectors](content/vectors.json). The [review queue](learning/review.py) uses dated checks. The [store](learning/storage.py) keeps answer history separate from the editable profile. No research datasets, grader scores or experiment code are required for the learner flow.

### Optional paid practice

- The [provider](learning/provider.py) uses `OPENAI_API_KEY` or the local OpenCode credential when `--opencode` is enabled. Never put a key in the project. A missing key leaves the prepared library available.
- `./start.sh --live --opencode --limit 10` enables optional AI examples with a limit of ten requests for the process. Omitting `--limit` in live mode sets a cap of 40. Choosing an AI extra can make up to two billable requests to GPT-6 Luna. The second request checks the draft. It uses the same model and can make the same mistake. All three prepared questions per topic and guided replays work without a provider.
- The [practice checker](learning/practice.py) sends the completed section and, for review, the proposed question and options or three captions. It excludes the proposed answer key and learner record. Live results never affect the learner’s checks. If generation or review fails, the learner keeps the prepared material.
- The application serves only its web assets, approved lesson files, generated clips and learner routes. The developer checks, source annotations, registration data and reports are outside this surface.

## Recommendation and search experiments

[Course suggestions](evals/recs2/README.md) can use aggregate counts from a catalogue that supplies them. The demo catalogue has no such counts. Your own viewing history still guides the order of courses you joined.

[Typed Hindi search](evals/hinglish/README.md) tests whether a Hindi question in Latin letters finds a passage in Devanagari. It runs separately from the app. The evaluation uses a rebuilt question set.

## Developer checks

Run from the repository root. The following checks are local after installing dependencies. The last command recounts saved evidence for the dated build. Its checksums should change if you edit frozen files.

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m unittest discover -s tests
python3 -m scripts.check_media
python3 -m evals.develop
python3 -m evals.verify
```

- [Evidence checks](evals/verify.py). `python3 -m evals.verify` needs only the source and saved experiment records. `python3 -m evals.verify --cached` also uses the original machine’s local models, data and feature caches. Neither command starts a new holdout run. The [profile checks](evals/profiles/README.md) separate recommendations, practice and later reviews.
- [Learner-only check](tests/test_learner_only.py). Two isolated processes use just the local app, content, web assets and media. They test suggestions, a wrong answer, its exact source, guided replay and a different follow-up with no research code or model dependencies. The second path tests the text fallback with FFmpeg off the path.
- [Development loop](evals/develop.py). Checks tutor boundaries and edited activities, exercises all 54 topics through temporary databases, tests three module routes, challenges the evaluator with broken candidates, then compares the original and current rankers on 540 simulated learners. Each run creates a new directory in `.local/development`. Read `dev/current/report.md` alongside `dev/current/examples.md`, inspect an actual failure, change one thing and repeat. No model calls, remote fetches or new final runs.
- [Real registration replay](evals/replay/PROTOCOL.md). The optional one-time `python3 evals/replay/fetch.py` retrieves the public dataset with checksums. Then `python3 -m evals.develop --with-registrations` also exercises the development quarter. Keep the raw material in the ignored cache.
- [Research model](evals/challenger/config.json). For the additional compiled-model tests, `python3 evals/challenger/setup_lightfm.py` downloads the pinned LightFM source and builds it locally with a C compiler and Python headers. Tests that require this build skip when absent. The app does not import it.
- [Browser checks](tests/ui.cjs). Install `npm install --prefix .local/tools playwright-core@1.56.1 @axe-core/playwright@4.11.0` once. Run `python3 tests/run_ui.py` with Chrome installed. Set `CHROME` to the browser executable outside the default Mac location. This launches an isolated, temporary offline instance. It writes screenshots and the accessibility report under `output/playwright`. The separate `tests/live_ui.cjs` requires an explicit live flag and can incur charges.
- [Lecture checks](tests/test_lectures.py). `python3 -m evals.lectures.check` recomputes the lecture answer keys. `node tests/lecture_player.mjs` runs the player wrapper against a stand-in player with no network. `python3 tests/run_lectures_ui.py` drives the real embed in headless Chrome at desktop and phone widths, with YouTube reachable and then blocked, and plays the start of all twelve lectures. It needs a connection and writes screenshots to `.local/lectures-ui`. YouTube gives a headless browser only about the first minute of a video, so that run finishes a whole section against a stand-in player. `HEADED=1 python3 tests/run_lectures_ui.py real-section` runs the same section flow against YouTube itself in a normal Chrome window. The dated film evidence replays with `ORBIT_LECTURES=off`, which `evals.verify` and `evals.develop` set themselves.
- [Ask and voice](tests/test_ask.py). The quote check, language detection, limits and routes run against a stand-in service on this machine. `python3 tests/run_ask_ui.py` drives the tab in Chrome with a fake microphone at desktop and phone widths, in both languages, connected and not. [The clip tests](tests/test_voice_pack.py) check that all 144 prepared explanations have a clip named by their words, and that each formula explanation has a written spoken form. `python3 -m evals.ask.run --voice` puts 58 fixed questions to the real service and `python3 -m evals.ask.evidence` retakes the pictures. Both need the key and cost about ₹10 and ₹4.
- [Class archive](tests/test_archive.py). Reading each file type, hand-made PDFs with legacy fonts and scrambled Hindi, the upload states, limits, search by words and by meaning with a stand-in encoder, and the tutor's page and minute citations. `python3 tests/run_archive_ui.py` drives the trainer and trainee pages in Chrome at desktop and phone widths in both languages. `python3 -m evals.archive.run` reads the sample files and 11 public government PDFs and puts 72 questions through the search route, free and the same every time; `--fetch` downloads the PDFs listed in `evals/archive/documents.json` first, `--held-out` uses the 37 questions kept apart, `--transcribe` and `--ask` add the real speech service and tutor (about ₹1 and ₹8). `python3 -m evals.archive.evidence` retakes the pictures and the recording for about ₹2.
- [Teacher browser checks](tests/teacher_ui.cjs) and [lecture browser checks](tests/lecture_ui.cjs). Run `python3 tests/run_teacher_ui.py` and `python3 tests/run_lecture_ui.py` (the second needs FFmpeg to make a test video). All three browser runners accept `ORBIT_TIMEOUT=20000` when the machine is busy.
- [Meeting providers](tests/test_meetings.py). A local stand-in plays Zoom and Google Meet: the exact token and create requests, token reuse, refused credentials, timeouts, oversized and malformed replies, links on the wrong host, cancelling, paged attendance and a database saved before real meetings existed. The teacher and learner browser checks switch the same stand-in on and off. No test reaches a real provider. [The contract check](tests/test_meetings_contract.py) holds each request against Zoom's and Google's published API definitions, kept in `evals/meetings/contract.json`. `python3 -m evals.meetings.contract --fetch` refreshes that file, and `python3 -m evals.meetings.probe` sends 25 requests with made-up credentials to the live servers ([what each shows](evals/meetings/README.md)).
- [Class simulation](tests/test_classroom.py). Ten simulated classmates are checked from the teacher's side: every card must show the numbers that student's own page shows, and the topic table must add up from the students' answers. Then two scripted students and a scripted teacher act in a random order through the HTTP API. After every step the test checks that no question was served or credited unless the teacher had approved it as it stood.
- [Long-lecture evaluation](evals/longform/README.md). Seven real 33–48 minute lectures, blind labels, one development loop and one held-out run: no future leaks, practice items passed blind judging, search found the right moment in the top three for 65% of questions and nearly always suggested something before the answer existed. [Roman-Hindi dashboard search check](evals/gloss/README.md): the right lesson first for 23 of 36 Hinglish questions, up from 17.
- [Tutoring protocol](evals/TUTOR_PROTOCOL.md) and [teacher methods](evals/teachers/PROTOCOL.md). The dated final comparisons are finished. Use new withheld cases for a later claim. The [three-module guide](evals/teachers/README.md) explains how to recreate and verify the local video reel without teacher streams.
- [Optional embedding builds](scripts/semantic.py) use NumPy, ONNX Runtime, Tokenizers and the Hugging Face CLI. The image and text weights are pinned in the script. The [video source](scripts/films.py) uses Pillow, NumPy, fontTools, FFmpeg and a private narration cache. Regenerating speech or AI content costs money. None of those generation steps run on startup.

## Sources and handoff

The Moon artwork uses [NASA’s Scientific Visualization Studio](https://svs.gsfc.nasa.gov/5587/). The local [Google Sans](web/fonts/GoogleSans-OFL.txt) and [Google Sans Flex](web/fonts/GoogleSansFlex-OFL.txt) licences accompany the fonts. The original lesson audio is synthetic. The [walkthrough checks](explainers/learner-explainer/checks.json) cover narration timing and captions. The internal walkthrough and the [chaptered review reel](evals/teachers/worked-examples.mp4) are rendered locally and ignored by Git. Only the original learner films in `media` ship with the source.
