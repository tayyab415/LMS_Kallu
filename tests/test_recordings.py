"""The same caption interface can be used without the developer evaluation set."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import numpy as np

from learning import recordings
from learning.segments import Segment


class TestCaptions(unittest.TestCase):
    def test_webvtt_settings_markup_newlines_and_overlap(self):
        sample="\ufeffWEBVTT example\r\nKind: captions\r\n\r\n"+"""NOTE static text
Do not index this.

STYLE
::cue { color: blue }

REGION
id:top

foo
01:01.012 --> 01:04.900 align:end
<v tutor>नमस्ते</v>
<c.yellow>A &amp; B</c><01:03.000>

01:02.010 --> 00:01:04.820
Rolling caption
"""
        self.assertEqual(recordings.captions(sample),
                         [dict(start=61.012,end=64.9,text="नमस्ते A & B"),
                          dict(start=62.01,end=64.82,text="Rolling caption")])

    def test_broken_time_or_empty_transcript_must_not_shift_other_cues(self):
        for malformed in ("", "Wrong header", "WEBVTT\n\nNOTE not a transcript",
                          "WEBVTT\n\n00:02.000 --> 00:01.000\nHi",
                          "WEBVTT\n\n00:00.000 --> 00:60.000\nHi",
                          "WEBVTT\n\n00:00.000 --> 00:01.000\nHi\n00:01.000 --> 00:03.000\nBye",
                          "WEBVTT\n\n00:00.000 --> 00:01.000\n<i></i>"):
            with self.subTest(text=malformed),self.assertRaises(ValueError):
                recordings.captions(malformed)

    def test_filenames_are_unique_ids_without_hints_or_titles(self):
        with tempfile.TemporaryDirectory() as folder:
            files=[Path(folder)/f"{lid}.vtt" for lid in ("c","b")]
            for f in files:
                f.write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nOne")
            self.assertEqual([s.lesson for s in recordings.read_vtt(files)],["b","c"])
            with self.assertRaises(ValueError):
                recordings.read_vtt(files*2)


class TestArchive(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.index=Path(directory.name)/"learn"/"private.npz"
        self.items=[Segment("a",0,10,20,"first"),Segment("a",27,40,55,"second"),Segment("b",0,9,15,"third")]
        self.vectors=np.eye(3,768,dtype=np.float32)
        self.encoder=Mock()
        self.encoder.query.return_value=self.vectors[1]+self.vectors[2]*3
        recordings.save(self.index,self.items,self.vectors,"test")
        self.archive=recordings.Archive(self.index,encoder=self.encoder,revision="test",minimum=.2)

    def test_scope_and_exact_cutoff(self):
        self.assertEqual(self.archive.search("Second",lesson="a",until=19.999),[])
        self.encoder.query.assert_not_called()
        self.assertEqual(self.archive.search("Second",lesson="a",until=54.999),[])
        self.assertEqual([hit.passage for hit in self.archive.search("Second",lesson="a",until=55)],
                         self.items[1:2])
        self.assertEqual([hit.passage for hit in self.archive.search("Second")],[self.items[2],self.items[1]])
        with self.assertRaises(ValueError):
            self.archive.search("Second",until=1)
        with self.assertRaises(ValueError):
            self.archive.search(" ")

    def test_queries_leave_no_files_or_index_changes(self):
        before=self.index.read_bytes()
        self.archive.search("My private study goal")
        self.assertEqual(before,self.index.read_bytes())
        self.assertEqual(list(self.index.parent.iterdir()),[self.index])
        self.assertEqual(self.index.stat().st_mode&0o077,0)

    def test_incremental_refresh_changes_time_deduplicates_text_and_drops_removed_cues(self):
        other=[Segment("c",2,4,6,"first"),Segment("c",5,9,15,"new"),Segment("c",50,64,77,"new")]
        self.encoder.document.return_value=self.vectors[2]
        stats=recordings.build(self.index,other,self.encoder,"test")
        self.assertEqual((stats["encoded"],stats["windows"]),(1,3))
        self.encoder.document.assert_called_once_with("","new")
        obj,table=recordings.load(self.index,"test")
        self.assertEqual(other,obj)
        np.testing.assert_array_equal(table,self.vectors[[0,2,2]])
        self.assertEqual(recordings.build(self.index,other,self.encoder,"test")["encoded"],0)

    def test_interrupted_refresh_preserves_previous_snapshot(self):
        before=self.index.read_bytes()
        self.encoder.document.side_effect=RuntimeError("stop")
        with self.assertRaises(RuntimeError):
            recordings.build(self.index,[Segment("changed",0,1,2,"new")],self.encoder,"test")
        self.assertEqual(before,self.index.read_bytes())
        with self.assertRaises(ValueError):
            recordings.save(self.index,self.items,np.zeros_like(self.vectors),"test")
        self.assertEqual(before,self.index.read_bytes())

    def test_revision_vector_and_time_tampering(self):
        with self.assertRaises(ValueError):
            recordings.load(self.index,"other")
        with np.load(self.index,allow_pickle=False) as record:
            meta=json.loads(record["metadata"].tobytes())
            table=record["captions"]
        meta["windows"][0]["end"]-=.001
        np.savez(self.index,metadata=np.frombuffer(json.dumps(meta).encode(),np.uint8),captions=table)
        with self.assertRaises(ValueError):
            recordings.load(self.index,"test")
        meta["windows"][0]["end"]=20
        np.savez(self.index,metadata=np.frombuffer(json.dumps(meta).encode(),np.uint8),captions=table[::-1])
        with self.assertRaises(ValueError):
            recordings.load(self.index,"test")


if __name__=="__main__":
    unittest.main()
