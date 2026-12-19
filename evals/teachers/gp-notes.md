# GP test module: source notes

Internal developer test data. Not for the pitch or the shipped UI.

## What it is

Six lectures, in playlist order, from the official playlist **"Laplace Transform 2.O"** by Dr.Gajendra Purohit (channel id `UC_4NoVAkQzeSaxCgm-to25A`):
https://www.youtube.com/playlist?list=PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG

The playlist has 13 videos. We use positions 1 to 6:

| id | pos | video | uploaded | length | topic |
|---|---|---|---|---|---|
| gp-01 | 1 | OA1OJrfpP20 | 2022-12-17 | 1078 s | Overview, transforms of elementary functions |
| gp-02 | 2 | s2IuoytNhL4 | 2022-12-21 | 734 s | First shifting theorem |
| gp-03 | 3 | xAlWXV0nfvI | 2022-12-24 | 751 s | Second shifting theorem, unit step |
| gp-04 | 4 | Idzba9dV6Hc | 2022-12-27 | 830 s | Multiplication by t |
| gp-05 | 5 | lWBQWk4NjLU | 2022-12-29 | 872 s | Division by t |
| gp-06 | 6 | I1svK4H6vrk | 2023-01-03 | 1014 s | Convolution theorem (inverse) |

Positions 7 to 13 cover periodic functions, change of scale, and solving ODEs, PDEs, the heat and wave equations, and integral equations with the transform. They are not used.

Audience: the video descriptions say B.Sc./B.Tech engineering mathematics plus GATE, IIT-JAM and CSIR-NET. This is **university mathematics, not school-board mathematics**. The brief preferred board maths. We kept the requested Laplace playlist because its sources are the strongest we could check (creator chapters plus timed Hindi captions). If we need board-level content, the channel also has older Class 10 and Class 12 playlists. We have not checked those.

Language: YouTube metadata says `hi`. The captions show Hindi speech with English maths terms ("first shifting theorem", "inverse", "denominator"). Short Hinglish phrases in `text` are transliterated from the captions, for example "jahan par bhi s hai wahan s − a".

## How it was checked (2026-12-18)

All requests were public and anonymous. We used no cookies, login, proxy or paid API, and made no model calls. No video or audio was downloaded.

1. `yt-dlp --flat-playlist` on the channel's `/playlists` tab listed 85 playlists. None had "Laplace" in the title. A YouTube playlist search found third-party copies, for example "Laplace Transform || Full Series || Dr. Gajendra Purohit Sir", which we did not use. OA1OJrfpP20's own description links the official playlist `PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG`, and its `--flat-playlist` listing shows OA1OJrfpP20 at position 1.
2. `python3 -I evals/teachers/fetch_gp.py` reproduces the data. For each video it saves `yt-dlp -J` metadata (title, channel, upload date, duration, description, chapters) and the YouTube **auto-generated** Hindi captions from `youtube_transcript_api`. Output goes to `.local/teachers/gp/` (git-ignored, about 1.2 MB). Each lesson has 306 to 478 caption snippets.
3. Chapters 1 to 5 have creator timestamp chapters in their descriptions. Lesson 6 has none.
4. For each chapter in `gp.json` we read the caption text inside its time window. We then worked every stated result by hand: sin 3t sin 4t; cos √t/√t; e^(2t) sin 3t cos 2t; the second-shift examples; t sin 2t; t cos 2t and the −3/25 integral; sin t/t and π/4; the inverse cases 1 − cos t and t − sin t; log((s−2)/(s+4)); and the three convolution results. All are correct.

`build_gp.py` (in `.local/teachers/gp/`) is the script that wrote `gp.json`. It also checks that every chapter falls inside its video, that skills are unique, and that each `requires` entry names an earlier skill.

## Evidence labels

- `creator-chapter+auto-captions`: the boundaries come from the creator's chapter list (some chapters merge adjacent creator chapters); the content comes from the auto captions.
- `auto-captions`: the boundaries come from caption timestamps, for gp-06 (no chapters) and two sub-ranges inside gp-03's long chapter from 35 to 496 s.

## Limits

- **Captions are machine output and noisy.** Symbols are often misheard. "π/3" appears as "5/3" in gp-03. Spoken "t cos t" is worked as t cos 2t in gp-04. The function name in gp-04's inverse section and the cosh expression in gp-03 are garbled. Each `text` notes these cases. The maths in `text` comes from the worked steps, not from single words.
- **No frames were seen.** Every `visual` field is empty. We did not view the board, so we cannot say what was written on it.
- Boundaries are accurate only to a few seconds. Caption timing and chapter timing both have that error.
- `concept` and `trap` are our own grading notes. They are not claims about what the teacher said. Each trap is a common error for that rule; the teacher warns against only some of them (for example, cos t/t not existing, and the plus-sign case in gp-05).
- `text` paraphrases the lectures. It contains no long quotes.
- Durations come from `yt-dlp -J` and run 1 s shorter than the flat-playlist figures for gp-02, gp-04 and gp-06.

## Obstacles met

- The channel's `/playlists` tab, read through yt-dlp, did not list the Laplace playlist. We found it through the video's description link.
- yt-dlp warned that it had no JavaScript runtime and that YouTube was forcing SABR streaming. Neither affects metadata or captions, since we download no media.
- Videos 3 and 4 also list an `en` subtitle track. We did not use it. All evidence comes from the Hindi auto captions.

### Independent visual pass

On 18 Dec 2026 the parent inspected 54 public 320 × 180 timeline preview tiles, three for each of these 18 windows, with [the preview sampler](sample_frames.py). The initial caption pass left the visual field empty. The final data adds short observations from those tiles. They show the form of the board work, including the factor of two in the fourth video's exercise. Some symbols are too small to read. Preview times are approximate. Formula details still rely on the captions and independent algebra, and should not be treated as optical transcriptions.

The slide in the first lecture qualifies the transform by convergence. The notes now use that condition, since positive s alone is neither necessary nor sufficient for an arbitrary input. The final examples also state their applicable domains. The four notes about ambiguous captions above are for reviewers and are excluded from the generation input.
