# Chat and voice: what was built and what it measured

Internal. Names models and vendors. Nothing here goes into pitch material as written.

29 Dec 2026, branch `feature/chat-voice`. The client's brief asks for "Multi-modal Chat" and "Voice explanations". Before this branch the app had neither.

## What a trainee can do now

*Ask* is a fourth tab beside every lesson. A trainee types a question, speaks it, attaches a picture of their own working, or attaches the paused frame. The tutor reads the whole course the lesson belongs to, in the trainee's language, and answers in English, Hindi or Roman Hindi to match the question.

Each paragraph of an answer is one of two kinds. A course paragraph names a section and quotes it, and the server finds that quote in the section before the page shows it. The trainee can replay the section from the quote, or open it if it sits in another lesson. A paragraph that goes past the course carries a "Beyond the course" label and no citation. A course paragraph whose quote the server cannot find is shown as beyond the course, never as the course's own.

Three follow-ups sit under the newest answer: go deeper, a worked example, and "test me". Test me returns one question that needs reasoning. The trainee answers it and the tutor marks the answer and says why.

*Listen* reads any answer aloud, and reads every prepared explanation aloud. Formulas are spoken as a lecturer would say them. The 144 prepared explanations ship as audio, so they play with no service connected.

## How it is put together

| Part | File | Note |
| --- | --- | --- |
| Rules, schema, quote check, language detection | `learning/ask.py` | No network code. Tested without a model. |
| Chat, speech-to-text and text-to-speech client | `learning/speech.py` | The only file that calls the service. `learning/provider.py` is hash-pinned by saved experiments and stays untouched. |
| Clip naming, pieces, shipped pack lookup | `learning/voice.py` | A clip is named by the sha256 of model, voice, language and words. |
| Routes `/api/ask`, `/api/listen`, `/api/speak`, `/voice/<key>.mp3` | `learning/server.py` | Per-learner pace limits and per-process allowances. |
| The tab, the recorder, the player queue | `web/ask.js`, `web/voice.js`, `web/ask.css` | Plain modules, both languages, 530 strings each. |
| Prepared clips and their ledger | `media/voice/`, `content/spoken.json`, `scripts/voice_pack.py` | 144 clips, 11.8 MB, 39 minutes. |

Service: Sarvam. Chat `gemma4`, speech-to-text `saaras:v4`, text-to-speech `bulbul:v4-flash` with voices `simran_en_narration` and `roopa_hi_narration`. Prices and limits are sourced in `research_notes/AI LMS competitor landscape India/hindi_voice_ai_stack.md`. The client is one class, so another vendor replaces one file.

I chose `gemma4` because it takes pictures, returns strict JSON and is priced at 35 and 90 INR per million tokens. That is a choice from documentation and probes. It is not a model comparison. A comparison against other models belongs with `ml-intern` and has not been run.

### Decisions worth knowing

- **The model works before it answers.** The schema's first field is private working, which the page never shows. Without it one derivation stated a wrong sign and corrected itself two lines later.
- **Formulas are typed, not typeset.** The model writes `s^2` and `e^(-3t)`. Typeset superscripts came back garbled ("L⁻±"). The quote check treats `s²` and `s^2` as the same text, so a typed quote still matches a typeset section.
- **The language comes from the words on the page.** The model's own label called a Roman Hindi answer English. The server now decides from the script and from Hindi function words.
- **No rule against naming a quiz option.** The model did not follow it and it protected little. Integrity rests on two things the server controls. Ask opens only on a course the trainee has joined. An answer that covers a topic with a review due counts as opening that review's hint, and the page says so.
- **Prepared formula explanations have a written spoken form.** The model's spoken versions of the 38 formula explanations were not good enough to ship. One dropped the f-numbers from the aperture lesson, one read "−d/ds" as "minus d s", several said "colon" and "bracket" aloud. I wrote each spoken form by hand in `content/spoken.json`. A test fails if an explanation changes and its spoken form does not. Live answers still use the model for this, with a prompt tightened by those findings.

