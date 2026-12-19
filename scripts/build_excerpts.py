"""Rebuild an optional exact-source preview index with the installed local encoder."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from learning import encoding, excerpts, find


def build(path):
    raw = find.CATALOGUE.read_bytes()
    result = excerpts.pack(raw, encoding.REVISION, encoding.Encoder())
    loaded = excerpts.Excerpts(result, raw, encoding.REVISION)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        staged = Path(f.name)
        try:
            json.dump(result, f, separators=(",",":"))
            f.write("\n")
            f.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)
    print(len(loaded.source),"chapters",sum(map(len,loaded.source.values())),"source lines",
          path.stat().st_size,"bytes")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=excerpts.INDEX)
    build(p.parse_args().output)
