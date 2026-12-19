"""Install the four text model files for optional local chapter search."""
import argparse
import hashlib
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener


# Match learning.encoding without importing the optional inference packages.
MODEL_DIR = Path(__file__).resolve().parents[1] / ".local" / "gemma"
MODEL = "onnx-community/embeddinggemma-2-ONNX"
REVISION = "daa72c51243991dfcaf9f9137d2c573d8f7790c0"
FILES = {
    # Relative path, exact byte count and SHA-256 at this revision.
    "config.json": (5_031, "8d011bfe08b5e345bbe0b81e5c6fd02c381920b345b986047bc2a33ce7b90d1d"),
    "tokenizer.json": (32_170_510, "4d777ef5bdc1aa36227abdfb77c3e49e7b9c892d16e1b6bda41c393504828be4"),
    "onnx/model_q4.onnx": (490_742, "f9eeba97acddf139b8ee2ddf04bc30dceafa88de93fadf74d7644e0d61a477a9"),
    "onnx/model_q4.onnx_data": (174_028_800, "c3975f2d1ab7a1878ae31a7d7a9b7804a827aff3800b60dfceafce21cac3df49"),
}
CHUNK_SIZE = 1024 * 1024


class SetupError(Exception):
    """Only fixed, safe messages may reach the terminal."""


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args):
        # urllib's default handler reads the entire redirect body into memory.
        return None


def open_download(url):
    opener = build_opener(NoRedirects)
    for _ in range(6):
        if urlsplit(url).scheme != "https":
            raise SetupError("refused a non-HTTPS redirect")
        try:
            return opener.open(url, timeout=60)
        except HTTPError as exc:
            with exc:
                if exc.code not in (301, 302, 303, 307, 308) or not exc.headers.get("Location"):
                    raise SetupError(f"HTTP {exc.code}") from None
                url = urljoin(url, exc.headers["Location"])
    raise SetupError("too many redirects")


def verify(source, size, checksum, output=None):
    digest = hashlib.sha256()
    remaining = size
    # One extra byte detects oversized responses even without Content-Length.
    while chunk := source.read(min(CHUNK_SIZE, remaining + 1)):
        remaining -= len(chunk)
        if remaining < 0:
            raise SetupError("exceeded size limit")
        digest.update(chunk)
        if output is not None:
            output.write(chunk)
    if remaining:
        raise SetupError("incomplete file")
    if digest.hexdigest() != checksum:
        raise SetupError("SHA-256 mismatch")


def ensure_file(name, size, checksum, check_only, *, root=None, model=None, revision=None):
    path = (root or MODEL_DIR) / name
    try:
        if path.stat().st_size != size:
            raise SetupError("wrong size")
        with path.open("rb") as source:
            verify(source, size, checksum)
        return
    except (FileNotFoundError, SetupError):
        if check_only:
            raise

    print(f"Downloading {name} ({size:,} bytes)", flush=True)
    url = f"https://huggingface.co/{model or MODEL}/resolve/{revision or REVISION}/{name}"
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / path.name
        with open_download(url) as response, staged.open("wb") as output:
            verify(response, size, checksum, output)
        staged.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="Verify all four files offline without writing anything.")
    args = parser.parse_args(argv)
    failed = False
    for name, (size, checksum) in FILES.items():
        try:
            ensure_file(name, size, checksum, args.check)
        except FileNotFoundError:
            reason = "missing"
        except SetupError as exc:
            reason = str(exc)
        except Exception as exc:
            # Network errors can contain signed redirect URLs.
            reason = type(exc).__name__
        else:
            print(f"Verified {name}")
            continue
        print(f"{name} failed ({reason})", file=sys.stderr)
        failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
