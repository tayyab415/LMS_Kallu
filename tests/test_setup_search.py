"""Exercise the installer with synthetic files and no network or inference packages."""
import hashlib
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

from scripts import setup_search as setup


class SetupSearchTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "gemma"
        self.opener = self.enterContext(mock.patch.object(setup, "build_opener"))
        self.fetch = self.opener.return_value.open
        self.data = {name: name.encode() for name in setup.FILES}

    def run_setup(self, *args):
        files = {name: (len(body), hashlib.sha256(body).hexdigest()) for name, body in self.data.items()}
        log = io.StringIO()
        with mock.patch.multiple(setup, MODEL_DIR=self.root, FILES=files, CHUNK_SIZE=3), \
                redirect_stdout(log), redirect_stderr(log):
            code = setup.main(args)
        return code, log.getvalue()

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_check_reports_every_missing_file_without_creating_directories(self):
        code, log = self.run_setup("--check")
        self.assertEqual(code, 1)
        self.assertEqual(log.count("missing"), 4)
        self.assertFalse(self.root.exists())
        self.opener.assert_not_called()

    def test_check_includes_good_missing_short_and_same_size_corrupt_files(self):
        self.put("config.json", self.data["config.json"])
        short = self.put("tokenizer.json", b"short")
        name = "onnx/model_q4.onnx"
        corrupt = self.put(name, b"x" * len(self.data[name]))
        code, log = self.run_setup("--check")
        self.assertEqual(code, 1)
        self.assertIn("Verified config.json", log)
        self.assertIn("tokenizer.json failed (wrong size)", log)
        self.assertIn(f"{name} failed (SHA-256 mismatch)", log)
        self.assertIn("onnx/model_q4.onnx_data failed (missing)", log)
        self.assertEqual(short.read_bytes(), b"short")
        self.assertEqual(corrupt.read_bytes(), b"x" * len(self.data[name]))
        self.opener.assert_not_called()

    def test_downloads_only_pinned_text_files_then_skips_verified_files(self):
        names = ("config.json", "tokenizer.json", "onnx/model_q4.onnx", "onnx/model_q4.onnx_data")
        self.assertEqual(set(setup.FILES), set(names))
        base = ("https://huggingface.co/onnx-community/embeddinggemma-2-ONNX/resolve/"
                "daa72c51243991dfcaf9f9137d2c573d8f7790c0/")
        vision = self.put("onnx/vision_encoder_quantized.onnx_data", b"untouched")
        old = self.put("config.json", b"x" * len(self.data["config.json"]))
        before = old.stat().st_ino
        self.fetch.side_effect = [io.BytesIO(self.data[name]) for name in names]
        self.assertEqual(self.run_setup()[0], 0)
        self.assertEqual([call.args[0] for call in self.fetch.call_args_list], [base + name for name in names])
        self.assertNotEqual(before, old.stat().st_ino)
        for name, body in self.data.items():
            self.assertEqual((self.root / name).read_bytes(), body)
        self.opener.reset_mock()
        self.assertEqual(self.run_setup("--check")[0], 0)
        self.assertEqual(self.run_setup()[0], 0)
        self.opener.assert_not_called()
        self.assertEqual(vision.read_bytes(), b"untouched")

    def test_invalid_downloads_preserve_old_file_and_remove_staging_directory(self):
        self.data = {"config.json": b"good"}
        original = self.put("config.json", b"bad")
        for body, problem in [(b"go", "incomplete"), (b"goood", "size limit"), (b"oops", "SHA-256")]:
            with self.subTest(problem=problem):
                self.fetch.return_value = io.BytesIO(body)
                code, log = self.run_setup()
                self.assertEqual(code, 1)
                self.assertIn(problem, log)
                self.assertEqual(original.read_bytes(), b"bad")
                self.assertEqual(list(self.root.iterdir()), [original])

    def test_oversized_stream_stops_after_one_excess_byte(self):
        source, output = io.BytesIO(b"x" * 100), io.BytesIO()
        with self.assertRaisesRegex(setup.SetupError, "size limit"):
            setup.verify(source, 4, "", output)
        self.assertEqual(source.tell(), 5)
        self.assertLessEqual(output.tell(), 4)

    def test_interrupted_stream_hides_signed_url_and_never_installs_partial_file(self):
        self.data = {"config.json": b"good"}
        response = io.BytesIO()
        response.read = mock.Mock(side_effect=[b"go", TimeoutError("https://cdn.invalid/?signature=secret")])
        self.fetch.return_value = response
        code, log = self.run_setup()
        self.assertEqual(code, 1)
        self.assertIn("TimeoutError", log)
        self.assertNotIn("https://", log)
        self.assertNotIn("secret", log)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_replace_failure_preserves_old_file(self):
        self.data = {"config.json": b"good"}
        original = self.put("config.json", b"bad")
        self.fetch.return_value = io.BytesIO(b"good")
        with mock.patch.object(Path, "replace", side_effect=PermissionError):
            self.assertEqual(self.run_setup()[0], 1)
        self.assertEqual(original.read_bytes(), b"bad")
        self.assertEqual(list(self.root.iterdir()), [original])

    def test_redirect_skips_body_and_does_not_print_signed_url(self):
        self.data = {"config.json": b"good"}
        url = "https://cdn.invalid/file?signature=secret"
        body = io.BytesIO()
        body.read = mock.Mock()
        self.fetch.side_effect = [
            HTTPError("https://huggingface.co/file", 302, "Found", {"Location": url}, body),
            HTTPError(url, 403, f"Denied {url}", {}, io.BytesIO()),
        ]
        code, log = self.run_setup()
        self.assertEqual(code, 1)
        self.assertIn("HTTP 403", log)
        self.assertNotIn("secret", log)
        self.assertEqual(self.fetch.call_args.args[0], url)
        body.read.assert_not_called()
        self.assertTrue(body.closed)

    def test_refuses_https_downgrade_before_following_redirect(self):
        self.data = {"config.json": b"good"}
        headers = {"Location": "http://cdn.invalid/file"}
        self.fetch.side_effect = HTTPError("https://huggingface.co/file", 307, "Moved", headers, io.BytesIO())
        code, log = self.run_setup()
        self.assertEqual(code, 1)
        self.assertIn("non-HTTPS", log)
        self.fetch.assert_called_once()
