"""Match Hindi typed in Latin letters against Devanagari text. Pure Python, no model.

Three tools share one idea: reduce a word in either script to the same consonant key.
`key` gives that key. `KeyIndex` is a keyword index over those keys, so "rashtrapati"
finds a passage that says the same word in Devanagari. `Lexicon` turns a typed word back
into the Devanagari word a corpus actually contains, for an ordinary text encoder.
"""
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

VIRAMA, NUKTA = chr(0x94d), chr(0x93c)
CONSONANTS = {
    "क": "k", "ख": "k", "ग": "g", "घ": "g", "ङ": "n", "च": "c", "छ": "c", "ज": "j", "झ": "j",
    "ञ": "n", "ट": "t", "ठ": "t", "ड": "d", "ढ": "d", "ण": "n", "त": "t", "थ": "t", "द": "d",
    "ध": "d", "न": "n", "प": "p", "फ": "f", "ब": "b", "भ": "b", "म": "m", "य": "y", "र": "r",
    "ल": "l", "व": "v", "श": "s", "ष": "s", "स": "s", "ह": "h", "ळ": "l",
    "क़": "k", "ख़": "k", "ग़": "g", "ज़": "j", "ड़": "r", "ढ़": "r", "फ़": "f", "य़": "y",
}
NUKTA_FORMS = {"ड": "r", "ढ": "r", "ज": "j", "फ": "f", "क": "k", "ख": "k", "ग": "g"}
MATRAS = {"ा": "A", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "e",
          "ो": "o", "ौ": "o", "ॉ": "o", "ॅ": "e", "ॊ": "o", "ॆ": "e"}
VOWELS = {"अ": "a", "आ": "A", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e",
          "ऐ": "e", "ओ": "o", "औ": "o", "ऑ": "o", "ऍ": "e"}
DIGITS = {chr(0x966 + i): str(i) for i in range(10)}
WORD = re.compile("[\\u0900-\\u0963\\u0970-\\u097f]+|[a-z]+|[0-9]+")
DEVANAGARI = re.compile("[\\u0900-\\u0963\\u0970-\\u097f]")


def words(text):
    text = "".join(DIGITS.get(c, c) for c in text.lower())
    return WORD.findall(text)


def spell(word, nasal=True):
    """Rough Latin spelling of a Devanagari word, vowels reduced to five classes.
    "A" marks a long a. `nasal` writes the nasal dot as n, as many typists do."""
    word = word.replace("ज्ञ", "ग्य")
    out, n = [], len(word)
    for i, c in enumerate(word):
        nxt = word[i + 1] if i + 1 < n else ""
        if c in CONSONANTS:
            out.append(NUKTA_FORMS.get(c, CONSONANTS[c]) if nxt == NUKTA else CONSONANTS[c])
            after = word[i + 2] if nxt == NUKTA and i + 2 < n else nxt
            last = i + (2 if nxt == NUKTA else 1) >= n
            if not last and after not in MATRAS and after != VIRAMA:
                out.append("a")
        elif c in MATRAS:
            out.append(MATRAS[c])
        elif c in VOWELS:
            out.append(VOWELS[c])
        elif nasal and c in (chr(0x901), chr(0x902)):
            out.append("n")
    return "".join(out)


LATIN = [("chh", "c"), ("ch", "c"), ("sh", "s"), ("kh", "k"), ("gh", "g"), ("th", "t"), ("dh", "d"),
         ("bh", "b"), ("ph", "f"), ("jh", "j"), ("ck", "k"), ("q", "k"), ("x", "ks"), ("z", "j"),
         ("w", "v")]
SOUNDS = [("aa", "A"), ("ee", "i"), ("ii", "i"), ("oo", "u"), ("uu", "u"), ("ai", "e"), ("ei", "e"),
          ("ay", "e"), ("ey", "e"), ("au", "o"), ("ou", "o")]


def latin(word):
    """The same reduced spelling for a word typed in Latin letters."""
    w = re.sub(r"c(?=[eiy])", "s", word)
    for a, b in LATIN:
        w = w.replace(a, b)
    w = w.replace("c", "k") if "c" in word and "ch" not in word else w
    for a, b in SOUNDS:
        w = w.replace(a, b)
    w = re.sub(r"(?<=[^aeiouA])y$", "i", w)
    return re.sub(r"(.)\1+", r"\1", w)


def skeleton(reduced):
    return re.sub(r"[aeiouA]", "", reduced)


def key(word):
    """Consonant key shared by both scripts. Numbers stay as they are."""
    if word.isdigit():
        return word
    reduced = spell(word) if DEVANAGARI.search(word) else latin(word)
    return skeleton(reduced) or reduced[:1]


