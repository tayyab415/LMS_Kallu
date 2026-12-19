# Dr Gajendra Purohit, six full lectures

Internal inputs collected on 18 December 2026. Only one unused video in the
[earlier probability playlist](https://www.youtube.com/playlist?list=PLU6SqdYcYsfIdsgzEZPlEz2PIn3gWgBtq)
ran 7 to 15 minutes. We used six lectures on probability from the same instructor's
[Advanced Engineering Mathematics playlist](https://www.youtube.com/playlist?list=PLU6SqdYcYsfI7fcHXlqXSw4mem16FLhrY).
Positions 91, 94, 95, 96, 98 and 99 cover 4,125.36 seconds in total.
[Source records](sources.json) pin the IDs, URLs, timing and hashes.

Run `python3 -B -m evals.moments.gp.fetch` from the repository root with
Pillow and WebP support. We used Python 3.11.4 and Pillow 12.3.0.
The default check runs offline. Add `--fetch` to rebuild
`.local/moments/gp/manifest.json` and its sibling files. A changed source
hash stops the rebuild before it replaces local data.

- The public playlist and watch pages give the channel, video IDs, Hindi track
  and preview grid. The adapter checks for overlap with all 30 earlier IDs.
  Duration uses the longest published video track estimate in milliseconds,
  converted to seconds. No audio or video files enter the cache.
- Direct caption links returned empty responses. We used the public
  [FreeTranscriptAPI caption endpoint](https://freetranscriptapi.com/docs)
  and checked the returned language and title against each watch page.
  Its response omits the video ID. The 1,609 automatic captions retain
  overlapping cues. Eight end times fell past the video and were clipped.
  The final 5.32 seconds of gp-a5 and 7.20 seconds of gp-a6 have no captions.
  Maths terms can be mistranscribed.
- The adapter reads all 97 sheets in order. Each five-second slot that starts
  inside the video gets a 320 × 180 lossless WebP crop. Each grid has one extra cell
  beyond the end. The check decodes all 828 tiles and compares their ordered
  RGB hash with the original crops. SHA-256 also covers the concatenated JPEG
  sheets per video and the saved caption JSON. A slot gives approximate timing.
  The boards are visible, though small chalk marks can be hard to read.
