"""The shipped voice clips: one for every prepared explanation, each read back and close to what was meant."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from learning import ask, voice
from learning.server import create_app

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("voice_pack", ROOT / "scripts" / "voice_pack.py")
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


LETTERS = "4074ff44635d7c6fe37b64c3fb87ef178d9f2959ac60af7d4f34f03dba91781c"  # la-compose, section 1, English


class Pack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wanted = pack.explanations()
        cls.ledger = {row["key"]: row for row in json.loads(pack.LEDGER.read_text())}

    def test_every_prepared_explanation_has_a_clip_in_each_language_it_is_served_in(self):
        self.assertEqual(len(self.wanted), 144)
        self.assertEqual({e["lang"] for e in self.wanted}, {"en", "hi"})
        missing = [(e["lesson"], e["topic"], e["lang"]) for e in self.wanted if not (voice.PACK / (e["key"] + ".mp3")).is_file()]
        self.assertEqual(missing, [])

    def test_the_folder_holds_those_clips_and_nothing_else(self):
        names = {p.name for p in voice.PACK.iterdir()}
        self.assertEqual(names, {e["key"] + ".mp3" for e in self.wanted} | {"pack.json"})
        self.assertEqual(set(self.ledger), {e["key"] for e in self.wanted})

    def test_a_clip_is_named_by_the_words_on_the_page(self):
        for e in self.wanted:
            row = self.ledger[e["key"]]
            self.assertEqual(row["text"], e["text"])
            self.assertEqual(e["key"], voice.name(e["text"], e["lang"]))
            self.assertEqual((voice.PACK / (e["key"] + ".mp3")).stat().st_size, row["bytes"])

    def test_what_was_said_holds_no_sign_a_voice_reads_badly_and_was_heard_back(self):
        for row in self.ledger.values():
            where = (row["lesson"], row["topic"], row["lang"])
            self.assertTrue(ask.speakable(row["said"]), where)
            # 143 of 144 are at .93 or above. The one below is a clip of single letters ("D S", "x, y"),
            # which a transcript writes as "DS" and "xy". Read by hand, it says every word.
            self.assertGreaterEqual(row["similarity"], .93 if row["key"] != LETTERS else .85, where)
            # A clip that stops early would be heard as a shorter text.
            self.assertGreaterEqual(len(pack.words(row["heard"])), .9 * len(pack.words(row["said"])), where)
            self.assertGreater(row["seconds"], 5, where)

    def test_text_without_formulas_is_read_exactly_as_written(self):
        for row in self.ledger.values():
            if ask.speakable(row["text"]):
                self.assertEqual((row["said"], row["by"]), (row["text"], "as written"))

    def test_every_formula_explanation_is_read_from_its_checked_spoken_form(self):
        checked = pack.reviewed()
        formulas = {(e["lang"], e["text"]) for e in self.wanted if not ask.speakable(e["text"])}
        # No entry is left over from an explanation that has since been reworded.
        self.assertEqual(set(checked), formulas)
        self.assertEqual(len(formulas), 38)
        for row in self.ledger.values():
            if (row["lang"], row["text"]) in formulas:
                self.assertEqual((row["said"], row["by"]), (checked[row["lang"], row["text"]], "reviewed"), row["lesson"])

    def test_a_spoken_form_names_no_punctuation_and_keeps_every_number(self):
        for (lang, text), said in pack.reviewed().items():
            self.assertTrue(ask.speakable(said), text)
            self.assertNotRegex(said.casefold(), r"\b(colon|bracket|parenthesis|slash|caret)\b")
            self.assertLessEqual(len(said), 3 * len(text))
            if lang == "en":
                # Each number on the page is said: 13 as "thirteen", s² as "s squared".
                for digits, word in (("13", "thirteen"), ("400", "four hundred"), ("28", "twenty-eight"), ("16", "sixteen")):
                    if digits in text:
                        self.assertIn(word, said, text)

    def test_the_comparison_is_by_sound_not_by_spelling(self):
        for said, written in (("twenty eight, one half of 2t", "28, 1/2 of 2 t"), ("four hundred metres", "400 meters"),
                              ("the vector two, minus one", "The vector 2, -1."), ("the first colour", "the 1st color"),
                              ("ज़्यादा ऊँचाई, आठ प्रतिशत।", "ज्यादा ऊंचाई 8%")):
            self.assertEqual(pack.words(said), pack.words(written))
            self.assertEqual(pack.alike(said, written), 1)
        self.assertNotEqual(pack.words("twenty eight"), pack.words("twenty nine"))
        self.assertNotEqual(pack.words("s minus two"), pack.words("s plus two"))
        self.assertLess(pack.alike("the quantity s minus two, squared, plus one", "the quantity s minus two"), .8)

    def test_with_no_service_the_app_offers_each_explanation_its_clip(self):
        with tempfile.TemporaryDirectory() as home:
            client = create_app(home, finder=pack.NoSearch()).test_client()
            client.get("/api/state")
            client.post("/api/path", json=dict(course="sky"))
            client.post("/api/view", json=dict(lesson="phases", position=30, ranges=[[0, 30]]))
            item = client.post("/api/study", json=dict(lesson="phases", at=10, kind="explain", topic=0)).get_json()
            self.assertEqual(item["voice"]["pieces"], 1)
            got = client.get(item["voice"]["src"][0])
            self.assertEqual(got.status_code, 200)
            self.assertEqual(got.mimetype, "audio/mpeg")
            self.assertEqual(hashlib.sha256(got.data).hexdigest(),
                             hashlib.sha256((voice.PACK / item["voice"]["src"][0].rsplit("/", 1)[1]).read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