def keys(text):
    return [key(w) for w in words(text)]


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def cost(typed, form):
    """How far a typed spelling is from a corpus word. Long and short a are close,
    and an unstressed a is often left out."""
    loose = distance(typed.replace("A", "a"), form.replace("A", "a")) + 0.4
    bare = distance(typed.replace("A", "a").replace("a", ""), form.replace("A", "a").replace("a", "")) + 0.8
    return min(distance(typed, form), loose, bare)


_ENGLISH = None


def english():
    """Common English words, for telling "river" from typed Hindi."""
    global _ENGLISH
    if _ENGLISH is None:
        lines = Path(__file__).with_name("english.txt").read_text().splitlines()
        _ENGLISH = frozenset(w for w in lines if w and not w.startswith("#"))
    return _ENGLISH


class Lexicon:
    """Devanagari words seen in a corpus, looked up by consonant key."""

    def __init__(self, counts, minimum=2):
        self.by_key = defaultdict(list)
        for word, n in counts.items():
            if n >= minimum and DEVANAGARI.search(word):
                for reduced in {spell(word), spell(word, False)}:
                    self.by_key[skeleton(reduced) or reduced[:1]].append((word, reduced, math.log(n + 1)))

    @classmethod
    def from_texts(cls, texts, minimum=2):
        counts = Counter()
        for t in texts:
            counts.update(w for w in words(t) if DEVANAGARI.search(w))
        return cls(counts, minimum)

    def candidates(self, word, top=3, weight=0.12):
        reduced = latin(word)
        scored = []
        for native, form, logn in self.by_key.get(skeleton(reduced) or reduced[:1], ()):
            scored.append((cost(reduced, form) - weight * logn, native))
        out = []
        for _, w in sorted(scored):
            if w not in out:
                out.append(w)
        return out[:top]

    def sounds_exact(self, word):
        reduced = latin(word)
        return any(cost(reduced, form) == 0 for _, form, _ in self.by_key.get(skeleton(reduced) or reduced[:1], ()))

    def native(self, text, weight=0.12):
        """Rewrite typed Hindi in Devanagari. Unknown words stay as typed, and so does a common
        English word ("death", "river") unless a corpus word sounds exactly like it ("the", "kiss")."""
        out = []
        for w in words(text):
            if w.isdigit() or DEVANAGARI.search(w) or (w in english() and not self.sounds_exact(w)):
                out.append(w)
                continue
            best = self.candidates(w, 1, weight)
            out.append(best[0] if best else w)
        return " ".join(out)


class BM25:
    """Okapi BM25 over lists of terms. Default settings follow Pyserini."""

    def __init__(self, docs, k1=0.9, b=0.4):
        import numpy as np
        self.np, self.k1, self.b, self.n = np, k1, b, len(docs)
        self.len = np.array([len(d) for d in docs], np.float32)
        self.avg = float(self.len.mean()) or 1.0
        post = defaultdict(list)
        for i, d in enumerate(docs):
            for t, f in Counter(d).items():
                post[t].append((i, f))
        self.post = {t: (np.array([i for i, _ in p], np.int32), np.array([f for _, f in p], np.float32))
                     for t, p in post.items()}

    def scores(self, terms):
        s = self.np.zeros(self.n, self.np.float32)
        for t in set(terms):
            if t not in self.post:
                continue
            idx, f = self.post[t]
            idf = math.log(1 + (self.n - len(idx) + 0.5) / (len(idx) + 0.5))
            s[idx] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[idx] / self.avg))
        return s


def pairs(terms):
    return [a + "_" + b for a, b in zip(terms, terms[1:])]


class KeyIndex:
    """Keyword search that ignores script. Words score by key, adjacent word pairs add a little."""

    def __init__(self, texts, pair=0.25):
        rows = [keys(t) for t in texts]
        self.single, self.double, self.pair = BM25(rows), BM25([pairs(r) for r in rows]), pair

    def scores(self, query):
        terms = keys(query)
        return self.single.scores(terms) + self.pair * self.double.scores(pairs(terms))


def blend(dense, keyed, weight=0.1):
    """Final passage scores for one question.

    `dense` holds one row of encoder similarities per spelling of the question (as typed,
    and rewritten in Devanagari when it was typed in Latin letters). The best spelling wins
    for each passage, then the script-blind keyword score, scaled to 0..1, adds a little.
    """
    import numpy as np
    best = np.max(np.atleast_2d(dense), axis=0)
    top = float(np.max(keyed)) if len(keyed) else 0.0
    return best + (weight * keyed / top if top > 0 else 0.0)