## Privacy and limits

The server keeps no question, picture or recording. It logs one receipt per answer with counts and timings. The page states what is sent. Limits per trainee in any five minutes: 15 questions, 20 spoken questions, 40 clips. Limits per server process: 300 answers and 60,000 spoken characters by default, set with `--questions` and `--speech`. `--course-only` forbids paragraphs beyond the course. The key stays on the server. The speech route reads only words the server signed.

## Measured on the real service

`python -m evals.ask.run --voice`, 58 fixed questions through the app's own routes. Five runs on 29 Dec 2026, each after a change. Results are in `evals/ask/results/`.

| Run | Passed | Course paragraphs claimed | Passed the quote check | Median | Cost |
| --- | --- | --- | --- | --- | --- |
| 1 | 53 of 58 | 101 | 101 | 1.26 s | ₹8.84 |
| b | 56 of 58 | 95 | 90 | 1.13 s | ₹9.19 |
| c | 57 of 58 | 98 | 92 | 1.30 s | ₹9.38 |
| d | 57 of 58 | 100 | 96 | 1.37 s | ₹9.27 |
| e, final code | 57 of 58 | 97 | 93 | 1.05 s | ₹9.41 |

Final run by kind: covered 16 of 16, worked derivations 8 of 8, answer in another lesson 4 of 4, outside the course 8 of 8, related 1 of 2, Hindi 4 of 4, Roman Hindi 4 of 4, test me 4 of 4, marking 2 of 2, paused frame 2 of 2, own picture 2 of 2, quiz options 2 of 2. Slowest answer 3.2 s, 90th percentile 2.5 s. 139,719 tokens sent and 12,755 written.

The one miss in every run from b on: "What is the Laplace transform of the Dirac delta function?" The tutor declines it as outside the course. I wanted an answer marked beyond the course. It errs toward saying less.

The four course paragraphs that failed the quote check were shown as beyond the course. None reached the page as the course's own.

I read all eight derivations, both marked answers and the picture answer in runs d and e by hand. All were correct.

With no model connected, word matching alone cites the right section for 25 of the 28 questions that have one.

**Voice round trip.** 12 answers spoken and transcribed back in the final run. Seven matched word for word. The other five differ in spelling only, for example "f over four" heard as "F over 4".

**Prepared clips.** 144 explanations: 54 English and 54 Hindi for the films, 36 English for the two lecture courses. Each clip was transcribed back and compared by sound, so "28" equals "twenty eight" and "ज़्यादा" equals "ज्यादा". 143 of 144 score 0.93 or higher. The lowest, 0.874, is a clip of single letters that the transcript wrote as "DS" and "xy". I read its transcript and every word is there. The comparison catches a cut or garbled clip. It does not judge pronunciation, and I have not listened to the clips.

## What it does not show

- The quote check proves the quote is in the cited section. It does not prove the paragraph around it follows from the quote. The page says this under every AI answer.
- 58 questions written by me are a regression set. They are not a sample of what trainees ask.
- No trainee has used it. Nothing here shows better learning.
- Speech-to-text was exercised on synthetic speech only. Accents, noise and classroom microphones are untested.
- Hindi answers were checked for language and citations. A Hindi speaker has not reviewed their wording.

## Spend

Estimated from list prices, since the dashboard is the only exact figure. Question-set runs and probes about ₹50. Prepared clips, including the 37 recorded twice, about ₹130. Evidence capture about ₹7. Total about ₹187 of the ₹300 agreed for this work.

At these prices one typed answer cost about ₹0.10 in the final run. Reading a 700-character answer aloud costs about ₹1.40, fourteen times the answer itself. The prepared clips cost nothing to play.

## Evidence

Screenshots, a 46-second recording and three clips from the real service are in `reports/evidence/ask/`, listed in `reports/evidence/README.md`. `python -m evals.ask.evidence` makes them again.
