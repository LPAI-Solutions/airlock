"""Gradium Stimme — Text zu Sprache per REST (sprich) und Guthaben (guthaben).

Doku: https://docs.gradium.ai/api-reference/endpoint/tts-post.md, guides/errors.md, get-credits.md
(abgerufen 2026-11-26). Header x-api-key. Fehler vor dem Stream: HTTP 500, Klartext
"error from server <code>: <meldung>" (1008 = Schlüssel/Setup/Planlimit, 1011 = Serverfehler).
Gratisplan: 1.500 Zeichen je Session (limits.md) -> lange Texte vorher teilen (teile()).
Echtzeit (WebSocket wss://api.gradium.ai/api/speech/tts) ist NICHT hier: dafür am Samstag das SDK `gradium`.
"""
from __future__ import annotations

import re

from . import _basis

PARTNER = "gradium"
NAMEN = ["GRADIUM_API_KEY"]
ECHT = "https://api.gradium.ai"
STIMME = "Bla6SbVMczYnOhfK"   # Stimmen-ID aus dem Schnellstart
GRENZE = 1500
MELDUNG = {"1008": "Gradium lehnt ab (Schlüssel ungültig, Anfrage unvollständig oder Planlimit) —",
           "1011": "Gradium-Serverfehler —"}


def _kopf() -> dict[str, str]:
    return {"x-api-key": _basis.schluessel(PARTNER, NAMEN)["GRADIUM_API_KEY"]}


def _fehler(a: _basis.Antwort) -> _basis.BausteinFehler:
    text = a.roh.decode("utf-8", "replace").strip()[:300]
    t = re.match(r"error from server (\d{4}): (.*)", text)
    code = t.group(1) if t else str(a.status)
    vorsatz = MELDUNG.get(code, f"Gradium meldet HTTP {a.status} —")
    return _basis.BausteinFehler(PARTNER, code, f"{vorsatz} {t.group(2) if t else text}", a.status)


def teile(text: str, grenze: int = GRENZE) -> list[str]:
    """Teilt an Leerzeichen (Doku: nie mitten im Wort), jedes Stück höchstens `grenze` Zeichen."""
    stuecke, akt = [], ""
    for wort in text.split():
        while len(wort) > grenze:   # Wort länger als die Grenze: hart teilen
            if akt:
                stuecke.append(akt); akt = ""
            stuecke.append(wort[:grenze]); wort = wort[grenze:]
        if len(akt) + len(wort) + (1 if akt else 0) > grenze:
            stuecke.append(akt); akt = wort
        else:
            akt = f"{akt} {wort}" if akt else wort
    if akt:
        stuecke.append(akt)
    return stuecke


KENNUNG = {"wav": (b"RIFF",), "ogg": (b"OggS",), "opus": (b"OggS",), "flac": (b"fLaC",),
           "mp3": (b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")}


def ist_audio(roh: bytes, output_format: str) -> bool:
    """Audio am Inhalt erkennen (R3 Fund 1): Container an der Kennung, Rohformate (pcm, ulaw …) daran, dass sie kein Text sind.
    Leerer Body ist nie Audio: keine Kennung, und leerer Text gilt als Text."""
    kennung = KENNUNG.get(output_format.split("_")[0].lower())
    if kennung:
        return roh.startswith(kennung)
    anfang = roh[:64].decode("utf-8", "replace").rstrip("\ufffd")   # am Ende zerschnittenes Zeichen zählt nicht
    return "\ufffd" in anfang or not all(c.isprintable() or c.isspace() for c in anfang)


def sprich(text: str, voice_id: str = STIMME, output_format: str = "wav") -> bytes:
    """Liefert Audio-Bytes (wav: RIFF, 48 kHz mono). Kostet 1 Credit je Zeichen."""
    a = _basis.rufe(PARTNER, "POST", _basis.basis(PARTNER, ECHT) + "/api/speech/tts", _kopf(),
                    {"text": text, "voice_id": voice_id, "output_format": output_format, "only_audio": True},
                    zeitdeckel_s=60)
    if a.status == 200:
        # Erfolg am Inhalt erkennen, nicht am Content-Type (der ist für REST nicht belegt, R2 Fund 4):
        # Stream-Fehler hinter HTTP 200 (errors.md) ist JSON {"type": "error", "message": …}, Audio ist kein JSON.
        daten = a.json()
        if not isinstance(daten, dict):
            if ist_audio(a.roh, output_format):
                return a.roh
            raise _basis.BausteinFehler(PARTNER, "antwort", f"HTTP 200 ohne Audio ({len(a.roh)} Bytes, "
                                        f"{'leer' if not a.roh else 'Text statt ' + output_format})", 200)
        raise _basis.BausteinFehler(PARTNER, "stream", f"Gradium-Streamfehler: {daten.get('message', 'ohne Text')}", 200)
    raise _fehler(a)


def guthaben() -> dict:
    """remaining_credits, allocated_credits, billing_period … (kostet nichts)."""
    a = _basis.rufe(PARTNER, "GET", _basis.basis(PARTNER, ECHT) + "/api/usages/credits", _kopf())
    daten = a.json()
    if a.status == 200 and isinstance(daten, dict) and "remaining_credits" in daten:
        return daten
    raise _fehler(a)
