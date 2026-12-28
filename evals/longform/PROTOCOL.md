# Orbit long lectures · preregistration, 20 December 2026

## Question and freeze

Can caption-only search retrieve a short supporting passage after a pause, stay quiet before it or when it is absent, and avoid exposing future material? Can a simple change-of-vocabulary rule locate teaching transitions? These are engineering tests. They do not measure learning, teacher approval, audiovisual grounding or the quality of the authored exercises.

The [manifest](sources.json) fixes the seven lectures, English timelines, credits, checksums and **whole-lecture split**. Development has the three playable lessons. Test has four different lectures from both publishers. Courses and speakers may repeat across splits. No training or paid calls. No transcript text, vectors, videos or packets in version control. See [MIT's terms](https://ocw.mit.edu/pages/privacy-and-terms-of-use/) and [NPTEL's licence](https://archive.nptel.ac.in/footer.html). Preserve credits and third-party notices. Local non-commercial use only. Study adaptations use [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

MIT supplies WebVTT and Archive.org supplies its MP4. For recordings without downloaded video use the publisher's reported duration. For local video use the MP4 duration. NPTEL supplies timed starts. Infer each end from the next start or the video end rounded down to milliseconds. Separate Hindi timelines end several minutes later and stay in raw storage. They are unsuitable as synchronized captions for English playback. Hindi and Hinglish probes test cross-language search over **English** evidence.

Blind authors follow [ANNOTATE](ANNOTATE.md), independently of the draft writer, predictions, thresholds and smoke fixture. Adjudicate before scoring. Use four answerable and two absent questions per language per lecture. Only raw English cues enter the index. Never use labels, draft text, authored boundaries, translation, profile state or questions to build the passages. The two smoke probes and their example boundaries exercise code only. Exclude them from every scored run.

## Frozen methods and metrics

- Section control places a boundary every 240 seconds, merging a final fragment shorter than 120 seconds. The candidate moves each cut by at most 60 seconds to the cue start with lowest cosine similarity between adjacent 90-second term-count bags. Keep at least 120 seconds per section. Prefer the nearer cut, then the earlier one on ties. The authored app sections are independent and receive no held-out score.
- Match sorted internal boundaries one-to-one, earliest feasible pair first, within inclusive 15 and 30 second tolerances. F1 = twice the matches divided by the combined counts. WindowDiff is the proportion of one-second sliding windows with unequal boundary counts in (start, end], using half the mean reference section length rounded to seconds. Lower is better. Report lecture scores and equal-weight means.
- Use learning.segments whole-cue windows, 36 seconds wide, stride 12, distinct centres at least 30 seconds apart. Both methods filter by lecture and end <= pause **before scoring**. Control is pure Python BM25 (k1 1.2, b 0.75, positive scores, document statistics from visible windows). Compare the repository Archive with its installed pinned text encoder, precision, cosine threshold and ranking unchanged. Require both methods for a scored run.
- For each answerable request, query one second before the first evidence start and 120 seconds after evidence end, capped at duration. For absent requests use the full duration. A hit requires a single result containing the complete minimal interval. Count hits at ranks 1 and 1–3 over all answerable prompts, including abstentions. Any displayed result on an early or absent trial counts as a suggestion, even where a related concept exists. Report separate rates over each negative group. Pool counts overall and by language, with per-lecture breakdowns.
- Assert every returned passage matches a source window with its full cue text and ends at or before the requested time. For every reference and predicted boundary, also issue searches at that time, at the end, then after rewinding to 1 ms before the boundary. Include zero and the video end. Check the actual app sections on playable lectures as well. A future or foreign passage is a hard failure. A weak but entirely past match is a false suggestion, not a temporal leak.
- Record wall seconds per video hour for segmenting, preparing each index and serving the fixed evaluation workload. Label warm-cache runs separately. Report median and p95 query milliseconds, excluding safety sweeps, index creation and encoder startup. Never present cached loading as cold indexing.

## Decision and stop rule

Only development may inform changes. Keep the two supplied retrieval baselines fixed. If a change is proposed, declare it and its selection criterion in a dated addendum **before** measuring it, retain the earlier dev outputs and freeze one version before opening test. The default run makes no tuning choice. Hash code, protocol, manifest, normalized English captions and annotation files. Test requires a matching completed development configuration. The first held-out invocation writes an exclusive reservation before scoring. No retries for poor scores. A crash requires disclosure and a separately documented recovery decision. Never pass test labels through smoke or development.

Stop on failed integrity checks, mismatched splits, missing methods, invalid labels, or any leak. Report unmet gates and retain both baselines. For a positive search claim require zero leaks, hit@1 ≥ 0.50, hit@3 ≥ 0.70, early and absent rates each ≤ 0.25, hit@3 ≥ 0.50 in each language and median warm latency below 500 ms. Prefer Archive over BM25 only with at least 0.05 absolute hit@3 gain and neither negative rate worse. Prefer lexical cuts only with at least 0.05 mean F1 gain at 30 seconds, no F1 loss at 15 seconds and lower mean WindowDiff. All decisions use unrounded values. Four test lectures are a small, correlated sample. Failure warrants a fresh study on new lectures before another held-out claim.

## Reproduction

From the repository root, use Python 3.11 with the optional search requirements installed. Only the first two commands need the network on a clean machine. Build prepares the three playable search indexes if the encoder is installed. Their later preparation timings reflect cache loading.

```sh
.venv/bin/python -m scripts.setup_search
.venv/bin/python -m scripts.lectures fetch
.venv/bin/python -m scripts.lectures build
.venv/bin/python -m evals.longform.run smoke
.venv/bin/python -m evals.longform.run dev --annotations .local/lectures/labels/dev
.venv/bin/python -m evals.longform.run test --annotations .local/lectures/labels/test
```

Each labels directory holds one schema-conforming <lesson>.json per lecture. The last command is for the designated evaluator only after the freeze. Inspect the private reports under `.local/lectures/results/`. No test probes are supplied with the implementation.

## Addendum · 20 December 2026, after the original development baseline

Keep the original controls, split, timing, safety sweeps, gates, section rule and stop
conditions above. Use the same 36 s whole-cue windows, 12 s stride, 30 s separation
and complete-interval hit test throughout. No translation, label-derived vocabulary,
pause-offset features or special rules by recording or language. Run at most these three
development steps, in order. Save each result and the original report. Stop early if
a step passes every search gate with at least .05 hit@3 gain over **both** controls
and neither negative rate worse than either. Otherwise freeze the selected development
configuration at step three, even on failure. No further tuning. Test both controls and
only the frozen choice once. Require the same gates and gains on test to recommend
changing ranking or abstention. The original Archive versus BM25 decision is separate.

1. **Reuse the last query vector.** The encoder and indexes are already resident.
   Keep a single in-memory embedding per lecture, keyed by the stripped query digest.
   Always select the visible prefix and recompute scores and ranking. Keep this speed
   change only if returned results match Archive, no leaks occur and median latency
   drops on the same workload. Include repeat requests in the specified timings and
   also report first-use timings. Do not infer new-query speed from seeks.
2. **Fuse rankings.** Add 0.04 × BM25 / (4 + BM25) to the cosine for each visible
   passage, then apply the original minimum and separation. Without matching terms
   (common with Devanagari), this reduces to the multilingual encoder. Advance this
   ranking to calibration only if hit@3 improves over Archive without losing hit@1
   or Hindi hit@3. Otherwise calibrate the encoder ranking. This step selects a
   ranking, not a deployment decision. Report any increase in false suggestions.
3. **Calibrate silence.** Accept or reject the whole unfiltered distinct top three.
   Require both a minimum best score and a minimum margin of that score over the
   visible mean. This relative check can accommodate different score levels across
   scripts. Search a single shared development grid, best score 0.70–0.90 in .01
   steps and margin 0–0.12 in .005 steps, inclusive. Prefer settings meeting all
   accuracy and silence gates, then settings meeting all hit gates. If neither is
   possible require at least the incoming overall hit@1 and hit@3 and each language's
   hit@3. Within the eligible group maximize 2 × hit@3 − early − absent, breaking
   ties by lower worst negative rate, higher hit@1, lower minimum score then lower
   margin. Keep the incoming rule if no eligible pair exists or if the winner
   worsens either negative rate or improves neither. Save the grid and chosen pair.
   Replay the selected rule live, including safety checks. No fitting on test.

For each development step and on test report paired changes in hit@1, hit@3, early
and absent versus both controls. Use the preceding pause study's paired whole-recording
bootstrap (10,000 draws with replacement, seed 18122026, 95% percentile intervals).
Each lecture has equal denominators. The original long-form protocol specified no
bootstrap. These few clusters give descriptive intervals only. Reuse the original
development controls after verifying input hashes, rerun both on test. An exact
Archive replay checks vector reuse. Test indexes may be built from verified raw
English captions alone in advance. Record cold work separately from cached loads.
Hash the completed development report, chosen settings, code, inputs and development
labels before reading any held-out labels. Record test label hashes in the reservation.
