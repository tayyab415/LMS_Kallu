"""Source and scope invariants for the optional line that accompanies a search result."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np

from learning import excerpts, find, lookup
from learning.server import create_app


class ExcerptTests(unittest.TestCase):
    def setUp(self):
        self.catalogue = json.dumps([{"lessons": [{"id": "phases", "chapters": [
            {"text": "First line. A second sentence!", "visual": "A sliver."},
            {"text": "Something later?", "visual": ""},
        ]}]}]).encode()
        self.basis = np.eye(4, excerpts.WIDTH, dtype="f")
        self.encoder = Mock()
        self.encoder.document.side_effect = list(self.basis)
        self.blob = excerpts.pack(self.catalogue, "check", self.encoder)
        self.lines = excerpts.Excerpts(self.blob, self.catalogue, "check")

    def test_source_order_punctuation_and_picture(self):
        self.assertEqual(self.lines.source["phases.0"], [
            ("text","First line."), ("text","A second sentence!"), ("visual","A sliver.")])
        self.assertEqual(self.lines.source["phases.1"], [("text","Something later?")])
        self.assertEqual(self.lines.evidence("phases.0", self.basis[1]),
                         {"source":"text","text":"A second sentence!"})
        self.assertEqual(self.lines.evidence("phases.0", self.basis[2]),
                         {"source":"visual","text":"A sliver."})
        self.assertEqual(self.lines.choose("phases.0", self.basis[0]+self.basis[1]), 0)
        self.assertEqual(self.encoder.document.call_count, 4)

    def test_rejects_content_change_wrong_revision_and_invalid_bytes(self):
        for blob, catalogue, revision in [
            (self.blob, self.catalogue+b" ", "check"),
            (self.blob, self.catalogue, "other"),
            (self.blob | {"vectors":"not base64"}, self.catalogue, "check"),
            (self.blob | {"vectors":""}, self.catalogue, "check"),
        ]:
            with self.assertRaises(ValueError):
                excerpts.Excerpts(blob, catalogue, revision)
        for rows in (self.basis[:-1], self.basis * float("nan")):
            raw = rows.astype("<f2").tobytes()
            forged = self.blob | {"vectors":base64.b64encode(raw).decode(),
                                  "sha256":excerpts.digest(self.catalogue, self.lines.source, raw)}
            with self.assertRaises(ValueError):
                excerpts.Excerpts(forged, self.catalogue, "check")

    def index(self):
        obj = lookup.Library()
        obj.disabled = False
        obj.previews = self.lines
        obj.encoder = self.encoder
        self.encoder.query.return_value = self.basis[2]
        obj.data = {"minimum":.60, "keys":["phases.0", "phases.1"]}
        obj.matrices = {"query": np.stack([self.basis[2]*.75, self.basis[2]])}
        return obj

    def test_same_encoder_call_and_same_order_no_line_when_unrequested(self):
        obj = self.index()
        default = obj.search("sliver")
        self.assertEqual(default, [{"lesson":"phases","topic":1},{"lesson":"phases","topic":0}])
        self.encoder.reset_mock()
        with_preview = obj.search("sliver", preview=True)
        self.encoder.query.assert_called_once_with("sliver")
        self.assertEqual([hit.pop("preview")["text"] for hit in with_preview],
                         ["Something later?", "A sliver."])
        self.assertEqual(with_preview, default)
        self.assertEqual(obj.within("sliver", "phases", [], preview=True), [])
        self.encoder.query.assert_called_once()

    def test_only_allowed_sources_examined(self):
        obj = self.index()
        obj.previews = Mock(wraps=self.lines)
        hit, = obj.within("sliver", "phases", [0], preview=True)
        obj.previews.evidence.assert_called_once()
        self.assertEqual(obj.previews.evidence.call_args.args[0], "phases.0")
        self.assertEqual(hit["preview"], {"source":"visual","text":"A sliver."})
        obj.data["minimum"] = .90
        self.assertEqual(obj.within("sliver","phases",[0],preview=True), [])
        obj.previews.evidence.assert_called_once()

    def test_failed_line_lookup_keeps_navigation_without_partial_previews(self):
        obj = self.index()
        expected = obj.search("private question")
        obj.previews = Mock()
        obj.previews.evidence.side_effect = [{"source":"text","text":"Something later?"},
                                            ValueError("private question")]
        with self.assertLogs(lookup.__name__, level="WARNING") as logs:
            self.assertEqual(obj.search("private question", preview=True), expected)
        self.assertNotIn("private question", str(logs.output))
        self.assertIsNone(obj.previews)
        self.assertEqual(obj.search("repeat", preview=True), expected)

    def test_missing_or_stale_file_only_disables_previews(self):
        with tempfile.TemporaryDirectory() as home, patch.object(find.Finder, "_load"):
            path = Path(home) / "index"
            obj = self.index()
            with patch.object(excerpts, "INDEX", path):
                obj._load()
                self.assertIsNone(obj.previews)
                path.write_text("{}")
                with self.assertLogs(lookup.__name__, level="WARNING"):
                    obj._load()
                self.assertIsNone(obj.previews)
                self.assertEqual(len(obj.search("sliver",preview=True)),2)

    def test_api_requires_explicit_boolean_and_respects_pause(self):
        obj = self.index()
        with tempfile.TemporaryDirectory() as root:
            app = create_app(root, finder=obj)
            client = app.test_client()
            client.get("/api/state")
            params = dict(q="sliver", lesson="phases", at=10)
            for v in ("yes", 1, None, {}, []):
                self.assertEqual(client.post("/api/find", json=dict(params,preview=v)).status_code, 400)
            self.encoder.query.assert_not_called()
            self.assertEqual(client.post("/api/find", json=dict(params,preview=True,at=9.999)).json["hits"],[])
            self.encoder.query.assert_not_called()
            for options in ({}, {"preview":False}, {"preview":True}):
                result = client.post("/api/find", json=params|options)
                self.assertIn("no-store", result.headers["Cache-Control"])
                hit, = result.json["hits"]
                self.assertEqual(hit["topic"], 0)
                self.assertEqual("preview" in hit, bool(options.get("preview")))
                if "preview" in hit:
                    self.assertEqual(hit["preview"]["text"], "A sliver.")


if __name__=="__main__":
    unittest.main()
