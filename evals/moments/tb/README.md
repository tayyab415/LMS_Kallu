# Six new 3Blue1Brown lectures

Internal source capture, 18 December 2026. [The official playlist](https://www.youtube.com/playlist?list=PLZHQObOWTQDMsr9K-rj53DwVRMYO3t5Yr) had 12 recordings. Positions 3, 4 and 7 were already among the [30 earlier lectures](../../lecture/timelines.py). I took all four unused lectures within 7 to 16 minutes and the two closest to that range. All six were available. They run 12:39 to 17:04, totalling 1:30:22.

Run from the project root with Python and Pillow. The first command checks the cache offline. The second rebuilds it from public pages and refuses changed inputs.

```sh
python3 -B -m evals.moments.tb.fetch
python3 -B -m evals.moments.tb.fetch --fetch
```

[sources.json](sources.json) pins the playlist positions, video IDs, URLs and hashes. The fetch checks the playlist owner and each public watch page against the channel ID. Each pinned [caption directory](https://github.com/3b1b/captions/tree/9aef876b0ed62ce4f099c0a2f0e7a52e8d1058c9) links back to the same video. All 615 English sentence timings fit without clipping. Overlaps stay intact. The source leaves gaps in speech coverage. We did not check transcription accuracy against audio.

The watch page supplies whole seconds in `videoDetails.lengthSeconds` and the preview interval in the storyboard specification. Each preview represents a 5 or 10 second slot. Its exact capture instant is unknown. The 91 highest-resolution sheets contained 796 declared cells. Six started at or beyond the end, one per recording. The cache keeps all 790 in-range cells in row order as 320 × 180 PNGs.

The sheet hash covers the ordered binary SHA-256 digests of the original JPEGs. The RGB hash covers the concatenated pixels of all in-range tiles. The normalized caption hash covers the local JSON bytes. Only the ignored `.local/moments/tb/` directory holds captions, images and the relative-path manifest. No watch HTML, temporary image URLs or video files are saved.
