"""Behind the door: the cloud answer (Google Gemini). Only ever receives the released text.

The key is read from the environment / .env only (GEMINI_API_KEY), never logged, never returned.
Without a key: visible fallback "cloud not configured" — no faked answer.
"""
from __future__ import annotations

import json
import os
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

NICHT_KONFIGURIERT = "cloud not configured"
ANWEISUNG = ("Answer the question briefly and factually. Tokens in double brackets such as ⟦NAME_1⟧ are "
             "placeholders for withheld personal details: keep them exactly as written, never guess them.")


@dataclass
class CloudAnswer:
    text: str
    configured: bool
    ok: bool
    source: str
    error: str = ""
    # Did the released (masked) text leave the box? "nein" / "ja" / "vielleicht" (timeout, broken link:
    # the request may or may not have reached the cloud). Only ever describes the masked text.
    verlassen: str = "nein"


# Connection failures that happen before the request body is written: nothing left the box.
_VOR_DEM_SENDEN = (socket.gaierror, ConnectionRefusedError, ssl.SSLError)


def _text_aus(data) -> str:
    """Tolerant extraction: Interactions API (outputs[].text) or generateContent (candidates[].content.parts[])."""
    if isinstance(data, dict):
        for k in ("output_text", "text"):
            if isinstance(data.get(k), str):
                return data[k]
        if isinstance(data.get("outputs"), list):
            return "".join(o.get("text", "") for o in data["outputs"] if isinstance(o, dict))
        if isinstance(data.get("candidates"), list) and data["candidates"]:
            parts = data["candidates"][0].get("content", {}).get("parts", [])
            return "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    return ""


class GeminiCloud:
    def __init__(self, key: str | None = None, model: str | None = None, url: str | None = None,
                 timeout: float = 40.0):
        self._key = key if key is not None else os.environ.get("GEMINI_API_KEY", "")
        self.model = model or os.environ.get("GEMINI_MODELL") or "gemini-3.8-flash"
        # Default: generateContent (measured 28.11.: works with our key). The Interactions API
        # (".../v1beta/interactions") is still supported via GEMINI_URL; it answered 403/404 on 28.11.
        self.url = url or os.environ.get("GEMINI_URL") or \
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self._key)

    def ask(self, released_text: str) -> CloudAnswer:
        src = f"gemini:{self.model}"
        if not self.configured:
            return CloudAnswer("", False, False, src, NICHT_KONFIGURIERT)
        if not released_text.strip():
            return CloudAnswer("", True, False, src, "nothing released")
        if "interactions" in self.url:
            body = {"model": self.model, "input": f"{ANWEISUNG}\n\n{released_text}"}
        else:
            body = {"systemInstruction": {"parts": [{"text": ANWEISUNG}]},
                    "contents": [{"role": "user", "parts": [{"text": released_text}]}]}
        req = urllib.request.Request(self.url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "x-goog-api-key": self._key,
                                              "Api-Revision": "2026-05-20"})
        try:
            antwort = urllib.request.urlopen(req, timeout=self.timeout)
        except urllib.error.HTTPError as e:     # the cloud answered with an error: the text reached it
            try:
                msg = str(json.loads(e.read().decode()).get("error", {}).get("message", ""))
            except Exception:
                msg = ""
            msg = (msg.replace(self._key, "***") if self._key else msg)[:160]     # redact first, then cut
            return CloudAnswer("", True, False, src, f"HTTP {e.code} {msg}".strip(), "ja")
        except urllib.error.URLError as e:
            grund = e.reason if isinstance(e.reason, BaseException) else None
            weg = "nein" if isinstance(grund, _VOR_DEM_SENDEN) else "vielleicht"
            return CloudAnswer("", True, False, src, type(grund or e).__name__, weg)
        except ValueError as e:                  # malformed URL: refused before any connection
            return CloudAnswer("", True, False, src, type(e).__name__, "nein")
        except OSError as e:                     # timeout or reset while sending / waiting: open
            return CloudAnswer("", True, False, src, type(e).__name__, "vielleicht")
        try:                                     # a response arrived: the text reached the cloud
            with antwort as r:
                data = json.loads(r.read().decode())
        except (OSError, ValueError) as e:
            return CloudAnswer("", True, False, src, type(e).__name__, "ja")
        text = _text_aus(data)
        return CloudAnswer(text, True, bool(text), src, "" if text else "empty answer", "ja")
