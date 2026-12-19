"""Fetch the Canvas Network Person-Course dataset into .local/replay/raw/.

Source and licence (checked 18 Dec 2026 via the Dataverse API):
  https://doi.org/10.7910/DVN/1XORAL  (Harvard Dataverse, version 2.0)
  Licence: Creative Commons Attribution 4.0 International, attribution
  "Canvas Network, Instructure, Inc."

Stdlib only. Streams to disk in 1 MiB chunks, refuses to write more than
MAX_TOTAL_BYTES, verifies the publisher's MD5 and records a SHA-256.
Raw rows never leave .local/replay/ (git-ignored).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / ".local" / "replay" / "raw"
MAX_TOTAL_BYTES = 100 * 1024 * 1024  # hard cap for everything under .local/replay

DATASET_DOI = "doi:10.7910/DVN/1XORAL"
DATASET_URL = "https://doi.org/10.7910/DVN/1XORAL"
LICENCE = "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
ATTRIBUTION = "Canvas Network Person-Course (1/2014 - 9/2015) De-Identified Dataset, Canvas Network, Instructure, Inc."

CSV_NAME = "CNPC_1401-1509_DI_v1_1_2016-03-01.csv"
# Dataverse file id -> (local name, publisher MD5)
FILES = {
    2789854: (CSV_NAME, "9086dcdead3758eced7e5d4eb4ba402c"),
    2789855: ("Canvas_Network_Person-Course_Documentation.pdf", "2b6db53fc752d8f2f52e7e9f573dfb30"),
}
# SHA-256 of the bytes first fetched and verified on 18 Dec 2026
PINNED_SHA256 = {
    "CNPC_1401-1509_DI_v1_1_2016-03-01.csv": "e0c8d43355a0ce7d3a1ff74206e7f29392223168080b2a40b57143128a483326",
    "Canvas_Network_Person-Course_Documentation.pdf": "1bd02344787ee45d486fbf9a3510025cffa61161b182a10c977087e22059c63d",
}


def _url(file_id: int) -> str:
    # format=original returns the CSV as uploaded rather than Dataverse's .tab export
    return f"https://dataverse.harvard.edu/api/access/datafile/{file_id}?format=original"


def _dir_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.exists() else 0


def fetch(force: bool = False) -> dict:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"doi": DATASET_DOI, "url": DATASET_URL, "licence": LICENCE,
                "attribution": ATTRIBUTION, "files": {}}
    for file_id, (name, md5_expected) in FILES.items():
        dest = RAW_DIR / name
        if dest.exists() and not force:
            print(f"exists: {dest.relative_to(ROOT)}")
        else:
            tmp = dest.with_suffix(dest.suffix + ".part")
            budget = MAX_TOTAL_BYTES - _dir_bytes(RAW_DIR.parent)
            req = urllib.request.Request(_url(file_id), headers={"User-Agent": "replay-eval/1.0"})
            written = 0
            with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > budget:
                        out.close()
                        tmp.unlink(missing_ok=True)
                        raise SystemExit(f"refusing: {name} would exceed the {MAX_TOTAL_BYTES} byte cap")
                    out.write(chunk)
            os.replace(tmp, dest)
            print(f"fetched: {dest.relative_to(ROOT)} ({written} bytes)")
        md5 = hashlib.md5()
        sha = hashlib.sha256()
        with open(dest, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                md5.update(chunk)
                sha.update(chunk)
        md5_ok = md5.hexdigest() == md5_expected
        pinned = PINNED_SHA256.get(name)
        sha_ok = pinned is None or sha.hexdigest() == pinned
        manifest["files"][name] = {"file_id": file_id, "bytes": dest.stat().st_size,
                                   "md5": md5.hexdigest(), "publisher_md5": md5_expected,
                                   "md5_ok": md5_ok, "sha256": sha.hexdigest(),
                                   "sha256_pinned_ok": sha_ok}
        if not (md5_ok and sha_ok):
            raise SystemExit(f"checksum mismatch for {name}: md5 {md5.hexdigest()} sha256 {sha.hexdigest()}")
        print(f"  md5 {'ok' if md5_ok else 'DIFFERS from publisher'}  sha256 {sha.hexdigest()}")
    (RAW_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2))
    return manifest


if __name__ == "__main__":
    fetch(force="--force" in sys.argv)
