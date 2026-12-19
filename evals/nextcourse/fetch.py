"""Fetch the Open University Learning Analytics Dataset (OULAD) into .local/nextcourse/raw/.

Source and rights (checked 18 Dec 2026, primary sources):
  Kuzilek, Hlosta, Zdrahal (2017) "Open University Learning Analytics dataset",
  Scientific Data 4:170171, https://doi.org/10.1038/sdata.2017.171
  -> "The dataset is freely available ... under a CC-BY 4.0 license."
  UCI Machine Learning Repository id 349, https://doi.org/10.24432/C5KK69
  -> licence field: Creative Commons Attribution 4.0 International.
  The paper states the data is anonymised and cannot be linked to individual
  students. Student IDs are integers. There are no names in any table.

Stdlib only. Streams in 1 MiB chunks, refuses to exceed MAX_TOTAL_BYTES for
everything under .local/nextcourse/, checks the pinned SHA-256 and writes a
provenance file next to the archive. Nothing is uploaded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / ".local" / "nextcourse"
RAW_DIR = LOCAL / "raw"
MAX_TOTAL_BYTES = 220 * 1024 * 1024

URL = "https://archive.ics.uci.edu/static/public/349/open+university+learning+analytics+dataset.zip"
ZIP_NAME = "oulad-uci-349.zip"
DOI = "https://doi.org/10.24432/C5KK69"
PAPER = "https://doi.org/10.1038/sdata.2017.171"
LICENCE = "CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
ATTRIBUTION = ("Kuzilek J., Hlosta M., Zdrahal Z. Open University Learning Analytics dataset. "
               "Sci. Data 4:170171 (2017). The Open University. Via UCI ML Repository (id 349).")
# SHA-256 of the archive first fetched and verified on 18 Dec 2026. A changed
# upstream file is refused rather than silently used.
PINNED_SHA256 = "f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4"
NEEDED = ("vle.csv", "studentVle.csv", "studentRegistration.csv", "courses.csv")


def dir_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.exists() else 0


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inner_zip(path: Path) -> zipfile.ZipFile:
    """UCI wraps the CSVs; accept either flat CSVs or one nested zip."""
    z = zipfile.ZipFile(path)
    names = z.namelist()
    if all(any(n.endswith(f) for n in names) for f in NEEDED):
        return z
    nested = [n for n in names if n.endswith(".zip")]
    if len(nested) != 1:
        raise SystemExit(f"unexpected archive layout: {names}")
    import io
    return zipfile.ZipFile(io.BytesIO(z.read(nested[0])))


def fetch(force: bool = False, allow_unpinned: bool = False) -> dict:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    dest = RAW_DIR / ZIP_NAME
    if dest.exists() and not force:
        print(f"exists: {dest.relative_to(ROOT)}")
    else:
        tmp = dest.with_suffix(".part")
        budget = MAX_TOTAL_BYTES - dir_bytes(LOCAL)
        req = urllib.request.Request(URL, headers={"User-Agent": "nextcourse-eval/1.0"})
        written = 0
        with urllib.request.urlopen(req, timeout=300) as resp, open(tmp, "wb") as out:
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                written += len(chunk)
                if written > budget:
                    out.close()
                    tmp.unlink(missing_ok=True)
                    raise SystemExit(f"refusing: download would exceed the {MAX_TOTAL_BYTES} byte cap")
                out.write(chunk)
        os.replace(tmp, dest)
        print(f"fetched: {dest.relative_to(ROOT)} ({written} bytes)")
    digest = sha256(dest)
    if digest != PINNED_SHA256 and not allow_unpinned:
        raise SystemExit(f"SHA-256 mismatch: got {digest}, pinned {PINNED_SHA256}")
    z = inner_zip(dest)
    members = {n.rsplit("/", 1)[-1]: i.file_size for n, i in
               ((i.filename, i) for i in z.infolist()) if n.endswith(".csv")}
    missing = [f for f in NEEDED if f not in members]
    if missing:
        raise SystemExit(f"archive lacks {missing}")
    manifest = {"source_url": URL, "doi": DOI, "paper": PAPER, "licence": LICENCE,
                "attribution": ATTRIBUTION, "file": ZIP_NAME, "bytes": dest.stat().st_size,
                "sha256": digest, "pinned": digest == PINNED_SHA256,
                "csv_members_uncompressed_bytes": members,
                "checked_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (RAW_DIR / "provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({k: manifest[k] for k in ("bytes", "sha256", "pinned", "licence")}))
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--allow-unpinned", action="store_true",
                    help="only for the first fetch, before the digest is pinned")
    a = ap.parse_args()
    fetch(a.force, a.allow_unpinned)
