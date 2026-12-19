"""Small synthetic cases, no weights or network required."""
import io
import json
from math import ceil
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from evals.moments import generate, smoke
from learning import moments
from scripts import describe_moment as writer


class Grids(unittest.TestCase):
    def test_budget_rounds_each_video(self):
        self.assertEqual(moments.stride_for([36,37],maximum=2),42)
        self.assertEqual(moments.stride_for([36,37],maximum=3),36)
        for n in (1,10,999,2_000_000):
            durations = [n,n+11,n+93]
            stride = moments.stride_for(durations,maximum=12)
            self.assertEqual(stride%6,0)
            self.assertLessEqual(sum(ceil(d/stride) for d in durations),12)
            if stride>36:
                self.assertGreater(sum(ceil(d/(stride-6)) for d in durations),12)
        with self.assertRaises(ValueError):
            moments.stride_for([12,12,12],maximum=2)

    def test_cutoff_cues_and_slots(self):
        cues = [dict(start=0,end=42,text="included"),dict(start=18,end=42.001,text="later"),
                dict(start=29,end=78,text="neither"),dict(start=30,end=78,text="second")]
        e = moments.grid("a",95,cues,10)
        self.assertEqual(e[0].text,"included")
        self.assertEqual(e[0].slots,(0,2))
        self.assertEqual(e[1].cues,(3,))
        self.assertEqual(e[1].slots,(4,6))
        self.assertFalse(e[2].text)
        self.assertEqual(e[-1].interval.end,95)

    def test_silence_and_short_tail_kept(self):
        cells = moments.grid("a",72.3,[],10)
        self.assertEqual(len(cells),3)
        self.assertEqual(cells[-1].slots,(7,))
        self.assertEqual(cells[0].excerpt,"")
        self.assertEqual(len(moments.grid("a",.2,[],5)),1)

    def test_bounds_many_durations(self):
        for s in (1,2,5,10,15,60):
            for d in (1,4,10,35,36.2,60,72,87,313.1):
                for e in moments.grid("a",d,[],s):
                    self.assertLessEqual(len(e.slots),2)
                    self.assertEqual(tuple(sorted(set(e.slots))),e.slots)
                    for i in e.slots:
                        self.assertGreaterEqual(i*s,e.interval.start)
                        self.assertLessEqual(min((i+1)*s,d),e.interval.end)

    def test_clipped_fragment_contiguous(self):
        cues = [dict(start=i,end=i+1,text=str(i)) for i in range(85)]
        for e in moments.grid("a",85,cues,5):
            self.assertEqual(tuple(map(int,e.excerpt.split())),e.excerpt_cues)
            self.assertEqual(len(e.excerpt_cues),min(len(e.cues),28))
            self.assertEqual(list(e.excerpt_cues),list(range(min(e.excerpt_cues),max(e.excerpt_cues)+1)))
        long = moments.grid("a",40,[dict(start=0,end=22,text=("a"*25+" ")*40)],10)
        self.assertLessEqual(len(long[0].excerpt),300)
        self.assertGreater(len(long[0].text),300)

    def test_reject_bad_sources(self):
        bad = [dict(start=1,end=10,text=""),dict(start=True,end=4,text="bug"),
               dict(start=-1,end=2,text="bug"),dict(start=10,end=11,text="bug")]
        for cue in bad:
            with self.assertRaises(ValueError):
                moments.grid("a",10,[cue],10)
        for d in (float("nan"),-1,None,True,0):
            with self.assertRaises(ValueError):
                moments.grid("a",d,[],10)


class Transport(unittest.TestCase):
    def picture(self, w=320):
        fp = io.BytesIO()
        Image.new("RGB",(w,180)).save(fp,format="PNG")
        return fp.getvalue()

    def test_packet(self):
        body = json.loads(writer.make_request("excerpt",[self.picture()]*2))
        self.assertEqual(body["model"],"gpt-6-luna")
        self.assertEqual(body["max_output_tokens"],480)
        self.assertFalse(body["store"])
        self.assertNotIn("tools",body)
        self.assertEqual(len(body["input"][0]["content"]),3)
        for text, images in [("",[]),("w "*29,[]),("a"*301,[]),
                             ("x",[b"x"]),("x",[self.picture(481)]),("",[self.picture()]*3)]:
            with self.assertRaises(ValueError):
                writer.make_request(text,images)

    def test_invalid_note_and_mismatch(self):
        self.assertEqual(writer.clean({"idea":"a","scene":"https://bad"})["scene"],"")
        with self.assertRaises(ValueError):
            writer.clean({"idea":"a","scene":"b","label":1})
        with patch.object(writer,"build_opener") as opener:
            opener.return_value.open.return_value = io.BytesIO(b'{"model":"other"}')
            value, meta = writer.send(b"{}","unused")
            self.assertIsNone(value)
            self.assertEqual(meta["status"],"mismatch")
            opener.return_value.open.assert_called_once()

    def test_interruption_debits_budget(self):
        start = json.dumps(dict(event="start",id="a",request="xx"))
        with patch.object(generate,"pilot_price",return_value=0):
            self.assertEqual(generate.budget(*generate.parse([start], {"a"})),.002)
        with self.assertRaises(ValueError):
            generate.parse([start,start],{"a"})
        with self.assertRaises(ValueError):
            generate.parse([start],{"b"})

    def test_stops(self):
        def stops(*values):
            return generate.stop({i:dict(meta={"status":v}) for i,v in enumerate(values)})
        self.assertTrue(stops("transport","http_503","ok"))
        self.assertFalse(stops("transport","ok","transport"))
        self.assertTrue(stops("http_403"))
        self.assertTrue(stops("mismatch"))
        self.assertAlmostEqual(smoke.price({"input_tokens":467,"output_tokens":75}),.0000842)

    def test_no_retry_or_double_charge(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            smoke.put(path/"lock", {"effort":"none"})
            jobs = {"a":True,"b":True}
            with (patch.object(generate,"LOCK",path/"lock"),patch.object(generate,"LEDGER",path/"log"),
                  patch.object(generate,"PRIVATE",path/"notes"),
                  patch.object(generate,"request_for",return_value=b"local"),
                  patch.object(generate.provider,"credential",return_value="ignored"),
                  patch.object(writer,"send",return_value=(None,{"status":"transport","milliseconds":1})) as send):
                generate.run({},jobs,{"effort":"none"})
                generate.run({},jobs,{"effort":"none"})
                self.assertEqual(send.call_count,2)
                self.assertEqual(len((path/"log").read_text().splitlines()),4)
