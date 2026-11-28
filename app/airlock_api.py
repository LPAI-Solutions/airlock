"""Airlock HTTP API. In-house only: the browser talks to this server, this server talks to the
local model; the cloud is called ONLY in /api/release and ONLY with the text the door produced.

POST /api/check    {"text": ...}  -> decision, findings, what would leave, case id. Nothing is sent.
POST /api/release  {"id": ...}    -> cloud answer (placeholders) + house answer (real values back).
POST /api/voice    {"id": ...}    -> Gradium audio of the STATUS SENTENCE only (never the house answer).
GET  /api/status                  -> which detector, model reachable, cloud configured (never the key).
"""
from __future__ import annotations

import os
import threading
import uuid
from collections import OrderedDict

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from core.cloud import GeminiCloud, NICHT_KONFIGURIERT
from core.detect import ModelDetector, make_detector
from core.gate import check
from core.markers import restore

router = APIRouter(prefix="/api", tags=["airlock"])
_FAELLE: "OrderedDict[str, object]" = OrderedDict()   # case id -> GateResult, in memory only
_FREIGEGEBEN: dict[str, dict] = {}                     # case id -> release result (release happens once)
_MAX = 200
_LAEUFT: set[str] = set()                              # case ids whose release is in flight
_SPERRE = threading.Lock()
# Measuring baselines, not a model: they cannot see bare names or spelled-out dates. Nothing they pass goes out
# (typed release here, spoken answer in app/voice.py).
GRUNDLINIEN = ("regex", "placeholder (no model)")


# gesendet: true = answer came back; false = nothing was attempted; "fehler" = cloud call attempted and
# failed, with "fehler" (reason, never the key, never a stand-in answer) and "verlassen" (did the masked
# text leave the box: "nein" / "ja" / "vielleicht").
_FEHLER_SATZ = {
    "nein": "Cloud call failed: nothing came back. Nothing left the building.",
    "ja": "Cloud call failed: nothing came back. The masked text reached the cloud.",
    "vielleicht": "Cloud call failed: the masked text may have been sent, no answer.",
}


def detector():
    return make_detector(os.environ.get("AIRLOCK_DETECTOR"))


class CheckIn(BaseModel):
    text: str


class ReleaseIn(BaseModel):
    id: str


def _status_satz(r) -> str:
    n = len(r.merkmale)
    if r.entscheidung == "bleibt":
        return "Stays inside. Nothing was sent."
    if r.entscheidung == "bereinigt":
        return f"{n} item{'s' if n != 1 else ''} held back, cleaned question ready."
    return "No personal details found, question ready as is."


@router.get("/status")
def status() -> dict:
    try:
        d = detector()
    except ValueError as e:                  # model URL outside the building without the switch: refused
        return {"detector": f"refused: {e}", "model_url": None, "model_reachable": False, "model_in_building": False,
                "cloud_configured": GeminiCloud().configured,
                "cloud_note": "" if GeminiCloud().configured else NICHT_KONFIGURIERT}
    reach = d.reachable() if isinstance(d, ModelDetector) else None
    return {"detector": d.source, "model_url": getattr(d, "url", None), "model_reachable": reach,
            "model_in_building": getattr(d, "im_haus", True),
            "cloud_configured": GeminiCloud().configured,
            "cloud_note": "" if GeminiCloud().configured else NICHT_KONFIGURIERT}


@router.post("/check")
def api_check(inp: CheckIn) -> dict:
    if not inp.text.strip():
        raise HTTPException(400, "empty text")
    r = check(inp.text, detector())
    fid = uuid.uuid4().hex[:12]
    _FAELLE[fid] = r
    while len(_FAELLE) > _MAX:
        _FAELLE.popitem(last=False)
    d = r.as_dict()
    d.update(id=fid, stimme=_status_satz(r))
    return d


