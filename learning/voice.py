"""Spoken explanations and answers. A clip is made once and kept under a name made from its words.

The prepared explanations of the short films ship as clips in media/voice, so they play with
no speech service connected. Anything else is made on request and kept beside the learner
database. A clip's name says nothing about who asked for it.
"""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

from .speech import Sarvam

PACK = Path(__file__).resolve().parents[1] / "media" / "voice"
NAME = re.compile(r"[a-f0-9]{64}")
LONGEST = 6000  # characters of one text offered for reading aloud
PIECE = 1200    # characters read in one clip


def spoken(language):
    """The voice for an answer's language. Hindi in Roman letters is read by the Hindi voice."""
    return "en" if language == "en" else "hi"


def name(text, lang):
    """Names a clip by its words, its language and the voice that reads it."""
    code, voice = Sarvam.VOICES[lang]
    return hashlib.sha256("\0".join((Sarvam.SAY, voice, code, text)).encode()).hexdigest()


def narration(title, steps):
    """An explanation as it is read aloud: its title, then each step as a sentence."""
    lines = [title.strip(), *(s.strip() for s in steps)]
    return " ".join(line if line[-1:] in ".!?।" else line + "." for line in lines if line)


def pieces(text, limit=PIECE):
    """The text as stretches a voice reads one at a time, each cut at the end of a sentence.

    A long answer is read piece by piece, so the first one plays while the next is made, and a
    piece whose formulas were put into words still fits one request.
    """
    out, held = [], ""
    for line in (line.strip() for line in text.splitlines()):
        for sentence in re.split(r"(?<=[.!?।:;])\s+", line):
            while len(sentence) > limit:
                # A sentence longer than a piece is cut at a space.
                cut = sentence.rfind(" ", 0, limit)
                cut = cut if cut > limit // 2 else limit
                if held:
                    out.append(held)
                    held = ""
                out.append(sentence[:cut].strip())
                sentence = sentence[cut:].strip()
            if not sentence:
                continue
            if held and len(held) + 1 + len(sentence) > limit:
                out.append(held)
                held = ""
            held = f"{held} {sentence}" if held else sentence
    return out + [held] if held else out


def find(key, cache):
    """The clip's file, from the shipped pack or from this server's own, or None."""
    if type(key) is not str or not NAME.fullmatch(key):
        return None
    return next((p for p in (PACK / (key + ".mp3"), Path(cache) / (key + ".mp3")) if p.is_file()), None)


def ready(text, lang, cache):
    """The clip's name if it already exists."""
    key = name(text, lang)
    return key if find(key, cache) else None


def clip(engine, text, lang, cache, key=None):
    """The clip's name, made now if it does not exist. Raises the engine's own error.

    key names the clip by other words than the ones read: the words on the page, when a
    formula in them had to be put into speech first.
    """
    key = key or name(text, lang)
    if find(key, cache):
        return key
    sound = engine.say(text, lang)
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=cache, suffix=".part")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(sound)
        os.replace(temp, cache / (key + ".mp3"))
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return key
