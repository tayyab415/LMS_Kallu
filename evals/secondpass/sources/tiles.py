"""Inspect selected storyboard thumbnails locally. Never copy these sheets into the source set."""

from io import BytesIO
from pathlib import Path
import sys
import argparse

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import CACHE, HERE, address, load, preview_image, require, store


def tiles(directory, times):
    board = load(directory / "cadence.json")
    w, h = board["width"], board["height"]
    scale = 2 if w < 240 else 1
    cell_width, cell_height = w * scale, h * scale + 16
    view = Image.new("RGB", (cell_width * 4, cell_height * ((len(times) + 3) // 4)))
    draw = ImageDraw.Draw(view)
    for j, t in enumerate(times):
        sheet, offset, approx = address(board, t)
        image = preview_image((directory / f"M{sheet}.sprite").read_bytes(), board)
        y, x = divmod(offset, board["columns"])
        require((y + 1) * h <= image.height, "Out of range tile")
        tile = image.crop((x * w, y * h, (x + 1) * w, (y + 1) * h))
        left, top = j % 4 * cell_width, j // 4 * cell_height
        draw.text((left + 3, top), f"~{approx:.1f} s   M{sheet}, tile {offset}", fill="white")
        view.paste(tile.resize((cell_width, h * scale)), (left, top + 16))
    return view


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--course", choices=["gp", "threeblue"])
    parser.add_argument("--position", type=int, choices=[3, 4, 5, 7, 12, 13])
    args = parser.parse_args()
    for course, positions in load(HERE / "previews.json").items():
        if args.course and args.course != course:
            continue
        for pos, sections in positions.items():
            if args.position and args.position != int(pos):
                continue
            for index, times in enumerate(sections, 1):
                view = tiles(CACHE / course / pos, times)
                data = BytesIO()
                view.save(data, format="PNG")
                output = CACHE / "views" / f"{course}-{pos}-{index}.png"
                if output.exists() and output.read_bytes() != data.getvalue():
                    output.unlink()  # Derived contact sheet only.
                store(output, data.getvalue())
                print(output.name)


if __name__ == "__main__":
    main()
