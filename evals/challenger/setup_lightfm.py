"""Build the pinned LightFM 1.17 into .local/challenger/site/ without touching any global environment.

  python3 evals/challenger/setup_lightfm.py          # ~3 s compile, ~3.5 MB on disk

Why a manual build: the base interpreter's setuptools is broken (backports.tarfile import error),
so `pip install` cannot build the sdist. LightFM ships its Cython output as plain C, so one `cc`
call against the running Python's headers is enough. Flags follow LightFM's setup.py
(`-ffast-math`), minus `-march=native` so the build is the same on any Apple Silicon Mac.
The OpenMP variant is not built (Apple clang has no OpenMP); training is single-threaded.

Steps: download the pinned sdist (316,399 bytes) -> check SHA-256 -> extract only the Python
modules and the no-OpenMP C file with tarfile's 'data' filter -> compile -> import check ->
write BUILD.json with hashes. Stdlib only. Network is used once for the download.
"""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((Path(__file__).with_name("config.json")).read_text())["library"]
BASE = ROOT / ".local" / "challenger"
DL = BASE / "dl" / "lightfm-1.17.tar.gz"
SRC = BASE / "src"
SITE = BASE / "site"
PKG = SITE / "lightfm"
MAX_BYTES = 1_000_000
C_FILE = "lightfm-1.17/lightfm/_lightfm_fast_no_openmp.c"
PY_FILES = ("__init__.py", "_lightfm_fast.py", "lightfm.py", "data.py", "evaluation.py", "cross_validation.py")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download() -> None:
    if DL.exists() and sha256(DL) == CFG["sdist_sha256"]:
        return
    DL.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(CFG["sdist_url"], timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise SystemExit("sdist larger than expected; refusing")
    if hashlib.sha256(data).hexdigest() != CFG["sdist_sha256"]:
        raise SystemExit("sdist SHA-256 mismatch; refusing")
    DL.write_bytes(data)


def extract() -> Path:
    if SRC.exists():
        shutil.rmtree(SRC)
    SRC.mkdir(parents=True)
    wanted = {C_FILE} | {f"lightfm-1.17/lightfm/{n}" for n in PY_FILES}
    with tarfile.open(DL, "r:gz") as tf:
        members = [m for m in tf.getmembers() if m.name in wanted and m.isfile()]
        if {m.name for m in members} != wanted:
            raise SystemExit(f"sdist is missing files: {sorted(wanted - {m.name for m in members})}")
        tf.extractall(SRC, members=members, filter="data")
    return SRC / "lightfm-1.17" / "lightfm"


def build(src: Path) -> Path:
    if PKG.exists():
        shutil.rmtree(PKG)
    PKG.mkdir(parents=True)
    for n in PY_FILES:
        shutil.copy2(src / n, PKG / n)
    out = PKG / ("_lightfm_fast_no_openmp" + sysconfig.get_config_var("EXT_SUFFIX"))
    inc = sysconfig.get_paths()["include"]
    cmd = ["cc", "-O3", "-ffast-math", "-fPIC", "-shared", "-undefined", "dynamic_lookup", "-w",
           f"-I{inc}", str(src / "_lightfm_fast_no_openmp.c"), "-o", str(out)]
    subprocess.run(cmd, check=True)
    return out


def check() -> str:
    code = ("import sys, warnings; sys.path.insert(0, sys.argv[1]); warnings.simplefilter('ignore');"
            "import lightfm, numpy as np, scipy.sparse as sp; from lightfm import LightFM;"
            "assert lightfm.__version__ == '1.17', lightfm.__version__;"
            "assert lightfm.__file__.startswith(sys.argv[1]), lightfm.__file__;"
            "m = LightFM(loss='warp', no_components=4, random_state=0);"
            "m.fit(sp.coo_matrix(np.eye(6, dtype=np.float32)), epochs=2);"
            "print(lightfm.__version__)")
    return subprocess.run([sys.executable, "-I", "-c", code, str(SITE)], check=True,
                          capture_output=True, text=True).stdout.strip()


def main() -> int:
    download()
    so = build(extract())
    version = check()
    cc = subprocess.run(["cc", "--version"], capture_output=True, text=True).stdout.splitlines()[0]
    manifest = {
        "lightfm": version, "sdist_sha256": sha256(DL), "extension": so.name, "extension_sha256": sha256(so),
        "python": platform.python_version(), "machine": platform.machine(), "compiler": cc,
        "flags": "-O3 -ffast-math (no -march=native, no OpenMP)",
        "disk_bytes": sum(p.stat().st_size for p in BASE.rglob("*") if p.is_file()),
    }
    (SITE / "BUILD.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
