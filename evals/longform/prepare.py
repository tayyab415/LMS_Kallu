"""Optional caption-only index preparation. Does not read any annotations."""
import json
from time import perf_counter

from learning import lectures, segments
from scripts.lectures import FOLDER, originals, sources
from .run import RESULTS, digest, freeze


def main():
    manifest = sources()
    originals(manifest, fetch=False)
    freeze(manifest)
    encoder = lectures.local_encoder()
    if encoder is None:
        raise RuntimeError("Missing local encoder")
    RESULTS.mkdir(exist_ok=True)
    for lesson in manifest["lectures"]:
        if lesson["split"] != "test":
            continue
        lid, duration = lesson["id"], lesson["duration"]
        path = FOLDER / "index" / f"{lid}.npz"
        if path.exists():
            continue
        print("Indexing", lid, flush=True)
        cues = lectures.read_cues(FOLDER / f"{lid}.en.vtt")
        start = perf_counter()
        windows = segments.windows(lid, duration, cues)
        lectures.CaptionArchive(path, windows, encoder)
        elapsed = perf_counter() - start
        result = dict(lesson=lid, sha256=digest(path), windows=len(windows),
                      seconds=elapsed, seconds_per_hour=elapsed * 3600 / duration)
        with (RESULTS / f"build-{lid}.json").open("x") as out:
            json.dump(result, out, indent=2)
        print(lid, elapsed, flush=True)


if __name__ == "__main__":
    main()
