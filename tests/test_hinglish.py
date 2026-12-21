"""Hindi typed in Latin letters should reach the same passages as Devanagari."""
import unittest

import numpy as np

from learning import hinglish as h

PASSAGES = [
    "भारत के राष्ट्रपति का चुनाव संसद और विधानसभाओं के सदस्य करते हैं।",
    "मंगलयान को 2013 में श्रीहरिकोटा से प्रक्षेपित किया गया था।",
    "सूचना का अधिकार अधिनियम 2005 में लागू हुआ और आवेदन शुल्क दस रुपये है।",
    "The president is elected by members of parliament.",
]


class Keys(unittest.TestCase):
    def test_both_scripts_share_a_key(self):
        for native, typed in [("राष्ट्रपति", "rashtrapati"), ("कलाम", "kalaam"), ("कलाम", "kalam"),
                              ("ज़िंदगी", "zindagi"), ("विज्ञान", "vigyan"), ("प्रेसिडेंट", "president"),
                              ("अधिकार", "adhikar"), ("क्या", "kya"), ("में", "mein")]:
            self.assertEqual(h.key(native), h.key(typed), (native, typed))

    def test_numbers_and_punctuation(self):
        self.assertEqual(h.words("वह 2013 में था। ०९ kya?"), ["वह", "2013", "में", "था", "09", "kya"])
        self.assertEqual(h.key("2013"), "2013")
        self.assertEqual(h.keys(""), [])

    def test_different_words_differ(self):
        self.assertNotEqual(h.key("राष्ट्रपति"), h.key("प्रधानमंत्री"))


class Search(unittest.TestCase):
    def setUp(self):
        self.index = h.KeyIndex(PASSAGES)

    def test_typed_question_finds_devanagari_passage(self):
        cases = [("bharat ke rashtrapati ka chunav kaun karta hai", 0),
                 ("mangalyan kab prakshepit kiya gaya tha", 1),
                 ("soochna ka adhikar adhiniyam ka shulk kitna hai", 2),
                 ("सूचना का अधिकार कब लागू हुआ", 2)]
        for question, expected in cases:
            self.assertEqual(int(np.argmax(self.index.scores(question))), expected, question)

    def test_no_shared_words_scores_zero(self):
        self.assertEqual(float(self.index.scores("xylophone quartz").max()), 0.0)

    def test_blend_prefers_best_spelling_and_adds_keys(self):
        dense = np.array([[0.2, 0.9, 0.1], [0.8, 0.1, 0.1]])
        keyed = np.array([0.0, 0.0, 4.0])
        out = h.blend(dense, keyed, 0.1)
        np.testing.assert_allclose(out, [0.8, 0.9, 0.2])
        np.testing.assert_allclose(h.blend(dense, np.zeros(3)), [0.8, 0.9, 0.1])


class Rewrite(unittest.TestCase):
    def test_rewrites_to_words_the_corpus_uses(self):
        lex = h.Lexicon.from_texts(PASSAGES * 2)
        out = h.words(lex.native("rashtrapati ka chunav 2013 xylophone"))
        self.assertEqual(out[0], "राष्ट्रपति")
        self.assertEqual(out[2], "चुनाव")
        self.assertEqual(out[3], "2013")
        self.assertEqual(out[4], "xylophone")  # unknown words stay as typed

    def test_devanagari_is_left_alone(self):
        lex = h.Lexicon.from_texts(PASSAGES * 2)
        self.assertEqual(lex.native("राष्ट्रपति का चुनाव"), "राष्ट्रपति का चुनाव")

    def test_english_words_stay_unless_a_corpus_word_sounds_the_same(self):
        lex = h.Lexicon.from_texts(["मृत्यु के बाद किस देश में थे", "डेट और दीन"] * 2)
        out = h.words(lex.native("death ke baad kiss country"))
        self.assertEqual(out[0], "death")    # English, and no corpus word sounds like it
        self.assertEqual(out[1], "के")
        self.assertEqual(out[3], "किस")      # an English spelling of a Hindi word is still Hindi
        self.assertEqual(out[4], "country")


if __name__ == "__main__":
    unittest.main()
