"""Cut public storyboard preview tiles at chosen times (private visual check).

Reads the sprite sheets fetch.py cached under .local/transfer/source-cache/<course>/<video>/sb/
and writes a contact sheet per section to .local/transfer/source-cache/tiles/. Tiles are
low-resolution timeline previews (about one per 2-10 s); their times are approximate.

    python3 -I evals/transfer/sources/tiles.py            # all sections in gp.json + threeblue.json
"""
import hashlib
import json
import math
import pathlib

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
CACHE = HERE.parents[2] / ".local" / "transfer" / "source-cache"


def tile(course, vid, t):
    d = CACHE / course / vid / "sb"
    info = json.loads((d / "info.json").read_text())
    per = info["cols"] * info["rows"]
    k = math.floor(t * info["fps"])
    sheet, off = divmod(k, per)
    img = Image.open(d / f"M{sheet}.jpg").convert("RGB")
    x, y = (off % info["cols"]) * info["w"], (off // info["cols"]) * info["h"]
    return img.crop((x, y, x + info["w"], y + info["h"])), round(k / info["fps"], 1)


def main():
    out = CACHE / "tiles"
    out.mkdir(parents=True, exist_ok=True)
    log = []
    for course in ("gp", "threeblue"):
        mod = json.loads((HERE / f"{course}.json").read_text())
        for les in mod["lessons"]:
            vid = les["source"].split("v=")[1][:11]
            for i, ch in enumerate(les["chapters"]):
                n = 8
                times = [ch["start"] + (ch["end"] - ch["start"]) * (j + 0.5) / n for j in range(n)]
                tiles = [tile(course, vid, t) for t in times]
                w, h = tiles[0][0].size
                sheet = Image.new("RGB", (w * 4, h * 2))
                for j, (im, _) in enumerate(tiles):
                    sheet.paste(im, ((j % 4) * w, (j // 4) * h))
                sheet = sheet.resize((sheet.width * 2, sheet.height * 2)) if w < 200 else sheet
                name = f"{les['id']}_{i}.png"
                sheet.save(out / name)
                log.append({"lesson": les["id"], "chapter": i, "sheet": name,
                            "approx_seconds": [s for _, s in tiles],
                            "sha256": hashlib.sha256(sheet.tobytes()).hexdigest()})
    (out / "tiles.json").write_text(json.dumps(log, indent=1))
    print(len(log), "contact sheets in", out)


if __name__ == "__main__":
    main()
