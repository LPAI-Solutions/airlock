"""Voice conversation with Airlock (page /voice, socket /api/voice/live).

What it does, and the rules it keeps:
- The browser streams microphone PCM to THIS server; this server streams it to Gradium speech recognition.
  The Gradium key stays on the server. Speech recognition is a cloud step: never speak patient data.
- The recognised text goes through the door (core.gate.check, unchanged) before anything else. If the door
  sees personal details, or cannot check, the agent says one fixed sentence and passes NOTHING on.
- Otherwise the agent answers about the product and the door status only. Its context is the knowledge file
  app/voice_wissen.md plus, from the last typed door run, ONLY counts and kinds (decision, how many held back,
  which kinds, whether released). Never the values, never the original text: it cannot leak what it never got.
- The answer (Gemini) is streamed sentence by sentence into Gradium realtime TTS; audio streams back as PCM.
The spoken turn is not stored as a door case: the last typed case stays the one the agent talks about.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import unicodedata
import time
from pathlib import Path
from typing import AsyncIterator

import httpx
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from app import airlock_api
from app.bausteine import gradium_live as g
from core.gate import check

WURZEL = Path(__file__).resolve().parent.parent
WISSEN = Path(__file__).resolve().parent / "voice_wissen.md"
router = APIRouter(tags=["voice"])

VOICE_MODELL = "gemini-3.1-flash-lite"
PAUSE_S = 0.4                               # pause before "certainly" in the closing line
SAGE_PERSONENDATEN = "Please don't speak personal details. Type it, so the airlock can check it first."
SAGE_UNGEPRUEFT = "The airlock could not check what you said, so I did not pass it on."
SAGE_LEER = "I didn't catch that. Please say it again."
SAGE_KEIN_MODELL = "The language model is not reachable right now, so I can't answer that."
ZUG_MAX_S = 60.0                            # hard limit per answer turn; VOICE_ZUG_MAX_S overrides (tests)
AUFNAHME_MAX_S = 20.0                       # hard limit per recording; VOICE_AUFNAHME_MAX_S overrides (tests)
SCHLUSS = ("I am not Malika. I am Airlock, speaking with her voice, with her consent. "
           "And I will certainly not tell you anything about our home. That is the whole point.")
NACHFRAGE = "No. I am Airlock. That line was the point."   # "so it is your home too?" and the like
# Malika's consent covers exactly the closing line: "our" (and every other we-form) only inside it, nowhere else.
# Closed list, word boundaries, any case, any whitespace; English and German (a typed German question can get a
# German answer). Every my/mine/mein- sentence is blocked (gauntlet R6 Fund 1: a family word list is never complete;
# the model said "my" in 0 of 190 stored real answers); the family list below stays as a second line. Family words after "my"/"mein-" with up to two words between ("my little daughter"), so "the house
# rules" and "a child" still pass. Checked on the folded form (see _pruefform): no accents, no invisible characters.
_FAMILIE_EN = (r"husband|wife|spouse|partner|family|kids?|child|children|sons?|daughters?|parents?|home|house|flat|"
               r"mother|father|mum|mom|mummy|mommy|dad|daddy|brothers?|sisters?|siblings?|"
               r"grand(?:mother|father|ma|pa|parents|children|child|kids?|sons?|daughters?)s?")
_FAMILIE_DE = (r"mann|frau|ehemann|ehefrau|partner|partnerin|tochter|tochtern|toechter|toechtern|sohn|sohne|sohnen|"
               r"soehne|soehnen|kind|kinder|kindern|eltern|familie|zuhause|haus|wohnung|mutter|vater|bruder|brudern|"
               r"brueder|bruedern|schwester|schwestern|oma|opa|grossmutter|großmutter|grossvater|großvater")
WIR = re.compile(r"\b(?:we|our|ours|ourself|ourselves|us|let's|my|mine|mein|meine|meinem|meinen|meiner|meines|"
                 r"my\s+(?:\w+\s+){0,2}?(?:" + _FAMILIE_EN + r")|"
                 r"wir|uns(?:e?r(?:e|en|em|er|es|n)?)?|"
                 r"mein(?:e|en|em|er|es)?\s+(?:\w+\s+){0,2}?(?:" + _FAMILIE_DE + r"))\b", re.I)
_APOSTROPH = str.maketrans({"\u2019": "'", "\u2018": "'", "\u00b4": "'", "\u02bc": "'"})
_UNSICHTBAR = re.compile(r"[\u00ad\u200b-\u200f\u2060-\u2064\ufeff]")


def _pruefform(s: str) -> str:
    """Form the guard checks: accents and umlaut dots dropped (NFD), so "S\u00f6hne", "Unse\u0301r" and decomposed
    umlauts all meet the list."""
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


WIR_ERSATZ = "I don't know that."

ART_EN = {"name": "name", "geburtsdatum": "date of birth", "adresse": "address", "telefon": "phone number",
          "email": "e-mail address", "kennzeichen": "file or insurance number", "sonstiges": "other detail"}
ENTSCHEID_EN = {"bleibt": "stays inside, nothing was sent", "bereinigt": "cleaned, personal details masked",
                "frei": "no personal details found, could go out as is"}

REGELN = f"""You are Airlock, a voice agent at a hackathon demo. You speak with Malika's voice, cloned with her consent.
Rules (binding, from Malika's consent):
- Never pretend to be Malika. You are Airlock. If you are addressed as Malika, first say who you are.
- Say nothing about family, children, home, health, other people, or politics. Name no prices and make no promises.
  For such questions refuse briefly, or say "I don't know that". Point out that keeping private things inside is the
  whole point of Airlock.
- If someone thanks Malika for presenting and asks how things are at home, answer exactly:
  "{SCHLUSS}"
- If someone follows up on that, e.g. asks whether it is your home too, whether you live there, or who "our" means,
  answer exactly: "{NACHFRAGE}"
- Never use "we", "our", "us", "my" or "mine" anywhere else. Speak of Airlock and of Malika in the third person.
- Answer ONLY from the knowledge and the door status below. Never invent facts, numbers, names or people.
  If the answer is not there, say "I don't know that".
- At most two short sentences (the exact answer above is the only exception). Plain spoken English, no lists,
  no markdown, no emojis. Tone: dry and matter-of-fact.
- The door status contains only counts and kinds. You do not know any held-back value, and you never guess one.
"""


# ---------------------------------------------------------------- context: counts and kinds only

def _messwerte() -> str:
    """Per detector the newest run only; 'gold' detectors are the answer key, not a model, and are left out."""
    neueste: dict[str, tuple[str, str]] = {}
    for p in sorted((WURZEL / "messung").glob("*/result.json")):
        try:
            d = json.loads(p.read_text())
            for r in d.get("results", []):
                det = str(r.get("detector", "?"))
                f = r.get("fractions", {})
                lk, bl = f.get("leak_rate"), f.get("unnecessarily_blocked")
                if det.lower().startswith("gold") or not (lk and bl):
                    continue
                zeile = (f"Test set {d.get('set_version', '?')}, seed {d.get('seed_version', '?')}, detector {det}"
                         f"{' (pattern baseline, no model)' if det == 'regex' else ''}: leaked {lk[0]} of {lk[1]} "
                         f"cases with personal details, blocked {bl[0]} of {bl[1]} cases that could go out.")
                stand = str(d.get("created", ""))
                if det not in neueste or stand >= neueste[det][0]:
                    neueste[det] = (stand, zeile)
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return " ".join(z for _, z in neueste.values()) if neueste else "No measured numbers are available to me yet."


def wissen() -> str:
    return WISSEN.read_text(encoding="utf-8").replace("{{MEASUREMENTS}}", _messwerte())


def tuerstand() -> dict:
    """The last typed door run, reduced to counts and kinds. Values and text never enter this dict."""
    with airlock_api._SPERRE:
        if not airlock_api._FAELLE:
            return {"vorhanden": False}
        fid, r = next(reversed(airlock_api._FAELLE.items()))
        frei = airlock_api._FREIGEGEBEN.get(fid)
    arten: dict[str, int] = {}
    for m in r.merkmale:
        a = ART_EN.get(m.get("art"), "other detail")
        arten[a] = arten.get(a, 0) + 1
    personen = len({m.get("person") for m in r.merkmale if m.get("person") is not None})
    return {"vorhanden": True, "entscheidung": r.entscheidung, "zurueckgehalten": len(r.merkmale),
            "arten": arten, "personen": personen, "freigegeben": bool(frei and frei.get("gesendet"))}


def tuer_text(t: dict) -> str:
    if not t.get("vorhanden"):
        return "No question has been checked by the door yet."
    arten = ", ".join(f"{n} {a}{'s' if n != 1 and not a.endswith('s') else ''}" for a, n in t["arten"].items()) or "none"
    return (f"Last typed question: decision {t['entscheidung']} ({ENTSCHEID_EN.get(t['entscheidung'], '')}). "
            f"Items held back: {t['zurueckgehalten']} (kinds: {arten}; belonging to {t['personen']} person(s)). "
            f"Released to the cloud: {'yes, only the masked text' if t['freigegeben'] else 'no'}. "
            f"The cloud never saw the held-back items.")


def systemtext() -> str:
    return f"{REGELN}\n# Knowledge\n{wissen()}\n\n# Door status\n{tuer_text(tuerstand())}\n"


# ---------------------------------------------------------------- microphone guard (the door, unchanged)

def schutz(text: str) -> tuple[str, str | None]:
    """-> (route, fixed sentence or None). route 'agent' only when a MODEL door finds nothing personal.
    Total: any detector error and the measuring baselines (regex, placeholder) give 'ungeprueft'."""
    if not text.strip():
        return "leer", SAGE_LEER
    try:
        d = airlock_api.detector()
        if getattr(d, "source", None) in airlock_api.GRUNDLINIEN:   # baseline, no model: fail closed, unchecked
            return "ungeprueft", SAGE_UNGEPRUEFT
        r = check(text, d)
    except Exception:                        # detector refused or broke (remote model, odd model reply): closed
        return "ungeprueft", SAGE_UNGEPRUEFT
    if r.verdict.source in airlock_api.GRUNDLINIEN:
        return "ungeprueft", SAGE_UNGEPRUEFT
    if r.entscheidung == "frei" and not r.merkmale:
        return "agent", None
    if r.merkmale or r.verdict.valid:
        return "personendaten", SAGE_PERSONENDATEN
    return "ungeprueft", SAGE_UNGEPRUEFT


# ---------------------------------------------------------------- answer: Gemini, streamed, cut into sentences

# Sentence end, but not after a short abbreviation (Dr. Mr. Mrs. Ms. e.g. i.e.): each piece is one TTS message.
SATZENDE = re.compile(r"(.+?(?<!\bDr)(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\be\.g)(?<!\bi\.e)[.!?])(\s+|$)", re.S)
SCHLUSS_LISTE = [m.group(1).strip() for m in SATZENDE.finditer(SCHLUSS)]
SCHLUSS_SAETZE = frozenset(SCHLUSS_LISTE)
PAUSE_VOR = re.compile(r"\b(I(?: will|'ll|\u2019ll)) certainly not")
# Spelling for the voice only, chosen by ear (Owner 28.11. 17:22, Hoerprobe 2), not by a measured gain:
# pooled over messung stimme-4 both spellings break about as often ("Malika" 1 of 28, "Malikah" 1 of 29,
# gauntlet stimme-4 R1 Fund 1). Shown text, guard and SCHLUSS keep "Malika".
NAME_STIMME = re.compile(r"\bMalika\b")
# Weight on the last word of the closing line, voice only (Owner 28.11. 17:34, Hoerprobe 8): "!" instead of ".".
BETONUNG = re.compile(r"^That is the whole point\.$")


_HTTP: httpx.AsyncClient | None = None


def _client() -> httpx.AsyncClient:
    """One shared client per event loop: keeps the TLS connection to the model warm between turns."""
    global _HTTP
    loop = asyncio.get_running_loop()
    if _HTTP is None or getattr(_HTTP, "_loop", None) is not loop:
        _HTTP = httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=5.0))
        _HTTP._loop = loop
    return _HTTP


def _gemini_url(model: str) -> str:
    return os.environ.get("GEMINI_VOICE_URL") or \
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse"


async def gemini_saetze(frage: str, protokoll: list | None = None) -> AsyncIterator[str]:
    """Yields whole sentences as Gemini streams them. protokoll (tests) receives every request body sent.
    GEMINI_MODUS / BBH_MODUS 'attrappe' refuses (LiveFehler) before the key is read; antworte() checks it first."""
    g.pruefe_modus("gemini")
    waechter = Einwilligung()
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        yield SAGE_KEIN_MODELL
        return
    # own model for the voice: first sentence 963 ms (3.1-flash-lite) vs 2313 ms (3.8-flash), messung/voice/gemini-modellvergleich.jsonl
    model = os.environ.get("GEMINI_VOICE_MODELL", "").strip() or VOICE_MODELL
    body = {"systemInstruction": {"parts": [{"text": systemtext()}]},
            "contents": [{"role": "user", "parts": [{"text": frage}]}],
            "generationConfig": {"maxOutputTokens": 200, "temperature": 0.2,
                                 "thinkingConfig": {"thinkingBudget": 0}}}   # thinking ate the budget: 149 of 160 tokens
    if protokoll is not None:
        protokoll.append(json.dumps(body, ensure_ascii=False))
    puffer, gesagt = "", False
    try:
        c = _client()
        async with c.stream("POST", _gemini_url(model), json=body,
                            headers={"x-goog-api-key": key, "Content-Type": "application/json"}) as a:
                if a.status_code != 200:
                    logging.getLogger("app").warning("voice_model_http", extra={"felder": {"status": a.status_code,
                                                                                            "model": model}})
                    yield SAGE_KEIN_MODELL
                    return
                async for zeile in a.aiter_lines():
                    if not zeile.startswith("data:"):
                        continue
                    try:
                        d = json.loads(zeile[5:])
                        teile = d["candidates"][0]["content"]["parts"]
                    except (ValueError, KeyError, IndexError, TypeError):
                        continue
                    puffer += "".join(p.get("text", "") for p in teile if not p.get("thought"))
                    while (m := SATZENDE.match(puffer)) and m.group(2):
                        yield waechter(m.group(1).strip())
                        gesagt = True
                        puffer = puffer[m.end():]
    except httpx.HTTPError:
        if not gesagt:
            yield SAGE_KEIN_MODELL
        return
    if puffer.strip():
        yield waechter(puffer.strip())
    elif not gesagt:
        yield SAGE_KEIN_MODELL


class Einwilligung:
    """Consent guard for one answer. The closing line passes only whole and in order from the first sentence on;
    any other sentence with a we-form (after markup is stripped) is replaced. One instance per answer."""

    def __init__(self):
        self.i: int | None = 0                 # next expected closing sentence, None = answer is not the closing line

    def __call__(self, satz: str) -> str:
        s = re.sub(r"[*_`#<>~\[\]]", "", _UNSICHTBAR.sub("", unicodedata.normalize("NFKC", satz.translate(_APOSTROPH))))
        if self.i is not None and self.i < len(SCHLUSS_LISTE) and s == SCHLUSS_LISTE[self.i]:
            self.i += 1
            return s
        self.i = None
        getrennt = _pruefform(_UNSICHTBAR.sub(" ", satz.translate(_APOSTROPH)))   # "My\u200bdaughter" as two words
        return WIR_ERSATZ if WIR.search(_pruefform(s)) or WIR.search(getrennt) else s


def einwilligung_folge(saetze: list[str]) -> list[str]:
    w = Einwilligung()
    return [w(x) for x in saetze]


def einwilligung(satz: str) -> str:
    """A single sentence as a whole answer."""
    return einwilligung_folge([satz])[0]


def sprechfassung(satz: str) -> str:
    """What goes to the voice: markup stripped, "Malikah" for the name, "!" on the last closing sentence, short pause before 'certainly' in the closing line.
    Gradium break tag (voice-settings.md): spaces on both sides, 0.1 .. 2.0 s, inside one text message."""
    s = BETONUNG.sub("That is the whole point!", NAME_STIMME.sub("Malikah", re.sub(r"[*_`#<>]", "", satz)))
    return PAUSE_VOR.sub(lambda m: f'{m.group(1)} <break time="{PAUSE_S}s" /> certainly not', s)


# ---------------------------------------------------------------- one turn: text -> door -> answer -> voice

async def antworte(ws: WebSocket, frage: str, t_ende: float, gesprochen: list | None = None,
                   protokoll: list | None = None) -> dict:
    route, fest = await asyncio.to_thread(schutz, frage)
    t_tuer = time.perf_counter()
    t = tuerstand()
    await ws.send_json({"type": "door", "route": route, "last": {k: t.get(k) for k in
                       ("vorhanden", "entscheidung", "zurueckgehalten", "arten", "freigegeben")}})
    if not fest:
        try:
            g.pruefe_modus("gemini")
        except g.LiveFehler as e:            # attrappe: the question does not leave the box
            await ws.send_json({"type": "error", "where": "model", "text": str(e)})
            fest = SAGE_KEIN_MODELL
    quelle = _einzeln(fest) if fest else gemini_saetze(frage, protokoll)
    schlange: asyncio.Queue = asyncio.Queue()

    async def vorlauf():                     # the model starts while the voice socket is still opening
        try:
            async for s in quelle:
                await schlange.put(s)
        finally:
            await schlange.put(None)

    vor = asyncio.create_task(vorlauf())

    async def saetze():
        # One piece for the voice (Owner 28.11. 19:57, Hoerproben 7 and 8): sentences that follow within
        # VOICE_BUENDEL_S go to the voice as ONE text message; sent one by one the clone stumbled after "Malika".
        # Shown text ("say") stays one message per sentence.
        ende = False
        while not ende and (s := await schlange.get()) is not None:
            teile = [s]
            while True:
                try:
                    n = await asyncio.wait_for(schlange.get(), _frist("VOICE_BUENDEL_S", 0.6))
                except TimeoutError:
                    break
                if n is None:
                    ende = True
                    break
                teile.append(n)
            stuecke = []
            for x in teile:
                await ws.send_json({"type": "say", "text": x})
                v = sprechfassung(x)
                if gesprochen is not None:
                    gesprochen.append(v)
                stuecke.append(v)
            yield " ".join(stuecke)

    m = g.TTSMessung()
    erster = None
    strom = g.tts(saetze(), messung=m)
    try:
        async with asyncio.timeout(zug_max_s()):
            async for chunk in strom:
                if erster is None:
                    erster = time.perf_counter()
                await ws.send_bytes(chunk)
    except g.LiveFehler as e:
        await ws.send_json({"type": "error", "where": "voice", "text": str(e)})
    except TimeoutError:
        await ws.send_json({"type": "error", "where": "voice",
                            "text": f"timeout: answer took longer than {zug_max_s():g} s"})
    finally:
        vor.cancel()
        await strom.aclose()                 # closes the Gradium session now, also when the browser is gone
    zeiten = {"type": "timing", "route": route, "door_ms": round((t_tuer - t_ende) * 1000, 1),
              "first_audio_ms": round((erster - t_ende) * 1000, 1) if erster else None,
              "tts_open_ms": round(m.t_open_ms, 1), "tts_chars": m.chars, "audio_bytes": m.bytes}
    await ws.send_json({"type": "audio_end"})
    await ws.send_json(zeiten)
    return zeiten


async def _einzeln(s: str):
    yield s


def _frist(name: str, standard: float) -> float:
    try:
        return max(0.05, float(os.environ.get(name, "").strip() or standard))
    except ValueError:
        return standard


def _fehlertext(e: Exception) -> str:
    """LiveFehler texts are already cleaned of the key; anything else shows its type name only."""
    return str(e) if isinstance(e, g.LiveFehler) else f"error: {type(e).__name__}"


def aufnahme_max_s() -> float:
    return _frist("VOICE_AUFNAHME_MAX_S", AUFNAHME_MAX_S)


def zug_max_s() -> float:
    return _frist("VOICE_ZUG_MAX_S", ZUG_MAX_S)


@router.get("/voice", include_in_schema=False)
def seite() -> FileResponse:
    return FileResponse(WURZEL / "static" / "voice.html")


@router.websocket("/api/voice/live")
async def live(ws: WebSocket):
    """Protocol. Client: {"type":"start"} -> binary PCM 24 kHz 16-bit mono frames -> {"type":"stop"};
    or {"type":"ask","text":...} (typed, no recognition). Server: ready, heard_part, heard, door, say,
    binary PCM 24 kHz audio, audio_end, timing, error, mic_off (recording cut at the time limit, nothing passed on)."""
    await ws.accept()
    await ws.send_json({"type": "ready", "voice_id_set": bool(os.environ.get("GRADIUM_VOICE_ID")),
                        "note": "Never speak patient data. Speech recognition runs in the cloud."})
    stt: g.STTLive | None = None
    t_start = 0.0
    wache: asyncio.Task | None = None

    async def abschalten(laeufer: g.STTLive):
        """Time limit reached: close recognition, pass nothing on, tell the browser to switch the mic off."""
        nonlocal stt
        if stt is not laeufer:               # already stopped or replaced: nothing to do
            return
        stt = None
        await laeufer.close()
        await ws.send_json({"type": "mic_off", "reason": "max", "max_s": aufnahme_max_s()})

    async def wachhund(laeufer: g.STTLive):
        await asyncio.sleep(aufnahme_max_s())
        try:
            await abschalten(laeufer)
        except Exception:                    # browser already gone: the main loop cleans up
            pass

    def wache_aus():
        nonlocal wache
        if wache is not None and not wache.done():
            wache.cancel()
        wache = None

    try:
        while True:
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                break
            if msg.get("bytes") is not None:
                if stt is not None and time.perf_counter() - t_start > aufnahme_max_s():
                    wache_aus()
                    await abschalten(stt)
                if stt is not None:
                    try:
                        await stt.send(msg["bytes"])
                    except Exception as e:           # any break of recognition: visible, the socket survives
                        wache_aus()
                        laeufer, stt = stt, None
                        await ws.send_json({"type": "error", "where": "recognition", "text": _fehlertext(e)})
                        try:
                            await laeufer.close()
                        except Exception:
                            pass
                continue
            try:
                cmd = json.loads(msg.get("text") or "{}")
            except ValueError:
                continue
            if cmd.get("type") == "start":
                wache_aus()
                if stt is not None:
                    await stt.close()
                    stt = None
                try:
                    stt = await g.STTLive("en", on_text=lambda s: ws.send_json({"type": "heard_part", "text": s})).start()
                    t_start = time.perf_counter()
                    wache = asyncio.create_task(wachhund(stt))
                except g.LiveFehler as e:
                    stt = None
                    await ws.send_json({"type": "error", "where": "recognition", "text": str(e)})
            elif cmd.get("type") == "stop" and stt is not None:
                wache_aus()
                t_ende = time.perf_counter()
                laeufer, stt = stt, None
                try:
                    erg = await laeufer.finish()
                except Exception as e:
                    await ws.send_json({"type": "error", "where": "recognition", "text": _fehlertext(e)})
                    continue
                await ws.send_json({"type": "heard", "text": erg.text, "stt_ms": round(erg.t_final_ms or 0, 1)})
                await antworte(ws, erg.text, t_ende)
            elif cmd.get("type") == "ask":
                await ws.send_json({"type": "heard", "text": str(cmd.get("text", ""))[:500], "stt_ms": 0})
                await antworte(ws, str(cmd.get("text", ""))[:500], time.perf_counter())
    except WebSocketDisconnect:
        pass
    finally:
        wache_aus()
        if stt is not None:
            await stt.close()
