"""The only model transport. Keep keys, attempts and user data off the client."""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

MODEL = "gpt-6-luna"


class ModelError(Exception):
    """Safe to log. Never carries prompts, upstream error bodies or headers."""


class _Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def credential(*, opencode=False):
    key = os.environ.get("OPENAI_API_KEY")
    if not key and opencode:
        try:
            data = json.loads((Path.home()/".local/share/opencode/auth.json").read_text())
            key = data["openai"]["key"]
        except (OSError, KeyError, ValueError, TypeError):
            key = None
    if key and key.startswith("sk-") and not any(c.isspace() for c in key):
        return key
    raise ModelError("No usable OpenAI credential")


class Luna:
    """Explicit finite allowance per process. No retries on billable operations."""

    def __init__(self, key, *, limit, timeout=25):
        self._key, self._left, self.timeout = key, limit, timeout
        self._lock = threading.Lock()

    def request(self, instruction, payload, schema, *, tokens=650, name="study"):
        with self._lock:
            if self._left <= 0:
                raise ModelError("Call limit reached")
            self._left -= 1
        body = {
            "model": MODEL, "store": False, "reasoning": {"effort": "low"},
            "instructions": instruction, "input": json.dumps(payload, ensure_ascii=False),
            "max_output_tokens": tokens,
            "text": {"format": {"type": "json_schema", "name": name,
                                "strict": True, "schema": schema}},
        }
        encoded = json.dumps(body).encode()
        if len(encoded) > 20000:
            raise ModelError("Request too large")
        start = time.monotonic()
        req = Request("https://api.openai.com/v1/responses", data=encoded,
                      headers={"Content-Type": "application/json", "Authorization": "Bearer " + self._key})
        try:
            with build_opener(_Direct).open(req, timeout=self.timeout) as r:
                data = json.loads(r.read(256000))
            if data.get("status") != "completed":
                raise ModelError("Incomplete response")
            if not data["model"].startswith(MODEL):
                raise ModelError("Unexpected model")
            contents = [c for item in data["output"] if item.get("type") == "message"
                        for c in item["content"]]
            if len(contents) != 1 or contents[0]["type"] != "output_text":
                raise ModelError("Model declined or returned no text")
            result = json.loads(contents[0]["text"])
            if not isinstance(result, dict):
                raise ModelError("Invalid object")
            meta = {"model": data["model"], "response_id": data["id"],
                    "elapsed_ms": round((time.monotonic()-start)*1000),
                    "input_tokens": data["usage"]["input_tokens"],
                    "output_tokens": data["usage"]["output_tokens"]}
            return result, meta
        except HTTPError as error:
            raise ModelError(f"Response HTTP {error.code}") from None
        except (URLError, OSError, TimeoutError, ValueError, KeyError, TypeError, AttributeError):
            raise ModelError("Unavailable or malformed response") from None
