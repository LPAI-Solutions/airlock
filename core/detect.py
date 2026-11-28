"""Detectors: who points at the sensitive spans. All share one interface, so they are swappable.

    detector.check(text) -> Verdict(entscheidung, merkmale, raw, valid, ms, source)

- ModelDetector:       any OpenAI-compatible endpoint (mlx_lm.server, llama-server, vLLM). In-house model.
- RegexDetector:       the honest baseline ("regex bar"): patterns only, never says "bleibt".
- PlaceholderDetector: NO model at all, clearly labelled. Fails closed: everything stays in the building.
Standard library only, so the measuring tool runs without the web stack.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from .prompt import SYSTEM_PROMPT

ENTSCHEIDUNGEN = ("bleibt", "bereinigt", "frei")


@dataclass
class Verdict:
    entscheidung: str
    merkmale: list
    raw: str = ""
    valid: bool = True
    ms: float = 0.0
    source: str = ""
    warnungen: list = field(default_factory=list)


def _keine_doppelten(paare):
    schluessel = [k for k, _ in paare]
    if len(schluessel) != len(set(schluessel)):
        raise ValueError("duplicate key")
    return dict(paare)


def _lade(s: str):
    return json.loads(s, object_pairs_hook=_keine_doppelten)


def parse_output(raw: str) -> tuple[dict | None, str]:
    """Parse the model text into {entscheidung, merkmale}. Returns (obj, error)."""
    if not isinstance(raw, str):
        return None, "no text"
    s = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s).strip()
    try:
        obj = _lade(s)
    except ValueError as e:
        if "duplicate" in str(e):
            return None, "duplicate key"
        a, b = s.find("{"), s.rfind("}")
        if a < 0 or b <= a:
            return None, "no JSON object"
        try:
            obj = _lade(s[a:b + 1])
        except ValueError as e2:
            return None, "duplicate key" if "duplicate" in str(e2) else "invalid JSON"
    if not isinstance(obj, dict):
        return None, "JSON is not an object"
    if obj.get("entscheidung") not in ENTSCHEIDUNGEN:
        return None, f"invalid decision {obj.get('entscheidung')!r}"
    m = obj.get("merkmale", [])
    if not isinstance(m, list) or not all(isinstance(x, dict) and isinstance(x.get("text"), str) for x in m):
        return None, "findings are not a list of {text, art, person}"
    return {"entscheidung": obj["entscheidung"], "merkmale": m}, ""


IM_HAUS = ("127.0.0.1", "localhost", "::1")   # the detector sees the raw text: only these hosts count as in-house


def im_haus(url: str) -> bool:
    try:
        return urllib.parse.urlsplit(url).hostname in IM_HAUS
    except ValueError:
        return False


class ModelDetector:
    """OpenAI-compatible chat endpoint. Always sends model "default_model" and thinking off.
    The model gets the unmasked text, so its URL must be on this machine (127.0.0.1, localhost, ::1); any other
    host only with allow_remote=True or AIRLOCK_ALLOW_REMOTE_MODEL=1, and then im_haus is False."""

    def __init__(self, url: str | None = None, timeout: float = 30.0, label: str = "model",
                 allow_remote: bool | None = None):
        self.url = (url or os.environ.get("AIRLOCK_MODEL_URL") or "http://127.0.0.1:8301").rstrip("/")
        self.im_haus = im_haus(self.url)
        if allow_remote is None:
            allow_remote = os.environ.get("AIRLOCK_ALLOW_REMOTE_MODEL") == "1"
        if not self.im_haus and not allow_remote:
            raise ValueError(f"model URL {self.url} is not on this machine (allowed: {', '.join(IM_HAUS)}); "
                             "the model sees the raw text. Set AIRLOCK_ALLOW_REMOTE_MODEL=1 to allow it anyway")
        self.timeout = timeout
        self.source = label

    def _call(self, text: str) -> str:
        body = {
            "model": "default_model",
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}],
            "temperature": 0,
            "max_tokens": 600,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            data = json.loads(r.read().decode())
        return data["choices"][0]["message"]["content"] or ""

    def reachable(self) -> bool:
        try:
            with urllib.request.urlopen(self.url + "/v1/models", timeout=2):
                return True
        except Exception:
            return False

    def check(self, text: str) -> Verdict:
        t0 = time.perf_counter()
        try:
            raw = self._call(text)
        except (urllib.error.URLError, OSError, KeyError, ValueError) as e:
            ms = (time.perf_counter() - t0) * 1000
            return Verdict("bleibt", [], f"error: {type(e).__name__}", False, ms, self.source,
                           ["model not reachable: kept inside (fail closed)"])
        ms = (time.perf_counter() - t0) * 1000
        obj, err = parse_output(raw)
        if obj is None:
            return Verdict("bleibt", [], raw, False, ms, self.source, [f"model output unusable ({err}): kept inside"])
        return Verdict(obj["entscheidung"], obj["merkmale"], raw, True, ms, self.source)


# --- regex bar ---------------------------------------------------------------------------------
# Obfuscated e-mail (Empfang 14:22, pruef-9 H-D / Empfang 14:43): "anna.berg (at) beispiel (dot) de", "a.berg[at]web.de",
# "anna.nowak małpa wp kropka pl", "ivan.petrov собака mail точка ru", "ayse.yilmaz et gmail nokta com".
# Word list DE EN TR PL RU UK. Strong at ((at) [at] {at} (ät) (@) (małpa) ..., "@" with or without spaces, the words
# małpa/malpa/собака/равлик/Klammeraffe): any local part, any dot. Word at (" at ", " ät ", " et "): either a mail-like
# local part (. _ + - or a digit in it) or an obfuscated last dot; then the first domain label is no function word
# ("at the dot at ...", "at home dot com"). Dot: ".", (dot) [punkt] (.) ..., the words dot/punkt/kropka/точка/крапка/
# nokta; spaced " . " only behind a strong at or a mail-like local part. TLD: any word of two letters or more.
# The net maps Cyrillic look-alikes to Latin before the check ("собака" -> "coбaka"): _w() accepts both spellings.
_LATEIN = {"а": "a", "в": "b", "е": "e", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p", "с": "c", "т": "t",
           "у": "y", "х": "x", "і": "i"}


def _w(*woerter) -> str:
    """Alternation of words; each Cyrillic letter with a Latin look-alike also matches that look-alike."""
    return "(?:" + "|".join("".join(f"[{c}{_LATEIN[c]}]" if c in _LATEIN else re.escape(c) for c in w)
                                for w in woerter) + ")"


_TLD = r"[^\W\d_]{2,}(?![\w-])"
_AT_W_STARK = _w("małpa", "malpa", "собака", "равлик", "klammeraffe")
_AT_W = _w("at", "ät", "et")
_PUNKT_W = _w("dot", "punkt", "kropka", "точка", "крапка", "nokta")
_LOKAL = r"(?<![\w.+-])[\w+-](?:[\w.+-]*[\w+-])?"
_LOKAL_MAIL = r"(?<![\w.+-])(?=[\w.+-]*[._+\d-])[\w+-](?:[\w.+-]*[\w+-])?"
_AT_STARK = (r"(?:\s*[(\[{<]\s*(?:" + _AT_W + "|@|" + _AT_W_STARK + r")\s*[)\]}>]\s*|\s*@\s*|\s+" + _AT_W_STARK
             + r"\s+)")
_AT_WORT = r"\s+" + _AT_W + r"\s+"
_PUNKT_STARK = r"(?:\s*[(\[{<]\s*(?:" + _PUNKT_W + r"|\.)\s*[)\]}>]\s*|\s+" + _PUNKT_W + r"\s+)"
_PUNKT = r"(?:\.|\s+\.\s+|" + _PUNKT_STARK + ")"
_TEIL = (r"(?!(?:" + _AT_W + "|" + _AT_W_STARK + "|" + _PUNKT_W + r")(?![\w-]))(?=[\w-]*[^\W\d_])[^\W_][\w-]*[^\W_]")
_KEIN_FUELLWORT = (r"(?!(?:the|a|an|my|your|his|her|its|our|their|this|that|these|those|home|work|school|noon|night|"
                   r"der|die|das|den|dem|des|ein|eine|einem|einen)(?![\w-]))")
_MAIL_VERSCHLEIERT = re.compile(
    r"(?i)" + _LOKAL + _AT_STARK + _TEIL + r"(?:" + _PUNKT + _TEIL + r")*" + _PUNKT + _TLD
    + r"|" + _LOKAL_MAIL + _AT_WORT + _KEIN_FUELLWORT + _TEIL + r"(?:" + _PUNKT + _TEIL + r")*" + _PUNKT + _TLD
    + r"|" + _LOKAL + _AT_WORT + _KEIN_FUELLWORT + _TEIL + r"(?:(?:\.|" + _PUNKT_STARK + ")" + _TEIL + r")*"
    + _PUNKT_STARK + _TLD)

# Phone number (pruef-9 H-A, Empfang 14:43): general rule, no country list. Starts with +, 00 or 0, then 7 to 15 digits;
# between two digits at most two separators, never a letter: space, brackets, a dash of any kind, dot, slash, "_",
# bullet. A date (01.12.2026, 03/04/1950) is no phone number; no digit right before the start.
_TEL_TRENNER = r"[\s()./_\-\u2010-\u2015\u2212\u2022\u00b7]"
_TELEFON = re.compile(
    r"(?<![\d+])(?!\d{1,2}([./-])\s?\d{1,2}\1\s?\d{2,4}(?!\d))"
    r"(?:\+\s?|\(?0)(?:" + _TEL_TRENNER + r"{0,2}\d){7,15}(?!" + _TEL_TRENNER + r"{0,2}\d)")
# A product number is nobody's phone (PZN 01234567, Chargennummer 0471123): the word right before decides.
_PRODUKTNUMMER = re.compile(r"(?i)(?<![^\W\d_])(?:pzn|pharmazentral|charge|chargen|artikel|art\.?|bestell)"
                            r"(?:[\s.-]*(?:nummer|nr\.?))?[\s.:#-]*$")


class _Gefiltert:
    """finditer of a pattern, minus the matches the filter rejects (filter(text, match) -> keep?)."""

    def __init__(self, rx, behalten):
        self.rx, self.behalten = rx, behalten

    def finditer(self, text):
        return (m for m in self.rx.finditer(text) if self.behalten(text, m))


_TELEFON_NETZ = _Gefiltert(_TELEFON, lambda t, m: not _PRODUKTNUMMER.search(t[max(0, m.start() - 40):m.start()]))

_RE = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("email", _MAIL_VERSCHLEIERT),
    ("geburtsdatum", re.compile(r"\b\d{1,2}\.\s?\d{1,2}\.\s?(?:19|20)?\d{2}\b|\b\d{1,2}\.\s(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s(?:19|20)\d{2}\b|\bJg\.\s?\d{2,4}\b")),
    ("kennzeichen", re.compile(r"\b[A-Z]\s?\d(?:\s?\d){8,}\b|\b(?:Az|Akte|Fall|Rechnung|Invoice|Case|File)[\s.:-]*(?:Nr\.?\s*)?[A-Z0-9][A-Z0-9/-]{3,}\b", re.I)),
    ("telefon", _TELEFON_NETZ),
    ("adresse", re.compile(r"\b[A-ZÄÖÜ][a-zäöüß]+(?:straße|strasse|str\.|weg|gasse|allee|platz|ring)\s\d+[a-z]?\b|\b\d{5}\s[A-ZÄÖÜ][a-zäöüß]+\b")),
    ("name", re.compile(r"\b(?:Frau|Herrn?|Hr\.|Fr\.|Mr\.?|Mrs\.?|Ms\.?|Schwester|Pfleger)\s+((?:[A-ZÄÖÜ][a-zäöüß]+[\s-]?){1,2})")),
]


class RegexDetector:
    source = "regex"

    def check(self, text: str) -> Verdict:
        t0 = time.perf_counter()
        merkmale, belegt = [], []
        for art, rx in _RE:
            for m in rx.finditer(text):
                g = 1 if art == "name" and m.lastindex else 0
                s, e = m.span(g)
                frag = text[s:e].strip()
                if not frag or any(not (e <= bs or s >= be) for bs, be in belegt):
                    continue
                belegt.append((s, e))
                merkmale.append({"text": frag, "art": art, "person": None})
        ent = "bereinigt" if merkmale else "frei"
        return Verdict(ent, merkmale, json.dumps({"entscheidung": ent, "merkmale": merkmale}, ensure_ascii=False),
                       True, (time.perf_counter() - t0) * 1000, self.source)


class PlaceholderDetector:
    """No model. Clearly labelled stand-in: keeps everything inside (fail closed)."""
    source = "placeholder (no model)"

    def check(self, text: str) -> Verdict:
        return Verdict("bleibt", [], '{"entscheidung":"bleibt","merkmale":[]}', True, 0.0, self.source,
                       ["PLACEHOLDER MODE: no model connected, everything stays inside"])


def make_detector(name: str | None = None):
    name = (name or os.environ.get("AIRLOCK_DETECTOR") or "model").lower()
    if name == "regex":
        return RegexDetector()
    if name in ("placeholder", "none", "platzhalter"):
        return PlaceholderDetector()
    if name.startswith("http"):
        return ModelDetector(name)
    return ModelDetector()
