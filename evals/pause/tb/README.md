# Six 3Blue1Brown puzzle videos

Internal source capture, 18 December 2026. All six videos come from [Puzzles with beautiful solutions](https://www.youtube.com/playlist?list=PLZHQObOWTQDPSKntUcMArGheySM4gL7wS). I worked backwards from the end of the playlist, looking for unused 10 to 20 minute videos with a matching, valid English timeline. The IDs below follow playlist order.

| Local ID | Position | Video | Runtime | Cues | Seconds with captions |
| --- | ---: | --- | ---: | ---: | ---: |
| tb-b1 | 14 | [Slicing a cone](https://www.youtube.com/watch?v=pQa_tWZmlGs) | 12:51 | 79 | 670.32 |
| tb-b2 | 19 | [Stolen necklaces](https://www.youtube.com/watch?v=yuVqxCSsE7c) | 19:21 | 136 | 1,015.96 |
| tb-b3 | 22 | [The brachistochrone](https://www.youtube.com/watch?v=Cld0p3a43fU) | 16:01 | 138 | 855.64 |
| tb-b4 | 23 | [The chessboard puzzle](https://www.youtube.com/watch?v=wTJI_WuZSwE) | 18:42 | 136 | 958.16 |
| tb-b5 | 24 | [Colliding blocks and pi](https://www.youtube.com/watch?v=brU5yLm9DZM) | 14:40 | 106 | 740.34 |
| tb-b6 | 27 | [Music and measure theory](https://www.youtube.com/watch?v=cyW5z-M2yzw) | 13:13 | 85 | 658.08 |

All 680 source cues fit without clipping. Their intervals cover 4,898.50 of 5,688 seconds (86.12%), counting overlaps once. Gaps remain, including 4.64 to 28.10 seconds after the last cue. We kept every sentence in the [creator's English timing files](https://github.com/3b1b/captions/tree/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9). We did not check the words or timestamps against audio.

## Check or rebuild

Run from the project root with Python and Pillow. The first command checks the local manifest and all six caption hashes offline. Only the second contacts the public sources. It checks every input before writing missing files and refuses to overwrite changed ones.

```sh
python3 -m evals.pause.tb.fetch
python3 -m evals.pause.tb.fetch --fetch
```

[sources.json](sources.json) pins the public video IDs, positions, source links and SHA-256 hashes. The script checks the playlist owner and each watch page against the [channel](https://www.youtube.com/channel/UCYO_jab_esuFRV4b17AJtAw). Duration comes from the watch page's whole-second `videoDetails.lengthSeconds`. Playlist badges can round up by a second.

Each pinned `video_url.txt` must identify the same recording. The GitHub Contents requests use `Accept: application/vnd.github.raw+json` to hash the original bytes of that file and `english/sentence_timings.json`. The script trims outer whitespace, clips cue edges to the recording and sorts by start then end. It rejects empty text, invalid times and cues with no duration left. It preserves overlaps.

The exclusion hash covers the 42 sorted IDs, one per line with a final newline. It combines [30 earlier lessons](../../lecture/timelines.py) with six IDs each from the local GP and 3Blue1Brown manifests. The 12 IDs are pinned so the check also works without those two caches. If present, the earlier manifests must match.

Only `.local/pause/tb/` holds the normalized timelines and relative-path manifest (133,391 bytes). No HTML, raw caption files or media are saved. Public page changes or an anonymous request limit may block a rebuild. The local check needs no network access.
