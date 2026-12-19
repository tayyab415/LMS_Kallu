# Private second-pass source sample

Captured 18 December 2026. Keep this directory closed until the test is frozen. Only [gp.json](gp.json) and [threeblue.json](threeblue.json) contain lesson inputs. Neither contains evaluation instructions. [AUDIT.md](AUDIT.md) records caption gaps, uncertain readings and calculations the editor supplied.

## Selection and timing

Both series differ from the 24 earlier videos. The Hindi lectures come from a probability playlist rather than the Laplace transform series. The English chapters come from a calculus series rather than the linear algebra series. Each number in the window columns is a second on the original video. The start opens the source. The end is exclusive. Durations come from the individual watch pages. A playlist's rounded duration can differ by a second.

| Playlist and position | Uploaded | Duration | Earlier window | Later window | Caption entries in full track |
|---|---|---:|---|---|---:|
| [Dr Gajendra Purohit 5](https://www.youtube.com/playlist?list=PLU6SqdYcYsfIdsgzEZPlEz2PIn3gWgBtq) | 10 May 2024 | 1091 | [382–618](https://www.youtube.com/watch?v=O0W_EtXQMhQ&t=382s) | [629–814](https://www.youtube.com/watch?v=O0W_EtXQMhQ&t=629s) | 417 |
| [Dr Gajendra Purohit 12](https://www.youtube.com/watch?v=D7arN5Je6WA) | 14 Jun 2024 | 1095 | [266–546](https://www.youtube.com/watch?v=D7arN5Je6WA&t=266s) | [841–1059](https://www.youtube.com/watch?v=D7arN5Je6WA&t=841s) | 367 |
| [Dr Gajendra Purohit 13](https://www.youtube.com/watch?v=QrcbgIMiVBg) | 20 Jun 2024 | 1232 | [532–835](https://www.youtube.com/watch?v=QrcbgIMiVBg&t=532s) | [1077–1194](https://www.youtube.com/watch?v=QrcbgIMiVBg&t=1077s) | 406 |
| [3Blue1Brown 3](https://www.youtube.com/playlist?list=PLZHQObOWTQDMsr9K-rj53DwVRMYO3t5Yr) | 30 Apr 2017 | 1053 | [97–279](https://www.youtube.com/watch?v=S0_qX4VJhMQ&t=97s) | [756–1006](https://www.youtube.com/watch?v=S0_qX4VJhMQ&t=756s) | [113](https://github.com/3b1b/captions/blob/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9/2017/derivative-formulas-geometrically/english/sentence_timings.json) |
| [3Blue1Brown 4](https://www.youtube.com/watch?v=YG15m2VwSjA) | 1 May 2017 | 956 | [251–496](https://www.youtube.com/watch?v=YG15m2VwSjA&t=251s) | [521–771](https://www.youtube.com/watch?v=YG15m2VwSjA&t=521s) | [111](https://github.com/3b1b/captions/blob/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9/2017/chain-rule-and-product-rule/english/sentence_timings.json) |
| [3Blue1Brown 7](https://www.youtube.com/watch?v=kfF40MiS7zA) | 4 May 2017 | 1106 | [293–589](https://www.youtube.com/watch?v=kfF40MiS7zA&t=293s) | [609–857](https://www.youtube.com/watch?v=kfF40MiS7zA&t=609s) | [125](https://github.com/3b1b/captions/blob/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9/2017/limits/english/sentence_timings.json) |

I selected a complete explanation or worked calculation for each window. The Hindi track uses automatic captions. For the English track I used the author's [pinned caption repository](https://github.com/3b1b/captions/tree/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9) and matched each `video_url.txt` to the playlist. Start seconds round down and end seconds round up from the first and last caption in the window. No caption spans both windows of a lesson. These are approximate teaching intervals, with no claim of frame-accurate cuts.

I inspected eight timeline previews per window, 96 in all, at 320 × 180. [previews.json](previews.json) lists the seconds. The public player specifies one preview every ten seconds for all six videos. All 12 windows have a `visual` note. Each note cites only sampled seconds. Small handwriting is often illegible at this size. AUDIT.md lists those cases.

## Verification and reproduction

[hashes.json](hashes.json) records SHA-256 digests for the two inputs, scripts, notes, the six earlier lesson files and 62 cached inputs. Those 62 comprise two playlist extracts, six metadata extracts, six storyboard layouts, six caption tracks, three caption URL files and 39 public preview sheets. It also records each section's inclusive, zero-based caption row range.

The two lesson files contain 12 English paraphrases of 83–113 whitespace-separated words. The exclusion set is the 24 videos in `evals/{teachers,transfer/sources,workshop/sources}/{gp,threeblue}.json`. None of the six new video IDs appears in any JSON, Markdown, Python, JSONL or TSV file under `evals/` outside `evals/secondpass/`. Later run outputs in that folder may cite these sources, so the scan skips it. No eight consecutive English word tokens from the six caption tracks appear in any section text or visual note. This check uses lowercase letters and ignores punctuation. It cannot establish translation quality for the Hindi lectures.

Run these offline from the repository root. The first command needs Python and SymPy. The second also needs Pillow and the capture cache. Both print only aggregate checks.

```sh
python3 -IB evals/secondpass/sources/validate.py
python3 -IB evals/secondpass/sources/validate.py --evidence
```

The first command checks the exact workshop schema, timing, uniqueness, word counts, hashes and 75 symbolic checks. It scans for question marks and common evaluation language. I also reviewed the text manually. The second command verifies the raw input hashes, matches caption boundaries, checks preview locations and rebuilds both lesson files in memory. [check.py](check.py) tests equations transcribed separately. It cannot read the board or prove that a caption is accurate.

For a fresh capture use an empty, ignored `.local/secondpass/cache/` in a separate working copy. The capture used Python 3.11.4, yt-dlp 2025.11.12, youtube-transcript-api 1.2.3, Pillow 12.3.0 and SymPy 1.14.0.

```sh
python3 -IB evals/secondpass/sources/fetch.py --previews
python3 -IB evals/secondpass/sources/tiles.py
python3 -IB evals/secondpass/sources/validate.py --evidence
```

[fetch.py](fetch.py) uses public metadata only for playlist and video identity. It saves the playlist index and ID pairs, selected fields of the watch metadata and the numeric storyboard layout. The repository files and preview sheets keep their original bytes. Expiring preview URLs and player HTML stay out of the cache. The script needs no account, cookies, paid service or video stream. It limits the ignored cache to 35,000,000 bytes including derived contact sheets. The capture, with its 12 contact sheets, used 5,344,939 bytes. Keep all raw files private.

If an upstream file changes, the original manifest remains the reference and the validator reports a mismatch. [build.py](build.py) contains the manual English text and caption anchors. Its default mode prints lengths. Use `--write` only to regenerate the lesson files in a working copy. The one-time `validate.py --record` command creates a new manifest and refuses to overwrite an existing one.
