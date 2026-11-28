"""Gradium realtime: streaming TTS and STT over WebSocket (server side only, the key never reaches a browser).

Docs (read 2026-11-28): docs.gradium.ai/api-reference/endpoint/tts-websocket.md, stt-websocket.md,
guides/websocket-lifecycle.md, guides/limits.md.
- TTS  wss://api.gradium.ai/api/speech/tts : setup -> ready -> text* -> end_of_stream; server sends
       {"type":"audio","audio":<base64>} ... {"type":"end_of_stream"}; errors {"type":"error","message","code"}.
- STT  wss://api.gradium.ai/api/speech/asr : setup -> ready -> audio* -> end_of_stream; server sends
       text / end_text / step (vad) / flushed / end_of_stream / error.
Auth header x-api-key. Free plan: 2 TTS / 3 STT sessions at once, 1500 characters per TTS session.
GRADIUM_WS_BASE overrides the host (tests point it at a local fake counterpart).
GRADIUM_MODUS / BBH_MODUS (app/bausteine/_basis.py): only 'echt' opens a socket; 'attrappe' (also the default when
unset) refuses with LiveFehler("attrappe") before the key is read.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import AsyncIterator, Iterable

import websockets

from . import _basis  # loads .env into the environment (never prints it); modus() = attrappe | echt

# websockets logs every handshake header (x-api-key!) and every frame (transcripts) on DEBUG. LOG_LEVEL=DEBUG on
# the root must never put the key or what was said into the log: this logger stays at INFO, whatever the root says.
logging.getLogger("websockets").setLevel(logging.INFO)

ECHT_WS = "wss://api.gradium.ai"
STIMME = "OdVrMS4WsmX5ypfS"          # Gareth, default until the cloned voice profile exists
TTS_RATE = 24000                     # we ask for pcm_24000: 16-bit LE mono
STT_RATE = 24000                     # input "pcm": 24 kHz 16-bit LE mono, 80 ms = 1920 samples
STT_CHUNK = 1920 * 2                 # bytes per 80 ms frame
GRENZE = 1500                        # characters per TTS session (free plan)
OFFEN_S = 10.0                       # connect / ready deadline
LESEFRIST_S = 15.0                   # deadline per message read from Gradium; GRADIUM_LESEFRIST_S overrides (tests)


class LiveFehler(Exception):
    """Visible error of the realtime step; never carries the key."""

    def __init__(self, code: str, text: str):
        super().__init__(f"{code}: {text}")
        self.code, self.text = code, text


def pruefe_modus(partner: str = "gradium") -> None:
    """House rule of the building blocks (_basis): attrappe means nothing leaves the box and real keys stay unread.
    Realtime has no local stand-in, so attrappe refuses visibly, before any key is read or socket opened."""
    try:
        m = _basis.modus(partner)
    except _basis.BausteinFehler as e:
        raise LiveFehler("modus", e.meldung[:200]) from None
    if m == "attrappe":
        raise LiveFehler("attrappe", f"{partner.upper()}_MODUS / BBH_MODUS is 'attrappe': {partner} realtime refused, "
                                     "nothing sent (set echt to use it)")


def _key() -> str:
    k = os.environ.get("GRADIUM_API_KEY", "").strip()
    if not k:
        raise LiveFehler("key-missing", "GRADIUM_API_KEY is not set")
    return k


def _url(pfad: str) -> str:
    return os.environ.get("GRADIUM_WS_BASE", ECHT_WS).rstrip("/") + pfad


def lesefrist() -> float:
    try:
        return max(0.05, float(os.environ.get("GRADIUM_LESEFRIST_S", "").strip() or LESEFRIST_S))
    except ValueError:
        return LESEFRIST_S


async def _lies_mit_frist(ws, was: str):
    """One message from Gradium, or LiveFehler('timeout'): a silent Gradium must not hold a session forever
    (websockets keepalive pings would keep such a connection alive)."""
    frist = lesefrist()
    try:
        return await asyncio.wait_for(ws.recv(), frist)
    except asyncio.TimeoutError:
        raise LiveFehler("timeout", f"no {was} message from Gradium for {frist:g} s") from None


def tempo_bonus() -> float | None:
    """GRADIUM_PADDING_BONUS from the environment, clamped to the documented -2.0 .. 4.0; unset/invalid -> None."""
    roh = os.environ.get("GRADIUM_PADDING_BONUS", "").strip()
    try:
        return max(-2.0, min(4.0, float(roh))) if roh else None
    except ValueError:
        return None


def stimme() -> str:
    return os.environ.get("GRADIUM_VOICE_ID", "").strip() or STIMME


async def _oeffne(pfad: str, setup: dict):
    pruefe_modus("gradium")
    key = _key()
    try:
        ws = await asyncio.wait_for(websockets.connect(_url(pfad), additional_headers={"x-api-key": key},
                                                       max_size=2 ** 22, open_timeout=OFFEN_S), OFFEN_S)
    except (OSError, asyncio.TimeoutError, websockets.WebSocketException) as e:
        raise LiveFehler("connect", type(e).__name__) from None
    try:
        await ws.send(json.dumps(setup))
        msg = json.loads(await asyncio.wait_for(ws.recv(), OFFEN_S))
    except (asyncio.TimeoutError, websockets.WebSocketException, ValueError) as e:
        await ws.close()
        raise LiveFehler("setup", _sauber(type(e).__name__, key)) from None
    if msg.get("type") == "error":
        await ws.close()
        raise LiveFehler(_sauber(str(msg.get("code", "error")), key)[:40], _sauber(str(msg.get("message", "")), key))
    if msg.get("type") != "ready":
        await ws.close()
        raise LiveFehler("setup", f"expected ready, got {str(msg.get('type'))[:40]}")
    return ws


async def _zu(ws) -> None:
    """Close the Gradium socket. Cancelled mid-handshake (the browser's task ends): drop the TCP connection,
    so no session is left open on Gradium's side (free plan: 2 TTS / 3 STT at once)."""
    try:
        await ws.close()
    except BaseException:
        t = getattr(ws, "transport", None)
        if t is not None:
            t.abort()
        raise


def _sauber(text: str, key: str) -> str:
    return text.replace(key, "***")[:200] if key else text[:200]


# ---------------------------------------------------------------- TTS

@dataclass
class TTSMessung:
    t_open_ms: float = 0.0
    t_first_audio_ms: float | None = None     # after the first text was sent
    bytes: int = 0
    chars: int = 0


async def tts(saetze: AsyncIterator[str] | Iterable[str], voice_id: str | None = None,
              fmt: str = "pcm_24000", messung: TTSMessung | None = None) -> AsyncIterator[bytes]:
    """Streams audio chunks for the sentences as they arrive. One session, at most GRENZE characters
    (the rest is cut at a word boundary and not spoken). Raises LiveFehler on any server error."""
    m = messung or TTSMessung()
    t0 = time.perf_counter()
    setup = {"type": "setup", "model_name": "default", "voice_id": voice_id or stimme(), "output_format": fmt}
    tempo = tempo_bonus()
    if tempo is not None:                   # docs voice-settings.md: json_config.padding_bonus, + slower / - faster
        setup["json_config"] = {"padding_bonus": tempo}
    ws = await _oeffne("/api/speech/tts", setup)
    m.t_open_ms = (time.perf_counter() - t0) * 1000
    t_text: list[float] = []

    async def sende():
        async def quelle():
            if hasattr(saetze, "__aiter__"):
                async for s in saetze:
                    yield s
            else:
                for s in saetze:
                    yield s
        rest = GRENZE
        async for s in quelle():
            s = " ".join(s.split())
            if not s or rest <= 0:
                continue
            if len(s) > rest:
                s = s[:rest].rsplit(" ", 1)[0] if " " in s[:rest] else s[:rest]
            rest -= len(s) + 1
            m.chars += len(s)
            if not t_text:
                t_text.append(time.perf_counter())
            await ws.send(json.dumps({"type": "text", "text": s}))
        await ws.send(json.dumps({"type": "end_of_stream"}))

    fehler: list[BaseException] = []

    async def sende_sicher():
        try:
            await sende()
        except asyncio.CancelledError:
            raise
        except BaseException as e:           # source or socket failed: close, so the reader ends too
            fehler.append(e)
            await ws.close()

    sender = asyncio.create_task(sende_sicher())
    ende = False
    try:
        while True:
            msg = json.loads(await _lies_mit_frist(ws, "voice"))
            typ = msg.get("type")
            if typ == "audio":
                chunk = base64.b64decode(msg.get("audio", ""))
                if m.t_first_audio_ms is None and t_text:
                    m.t_first_audio_ms = (time.perf_counter() - t_text[0]) * 1000
                m.bytes += len(chunk)
                yield chunk
            elif typ == "error":
                k = os.environ.get("GRADIUM_API_KEY", "").strip()
                raise LiveFehler(_sauber(str(msg.get("code", "error")), k)[:40], _sauber(str(msg.get("message", "")), k))
            elif typ == "end_of_stream":
                ende = True
                break
        if fehler:
            raise LiveFehler("send", type(fehler[0]).__name__)
        if not ende:
            raise LiveFehler("closed", "voice connection closed before the end")
    except websockets.ConnectionClosed:
        if fehler:
            raise LiveFehler("send", type(fehler[0]).__name__) from None
        raise LiveFehler("closed", "voice connection closed before the end") from None
    finally:
        sender.cancel()
        await _zu(ws)


# ---------------------------------------------------------------- STT

@dataclass
class STTErgebnis:
    text: str = ""
    segmente: list = field(default_factory=list)
    t_last_audio_ms: float = 0.0
    t_final_ms: float | None = None           # end_of_stream sent -> transcript complete


class STTLive:
    """One recognition turn: send() PCM 24 kHz 16-bit mono, then finish() -> STTErgebnis.
    on_text(segment) is called for every text segment as it arrives (for the live display)."""

    def __init__(self, language: str = "en", on_text=None, delay_frames: int = 10):
        self.language, self.on_text, self.delay = language, on_text, delay_frames
        self.ws = None
        self.erg = STTErgebnis()
        self._leser = None
        self._fertig = asyncio.Event()
        self._fehler: LiveFehler | None = None
        self._t_eos = None
        self._ende = False
        self.ende_wahrscheinlich = 0.0       # latest inactivity_prob at the 2 s horizon

    async def start(self):
        self.ws = await _oeffne("/api/speech/asr", {"type": "setup", "model_name": "default", "input_format": "pcm",
                                                    "json_config": {"language": self.language,
                                                                    "delay_in_frames": self.delay}})
        self._leser = asyncio.create_task(self._lies())
        return self

    async def _lies(self):
        try:
            while True:
                msg = json.loads(await _lies_mit_frist(self.ws, "recognition"))
                typ = msg.get("type")
                if typ == "text":
                    t = str(msg.get("text", ""))
                    self.erg.segmente.append(t)
                    if self.on_text:
                        r = self.on_text(t)
                        if asyncio.iscoroutine(r):
                            await r
                elif typ in ("step", "vad"):
                    for h in msg.get("vad") or []:
                        if abs(float(h.get("horizon_s", 0)) - 2.0) < 0.01:
                            self.ende_wahrscheinlich = float(h.get("inactivity_prob", 0))
                elif typ == "error":
                    k = os.environ.get("GRADIUM_API_KEY", "").strip()     # Gradium may echo the key back
                    self._fehler = LiveFehler(_sauber(str(msg.get("code", "error")), k)[:40],
                                              _sauber(str(msg.get("message", "")), k))
                    break
                elif typ == "end_of_stream":
                    self._ende = True
                    break
        except websockets.ConnectionClosed:
            pass
        except LiveFehler as e:                     # read deadline
            self._fehler = e
        except Exception as e:                      # never let the reader die silently
            self._fehler = LiveFehler("read", type(e).__name__)
        finally:
            if not self._ende and self._fehler is None:   # closed without Gradium's end: a break, not silence
                self._fehler = LiveFehler("closed", "recognition connection closed before the end")
            self._fertig.set()

    async def send(self, pcm: bytes):
        if self._fertig.is_set():
            raise self._fehler or LiveFehler("closed", "recognition already finished")
        try:
            for i in range(0, len(pcm), STT_CHUNK):
                await self.ws.send(json.dumps({"type": "audio",
                                               "audio": base64.b64encode(pcm[i:i + STT_CHUNK]).decode()}))
        except (websockets.ConnectionClosed, OSError, asyncio.TimeoutError):
            # Gradium closed while frames were still going out (the reader may not have run yet)
            raise self._fehler or LiveFehler("closed", "recognition connection closed while sending") from None

    async def finish(self, frist_s: float = 8.0) -> STTErgebnis:
        self._t_eos = time.perf_counter()
        try:
            if not self._fertig.is_set():
                await self.ws.send(json.dumps({"type": "end_of_stream"}))
            await asyncio.wait_for(self._fertig.wait(), frist_s)
        except asyncio.TimeoutError:
            self._fehler = self._fehler or LiveFehler("timeout", f"no end of recognition after {frist_s} s")
        except websockets.ConnectionClosed:
            pass
        finally:
            await self.close()
        if self._fehler:
            raise self._fehler
        self.erg.t_final_ms = (time.perf_counter() - self._t_eos) * 1000
        self.erg.text = " ".join(" ".join(self.erg.segmente).split())
        return self.erg

    async def close(self):
        if self._leser and not self._leser.done():
            self._leser.cancel()
        if self.ws is not None:
            await _zu(self.ws)
