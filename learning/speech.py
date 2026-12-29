"""The chat and speech service behind Ask and the voice: one key, one host, finite allowances.

Kept apart from the practice model's transport, which is fixed by saved experiments.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
import threading
import time
from urllib import parse
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .provider import ModelError


class ServiceError(ModelError):
    """Safe to log, like every ModelError: no prompt, no upstream error body, no header.

    reason names what went wrong for the caller's own wording: "limit" when this server's
    allowance is used up, "busy" when the service asks to slow down, otherwise "down".
    """

    def __init__(self, text, reason="down"):
        super().__init__(text)
        self.reason = reason


class _Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def credential():
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if 16 <= len(key) <= 200 and key.isascii() and key.isprintable() and not any(c.isspace() for c in key):
        return key
    raise ServiceError("No usable speech and chat credential")


class Sarvam:
    """Chat with pictures, speech to text and text to speech, on one key.

    Each kind of call has its own finite allowance for this process. Nothing is retried: a
    failed call is reported and the learner decides whether to ask again. No redirect is
    followed and no proxy is used, so the key goes to one host only.
    """

    HOST = "https://api.sarvam.ai"
    CHAT, HEAR, SAY = "gemma4", "saaras:v4", "bulbul:v4-flash"
    VOICES = {"en": ("en-IN", "simran_en_narration"), "hi": ("hi-IN", "roopa_hi_narration")}
    HEAR_PRICE = 0.49  # rupees for a minute of speech put into words: sarvam.ai/api-pricing, read 29 Dec 2026
    REPLY = 2_000_000  # bytes read from one reply: a spoken answer is the largest
    SENT = 1_500_000   # bytes in one request: a question with a picture is the largest

    def __init__(self, key, *, questions=300, clips=300, characters=60_000, timeout=20, host=None):
        self._key, self.timeout = key, timeout
        self._left = dict(chat=questions, hear=clips, say=characters)
        self._lock = threading.Lock()
        self._host = self._checked(host or os.environ.get("ORBIT_SARVAM_API", "").strip() or self.HOST)
        self._opener = build_opener(_Direct, ProxyHandler({}))

    @staticmethod
    def _checked(url):
        """An override must be https, or plain http on this machine for a test."""
        try:
            parts = parse.urlsplit(url.rstrip("/"))
            fine = (parts.scheme == "https" or parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost")) \
                and parts.hostname and not (parts.query or parts.fragment or parts.username or parts.password
                                            or parts.path.strip("/")) and parts.port != 0
        except ValueError:
            fine = False
        if not fine:
            raise ServiceError("Unusable service address")
        return url.rstrip("/")

    def left(self):
        with self._lock:
            return dict(self._left)

    def _spend(self, kind, amount=1):
        with self._lock:
            if self._left[kind] < amount:
                raise ServiceError("Call limit reached", "limit")
            self._left[kind] -= amount

    def _post(self, path, data, kind):
        if len(data) > self.SENT:
            raise ServiceError("Request too large")
        req = Request(self._host + path, data=data, method="POST",
                      headers={"Content-Type": kind, "Accept": "application/json", "api-subscription-key": self._key})
        end = time.monotonic() + self.timeout
        try:
            with self._opener.open(req, timeout=self.timeout) as r:
                body = b""
                while len(body) <= self.REPLY:
                    # The socket timeout covers one read. This covers a reply sent a few bytes at a time.
                    if time.monotonic() > end:
                        raise TimeoutError
                    chunk = r.read1(65536)
                    if not chunk:
                        break
                    body += chunk
            if len(body) > self.REPLY:
                raise ValueError
            reply = json.loads(body)
            if not isinstance(reply, dict):
                raise ValueError
            return reply
        except HTTPError as error:
            raise ServiceError(f"Service HTTP {error.code}", "busy" if error.code == 429 else "down") from None
        except (URLError, OSError, TimeoutError, ValueError):
            raise ServiceError("Unavailable or malformed response") from None

    def chat(self, instruction, content, schema, *, tokens=700, name="answer", earlier=()):
        """One structured answer. content is the learner's turn: text, or text and one picture.

        earlier holds (question, answer) pairs from this conversation, oldest first.
        Returns (object, receipt). The receipt holds counts and timings, never words.
        """
        self._spend("chat")
        turns = [{"role": "system", "content": instruction}]
        for asked, answered in earlier:
            turns += [{"role": "user", "content": asked}, {"role": "assistant", "content": answered}]
        body = {"model": self.CHAT, "messages": turns + [{"role": "user", "content": content}],
                "temperature": 0.2, "max_tokens": tokens,
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": name, "strict": True, "schema": schema}}}
        start = time.monotonic()
        reply = self._post("/v2/chat/completions", json.dumps(body, ensure_ascii=False).encode(), "application/json")
        try:
            choice = reply["choices"][0]
            if choice["finish_reason"] != "stop" or not isinstance(choice["message"]["content"], str):
                raise ServiceError("Incomplete answer")
            result = json.loads(choice["message"]["content"])
            if not isinstance(result, dict):
                raise ValueError
            usage = reply.get("usage") or {}
            return result, {"model": str(reply.get("model", ""))[:60],
                            "elapsed_ms": round((time.monotonic() - start) * 1000),
                            "input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens")}
        except (KeyError, IndexError, TypeError, ValueError):
            raise ServiceError("Unavailable or malformed response") from None

    def hear(self, audio, kind):
        """(words, language) for a short recording. language is "hi", "en" or "" when unsure."""
        self._spend("hear")
        mark = secrets.token_hex(16)
        ending = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/wav": "wav",
                  "audio/mpeg": "mp3"}[kind]
        fields = "".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
                         for k, v in (("model", self.HEAR), ("mode", "transcribe"), ("language_code", "unknown")))
        data = (fields.encode() + f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="question.{ending}"\r\n'
                f"Content-Type: {kind}\r\n\r\n".encode() + audio + f"\r\n--{mark}--\r\n".encode())
        reply = self._post("/speech-to-text", data, f"multipart/form-data; boundary={mark}")
        words, code = reply.get("transcript"), reply.get("language_code")
        if not isinstance(words, str):
            raise ServiceError("Unavailable or malformed response")
        return words.strip(), {"hi-IN": "hi", "en-IN": "en"}.get(code, "")

    def say(self, text, lang):
        """MP3 bytes of the text read aloud, in the one tutor voice for that language."""
        if lang not in self.VOICES or not 0 < len(text) <= 2400:
            raise ServiceError("Text cannot be read aloud")
        self._spend("say", len(text))
        code, voice = self.VOICES[lang]
        body = {"text": text, "language_code": code, "model": self.SAY, "speaker": voice,
                "speech_sample_rate": 24000, "output_audio_codec": "mp3"}
        reply = self._post("/text-to-speech", json.dumps(body, ensure_ascii=False).encode(), "application/json")
        try:
            sound = base64.b64decode(reply["audios"][0], validate=True)
        except (KeyError, IndexError, TypeError, ValueError):
            raise ServiceError("Unavailable or malformed response") from None
        # An MP3 frame or an ID3 tag. Anything else is not played.
        if len(sound) < 400 or not (sound[:3] == b"ID3" or sound[0] == 0xFF and sound[1] & 0xE0 == 0xE0):
            raise ServiceError("Unavailable or malformed response")
        return sound