@router.post("/release")
def api_release(inp: ReleaseIn) -> dict:
    r = _FAELLE.get(inp.id)
    if r is None:
        raise HTTPException(404, "unknown case, check again")
    if inp.id in _FREIGEGEBEN:
        return {**_FREIGEGEBEN[inp.id], "warnungen": _FREIGEGEBEN[inp.id]["warnungen"] + ["already released: not sent again"]}
    if r.verdict.source in GRUNDLINIEN:
        return {"id": inp.id, "gesendet": False, "antwortCloud": "", "antwortHaus": "",
                "warnungen": [f"{r.verdict.source} is a measuring baseline: release disabled, nothing sent"]}
    if r.entscheidung == "bleibt" or not r.hinaus:
        return {"id": inp.id, "gesendet": False, "antwortCloud": "", "antwortHaus": "",
                "warnungen": ["decision is 'stays': nothing was sent"]}
    with _SPERRE:                            # check and reserve atomically: a double click sends once
        if inp.id in _FREIGEGEBEN or inp.id in _LAEUFT:
            return {"id": inp.id, "gesendet": False, "antwortCloud": "", "antwortHaus": "",
                    "warnungen": ["already being released: not sent again"]}
        _LAEUFT.add(inp.id)
    try:                                     # reservation is lifted only after the result is stored
        a = GeminiCloud().ask(r.hinaus)      # the ONLY outbound call, with the door's text only
        if not a.ok and not a.configured:
            return {"id": inp.id, "gesendet": False, "antwortCloud": "", "antwortHaus": "",
                    "cloud": a.source, "warnungen": [NICHT_KONFIGURIERT]}
        if not a.ok:                         # call attempted, no answer: never report it as released
            meldung = _FEHLER_SATZ.get(a.verlassen, _FEHLER_SATZ["vielleicht"])
            return {"id": inp.id, "gesendet": "fehler", "fehler": a.error, "verlassen": a.verlassen,
                    "meldung": meldung, "antwortCloud": "", "antwortHaus": "", "cloud": a.source,
                    "warnungen": [f"cloud error: {a.error}", meldung]}
        back = restore(a.text, r.masked)
        out = {"id": inp.id, "gesendet": True, "antwortCloud": a.text, "antwortHaus": back.text,
               "cloud": a.source, "warnungen": back.warnungen, "zaehlung": back.zaehlung}
        with _SPERRE:
            _FREIGEGEBEN[inp.id] = out
            while len(_FREIGEGEBEN) > _MAX:
                _FREIGEGEBEN.pop(next(iter(_FREIGEGEBEN)))
        return out
    finally:
        with _SPERRE:
            _LAEUFT.discard(inp.id)


class VoiceIn(BaseModel):
    id: str
    released: bool = False


def voice_text(r, released: bool) -> str:
    """The only text the voice service ever gets: built here from counts, never from user text."""
    satz = _status_satz(r)
    if released and r.entscheidung != "bleibt":
        satz += " Answer released."
    # hard guard: no finding may appear in what goes to the voice cloud
    low = satz.lower()
    if any(f["text"].lower() in low for f in r.merkmale if f.get("text")):
        satz = "Status ready."
    return satz


@router.post("/voice")
def api_voice(inp: VoiceIn):
    r = _FAELLE.get(inp.id)
    if r is None:
        raise HTTPException(404, "unknown case")
    text = voice_text(r, inp.released)
    if not os.environ.get("GRADIUM_API_KEY"):
        return JSONResponse({"voice": False, "text": text, "warnung": "voice not configured"}, status_code=503)
    from app.bausteine import gradium   # imported late: the page works without it
    try:
        audio = gradium.sprich(text)
    except Exception as e:            # key, credits, network: visible, never fatal for the door
        return JSONResponse({"voice": False, "text": text, "warnung": f"voice error: {type(e).__name__}"},
                            status_code=503)
    return Response(content=audio, media_type="audio/wav", headers={"x-voice-text": "status"})
