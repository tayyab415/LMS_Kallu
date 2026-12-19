# Private workshop source sample

Captured 18 December 2026. Keep this directory closed until the test is frozen. Only [gp.json](gp.json) and [threeblue.json](threeblue.json) contain lesson inputs. Neither contains evaluation instructions. [AUDIT.md](AUDIT.md) records uncertain readings, extra assumptions and calculations the editor supplied.

## Selection and timing

Both public playlists supplied positions 10, 11 and 12. Each number in the window columns below is a second on the original video. The start opens the source. The end is exclusive. Durations come from the individual watch pages. A playlist's rounded duration can differ by a second.

| Playlist and position | Duration | Earlier window | Later window | Caption entries in full track |
|---|---:|---|---|---:|
| [Dr Gajendra Purohit 10](https://www.youtube.com/playlist?list=PLU6SqdYcYsfIWugLkTq1nMoU3rDDx7xpG) | 1066 | [214–525](https://www.youtube.com/watch?v=cL0VOrcse2E&t=214s) | [531–726](https://www.youtube.com/watch?v=cL0VOrcse2E&t=531s) | 372 |
| [Dr Gajendra Purohit 11](https://www.youtube.com/watch?v=nSODbbloKy0) | 1125 | [385–564](https://www.youtube.com/watch?v=nSODbbloKy0&t=385s) | [568–858](https://www.youtube.com/watch?v=nSODbbloKy0&t=568s) | 424 |
| [Dr Gajendra Purohit 12](https://www.youtube.com/watch?v=jaBLO1uG4MU) | 1251 | [44–422](https://www.youtube.com/watch?v=jaBLO1uG4MU&t=44s) | [722–964](https://www.youtube.com/watch?v=jaBLO1uG4MU&t=722s) | 506 |
| [3Blue1Brown 10](https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab) | 533 | [157–250](https://www.youtube.com/watch?v=eu6i7WJeinw&t=157s) | [298–400](https://www.youtube.com/watch?v=eu6i7WJeinw&t=298s) | [71](https://github.com/3b1b/captions/blob/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9/2016/cross-products/english/sentence_timings.json) |
| [3Blue1Brown 11](https://www.youtube.com/watch?v=BaM7OCEm3G0) | 790 | [375–530](https://www.youtube.com/watch?v=BaM7OCEm3G0&t=375s) | [576–711](https://www.youtube.com/watch?v=BaM7OCEm3G0&t=576s) | [76](https://github.com/3b1b/captions/blob/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9/2016/cross-products-extended/english/sentence_timings.json) |
| [3Blue1Brown 12](https://www.youtube.com/watch?v=jBsC34PxzoM) | 732 | [194–324](https://www.youtube.com/watch?v=jBsC34PxzoM&t=194s) | [472–647](https://www.youtube.com/watch?v=jBsC34PxzoM&t=472s) | [86](https://github.com/3b1b/captions/blob/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9/2019/cramers-rule/english/sentence_timings.json) |

I selected a complete explanation and calculation for each window. The Hindi track uses automatic captions. Several introductions precede the chapter marks by about ten seconds. I followed the spoken setup in the captions. For the English track I used the author's [pinned caption repository](https://github.com/3b1b/captions/tree/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9) and matched each `video_url.txt` to the playlist. Start seconds round down and end seconds round up. No caption spans both windows of a lesson. These are approximate teaching intervals, with no claim of frame-accurate cuts.

I inspected eight timeline previews per window, 96 in all. [previews.json](previews.json) lists the nominal seconds. The public player specifies intervals of ten seconds for the first playlist and five for the second. Average frame rate can drift near the end. [tiles.py](tiles.py) uses the specified interval instead. Two windows have an empty `visual` string because the 160 × 90 previews leave the board illegible. The other ten use observations from 320 × 180 previews.

## Verification and reproduction

[hashes.json](hashes.json) records SHA-256 digests for the two inputs, scripts, notes, five earlier JSON files and 62 cached inputs. Those 62 comprise two playlist extracts, six metadata extracts, six storyboard layouts, six caption tracks, three caption URL files and 39 public preview sheets. It also records each section's inclusive, zero-based caption row range. Local contact sheets are derived views.

The two lesson files contain 12 English paraphrases of 78–110 whitespace-separated words. The exclusion check scans every JSON file directly under `evals/teachers/` and both earlier lesson files in `evals/transfer/sources/`. The six new videos have no matches among the 18 previous videos. Different videos can cover related ideas. No eight consecutive English word tokens from the six caption tracks appear in any section text or visual description. This check uses lowercase letters and ignores punctuation. It cannot establish translation quality.

Run these offline from the repository root. The first command needs Python and SymPy. The second also needs Pillow and the capture cache. Both print only aggregate checks.

```sh
python3 -IB evals/workshop/sources/validate.py
python3 -IB evals/workshop/sources/validate.py --evidence
```

The first command checks the exact transfer schema, timing, uniqueness, word counts, hashes and 112 symbolic checks. It scans for question marks and common evaluation language. I also reviewed the text manually. The second command verifies the raw input hashes, matches caption boundaries, checks preview locations and rebuilds both lesson files in memory. [check.py](check.py) tests equations transcribed separately. It cannot read the board or prove that a caption is accurate.

For a fresh capture use an empty, ignored `.local/workshop-source/` in a separate working copy. The capture used Python 3.11.4, yt-dlp 2025.11.12, youtube-transcript-api 1.2.3, Pillow 11.3.0 and SymPy 1.14.0.

```sh
python3 -IB evals/workshop/sources/fetch.py --previews
python3 -IB evals/workshop/sources/tiles.py
python3 -IB evals/workshop/sources/validate.py --evidence
```

[fetch.py](fetch.py) uses public metadata only for playlist and video identity. It saves the playlist index and ID pairs, selected fields of the watch metadata and the numeric storyboard layout. Hindi caption snippets use deterministic JSON. The repository files and preview sheets retain their original bytes. Expiring preview URLs and player HTML stay out of the cache. The script requires no account, cookies, paid service or video stream. It limits the ignored cache to 38,000,000 bytes including the derived views. Keep all raw files private.

If an upstream file changes, the original manifest remains the reference. The validator reports a mismatch. [build.py](build.py) contains the manual English text and caption anchors. Its default mode prints lengths. Use `--write` only to regenerate the lesson files in a working copy. The one-time `validate.py --record` command creates a new manifest and refuses to overwrite an existing one.
