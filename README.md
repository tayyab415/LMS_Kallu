# Orbit

A local learner demo for the AI-based LMS brief. [Open Orbit](http://127.0.0.1:8765/) · [Latest findings](reports/learner-improvements.md) · [Earlier evaluation](reports/learner-evaluation.md) · [Original walkthrough](explainers/learner-explainer/orbit.mp4) · [Captions](explainers/learner-explainer/orbit.srt)

## Start the demo

Use Python 3.11 and FFmpeg with `ffprobe` and H.264 support. Six courses, 18 short narrated films, WebVTT captions, two local typefaces, the reviewed practice sets and the lesson index are already here.

```sh
python3 -m pip install -r requirements.txt
./start.sh
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). **The default works offline.** It uses reviewed material and makes no remote model requests. Use `./start.sh --port 8766 --storage .local/rehearsal` and a separate browser profile for an isolated rehearsal. Cookies are shared across ports on the same host.

- A new browser starts with Asha’s sample record. Resume the Moon lesson at 0:13. Pause with **K**, try **Test yourself**, and keep the question open while replaying the lesson. After a miss, read the feedback for that choice and jump to its source. A different question on the same topic can clear the review. Repeating a revealed answer earns no credit.
- Choose **Explain a topic** and select a completed section. The app turns just that section into a silent 18-second clip with three captions. The steps remain readable if encoding fails. **Lesson evidence** links the explanation back to the selected section.
- Open **The night sky** and use **Plan my time**. Choose 30 seconds, a minute or no limit. Try or skip the three questions. The suggested path uses whole lessons. Every lesson remains available on the course map.
- Open the profile from the avatar. Watched time, lessons watched, checks passed and topics to revisit stay separate. Hide or restore a suggestion. **Practice history** separates first tries, follow-ups and later reviews. A new problem becomes available 24 hours after the last eligible check on a topic. Opening its hint is recorded separately. **Start fresh** clears this browser’s learner record and preserves the activity preference.
- Hover, focus or tap the course overlay to see progress and what comes next. Press **?** for shortcuts. **Space/K** plays or pauses, **J/L** moves ten seconds, arrows move five seconds or adjust volume, **M** mutes, **C** toggles captions, **T** changes theatre mode and **F** toggles full screen. Double-tap either side to seek on touch devices.

## Dashboard suggestions

When **Why this order?** appears under **My courses**, open it to see how viewing order and the time between visits guide the first three cards. Orbit uses each course’s next eligible lesson and keeps your lesson plans intact. In your profile, switch off activity to clear the local viewing events and their timestamps. The [offline study](evals/nextstep/challenge/README.md) measures next activity prediction on a public dataset. It does not establish learning gains.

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

## What runs where

[The local server](learning/server.py) binds to loopback. A browser cookie identifies an anonymous record in `.local/orbit/learners.sqlite3`. The [profile builder](learning/learner.py) exposes the summary while keeping attempts, played ranges, activity and answer keys on the server. Player settings stay in browser storage. This is a single-machine prototype with no accounts, hosted service, real student records or gaze tracking.

A scrub can unlock practice up to a reached timestamp. Only played intervals count towards viewing. Duplicate intervals never add time. At 90% a lesson counts as watched. That status does not award a passed check. Recent distinct lessons and optional replay, transcript and help activity can influence recommendations. Turning off activity clears those events. Course choices, settings, answers and resume points remain.

[Recommendations](learning/routing.py) use a local [planner](learning/recommend.py) and [precomputed text vectors](content/vectors.json). The [review queue](learning/review.py) uses dated checks. The [store](learning/storage.py) keeps answer history separate from the editable profile. No research datasets, grader scores or experiment code are required for the learner flow.

### Optional paid practice

- The [provider](learning/provider.py) uses `OPENAI_API_KEY` or the local OpenCode credential when `--opencode` is enabled. Never put a key in the project. A missing key leaves the prepared library available.
- `./start.sh --live --opencode --limit 10` enables optional AI examples with a limit of ten requests for the process. Omitting `--limit` in live mode sets a cap of 40. Choosing an AI extra can make up to two billable requests to GPT-6 Luna. The second request checks the draft. It uses the same model and can make the same mistake. All three prepared questions per topic and guided replays work without a provider.
- The [practice checker](learning/practice.py) sends the completed section and, for review, the proposed question and options or three captions. It excludes the proposed answer key and learner record. Live results never affect the learner’s checks. If generation or review fails, the learner keeps the prepared material.
- The application serves only its web assets, approved lesson files, generated clips and learner routes. The developer checks, source annotations, registration data and reports are outside this surface.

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
- [Tutoring protocol](evals/TUTOR_PROTOCOL.md) and [teacher methods](evals/teachers/PROTOCOL.md). The dated final comparisons are finished. Use new withheld cases for a later claim. The [three-module guide](evals/teachers/README.md) explains how to recreate and verify the local video reel without teacher streams.
- [Optional embedding builds](scripts/semantic.py) use NumPy, ONNX Runtime, Tokenizers and the Hugging Face CLI. The image and text weights are pinned in the script. The [video source](scripts/films.py) uses Pillow, NumPy, fontTools, FFmpeg and a private narration cache. Regenerating speech or AI content costs money. None of those generation steps run on startup.

## Sources and handoff

The Moon artwork uses [NASA’s Scientific Visualization Studio](https://svs.gsfc.nasa.gov/5587/). The local [Google Sans](web/fonts/GoogleSans-OFL.txt) and [Google Sans Flex](web/fonts/GoogleSansFlex-OFL.txt) licences accompany the fonts. The original lesson audio is synthetic. The [walkthrough checks](explainers/learner-explainer/checks.json) cover narration timing and captions. The internal walkthrough and the [chaptered review reel](evals/teachers/worked-examples.mp4) are rendered locally and ignored by Git. Only the original learner films in `media` ship with the source.
