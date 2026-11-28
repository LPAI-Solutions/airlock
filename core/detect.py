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
import unicodedata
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
# A number with an optional unit ("2.5mg", "3.1") or the minutes of a clock time ("8:00") is no local part
# (pruef-9 MF2, MF6, MF8; Empfang 14:53).
_LOKAL_MAIL = (r"(?<![\w.+-])(?!(?<=\d:)\d{2}(?![\w.+-]))(?!\d+(?:[.,]\d+)?(?:mg|mcg|µg|ug|g|ml|kg|ie|iu|%)?(?![\w.+-]))"
               r"(?=[\w.+-]*[._+\d-])[\w+-](?:[\w.+-]*[\w+-])?")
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

# Phone number (pruef-9 H-A, Empfang 14:43 / 14:53): general rules, no country list.
# (a) Starts with +, 00 or 0, then 7 to 15 digits. (b) Any digit run of 9 to 15 digits in at least three groups.
# Between two digits / groups at most three separators, any character that is neither letter nor digit
# (space, brackets, dashes of any kind, dot, slash, "_", bullet, ";" ...); (b) never across a line break.
# No digit or "+" right before, no further digit right after. Not a phone number: a date (01.12.2026, 03/04/1950),
# a clock time (08:00), a decimal (0,5), a product number (PZN 01234567); for (b) also a dose scheme (1-0-1), two
# years (2019, 2021), a blood pressure pair (140/90, 2024), a colon between digits (1:1000).
_TEL_TRENNER = r"(?:[^\w]|_)"
_TELEFON = re.compile(
    r"(?<![\d+])(?:\+\s?|\(?0)(?:" + _TEL_TRENNER + r"{0,3}\d){7,15}(?!" + _TEL_TRENNER + r"{0,3}\d)")
_ZIFFERNKETTE = re.compile(r"(?<![^\W_])(?<!\+)\d+(?:(?:[^\w\n\r]|_){1,3}\d+){2,}(?![^\W_])")
# A product number is nobody's phone (PZN 01234567, Chargennummer 0471123): the word right before decides.
_PRODUKTNUMMER = re.compile(r"(?i)(?<![^\W\d_])(?:pzn|pharmazentral|charge|chargen|artikel|art\.?|bestell)"
                            r"(?:[\s.-]*(?:nummer|nr\.?))?[\s.:#-]*$")
_DATUM = re.compile(r"(?<!\d)(\d{1,2})([./-])\s?(\d{1,2})\2\s?(?:19|20)?\d{2}(?!\d)")
_UHRZEIT = re.compile(r"(?<!\d)\d{1,2}:\d{2}(?!\d)")
_DEZIMAL = re.compile(r"(?<!\d)\d{1,3},\d{1,2}(?!\d)")
_JAHR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
_BLUTDRUCK = re.compile(r"(?<!\d)\d{2,3}/\d{2,3}(?!\d)")


class _Gefiltert:
    """finditer of a pattern, minus the matches the filter rejects (filter(text, match) -> keep?)."""

    def __init__(self, rx, behalten):
        self.rx, self.behalten = rx, behalten

    def finditer(self, text):
        return (m for m in self.rx.finditer(text) if self.behalten(text, m))


def _keine_zahlform(text: str, m: re.Match) -> bool:
    """No date, clock time, decimal or product number in or right before the match."""
    t = m.group(0)
    if any(1 <= int(d.group(1)) <= 31 and 1 <= int(d.group(3)) <= 12 for d in _DATUM.finditer(t)):
        return False
    if _UHRZEIT.search(t) or _DEZIMAL.search(t):
        return False
    return not _PRODUKTNUMMER.search(text[max(0, m.start() - 40):m.start()])


def _gruppen_telefon(text: str, m: re.Match) -> bool:
    gruppen = re.findall(r"\d+", m.group(0))
    if not 9 <= sum(map(len, gruppen)) <= 15:
        return False
    if "0" in gruppen or sum(len(g) == 1 for g in gruppen) >= 2:          # dose scheme 1000-0-1000, 1-0-1
        return False
    if re.search(r"\d\s?:\s?\d", m.group(0)):                              # ratio 1:1000:5000, times
        return False
    if len(_JAHR.findall(m.group(0))) >= 2 or _BLUTDRUCK.search(m.group(0)):
        return False
    return _keine_zahlform(text, m)


_TELEFON_NETZ = _Gefiltert(_TELEFON, _keine_zahlform)
_TELEFON_GRUPPEN = _Gefiltert(_ZIFFERNKETTE, _gruppen_telefon)

# N1 (zweitblick-1, Empfang 16:28; pruef-16, Empfang 16:52): titled name. Titles DE EN PL TR UK (Frau Herr Mr Mrs Ms
# Dr. Prof. Professor Doctor, Pan Pani Panią Pana Panu Panem Panie Państwo, Bay Bayan, пан пані ...; Dr / Prof also in
# lower case), a chain of titles and degree parts in front (Frau Dr., Prof. Dr., Dr. med.). A title without a dot needs
# a space behind it ("Mrs" must not hit a word part); behind a title with a dot the space is optional ("Dr.Weber",
# "Prof.Dr.Weber", "Fr.Müller"). Particles in front of the name are skipped (von, von der, van, de, zu, bin, al ...).
# The name starts with an upper-case letter A-Z, Latin-1 / Latin Extended (Ş Ç Ł Ż Ś Ö İ Ø Š) or Cyrillic, may carry an
# apostrophe after its first letter (O'Brien) and goes on in lower case, or is written in capitals with a vowel
# ("MÜLLER"; "MRT-Befund" stays free). A title word is never the name itself, so "Prof. Dr." or "Dr. med." alone, and a
# title before a lower-case word, stay free. Behind a title the door always holds: no brand exception ("Dr. Scholl").
_LATEIN_ERW = [chr(i) for i in (*range(0xC0, 0x250), *range(0x1E00, 0x1F00))]
_GROSS = "A-Z" + "".join(c for c in _LATEIN_ERW if c.isupper()) + "А-ЯЁЄІЇҐ"
_KLEIN = "a-z" + "".join(c for c in _LATEIN_ERW if c.islower()) + "а-яёєіїґ"
_VOKAL_GROSS = "AEIOUY" + "".join(c for c in _LATEIN_ERW if c.isupper() and unicodedata.normalize("NFD", c)[0] in "AEIOUY") \
    + "АЕЁИОУЫЭЮЯЄІЇ"
_TITEL_WORT = (r"(?:Frau|Herrn?|Mrs?|Ms|Schwester|Pfleger|Dr|dr|Prof|prof|Professor|Doctor|Panią|Pani|Pana|Panu|Panem|"
               r"Panie|Pan|Państwo|Bayan|Bay|[Пп]ан(?:ові|ом|і|е|а|у)?)(?![^\W\d_])")
_TITEL_PUNKT = r"(?:Hr|Fr|Mrs?|Ms|Dr|dr|Prof|prof)\."
_GRAD = r"(?:med|dent|vet|rer|nat|phil|habil|jur|univ|h\.\s?c)\."
_TITEL = rf"(?:{_TITEL_WORT}\s+|{_TITEL_PUNKT}\s*)"
# gauntlet bau-8 R1 Fund 1: behind the first title only academic titles chain (Frau Dr., Prof. Dr., Herr Dr. med.);
# Herr/Frau/Mr/Mrs/Ms/Pan/Pani/Bay/Pfleger/Schwester behind a title are the surname ("Mr. Pan", "Frau Pfleger").
_ZWEIT_WORT = r"(?:Dr|dr|Prof|prof|Professor|Doctor)(?![^\W\d_])"
_ZWEIT_PUNKT = r"(?:Dr|dr|Prof|prof)\."
_TITEL_ZWEIT = rf"(?:{_ZWEIT_WORT}\s+|{_ZWEIT_PUNKT}\s*)"
_PARTIKEL = r"(?:(?:von|van|de|di|da|del|zu|ten|ter|bin)\s+(?:(?:der|den|dem|la|de)\s+)?|al[\s-])"
_NAME_WORT = (rf"(?:[{_GROSS}](?:['’][{_GROSS}])?[{_KLEIN}]+"
              rf"|(?=[{_GROSS}]*?[{_VOKAL_GROSS}])[{_GROSS}](?:['’][{_GROSS}])?[{_GROSS}]+(?:-[{_GROSS}]{{2,}})*(?![\w-]))")
_NAME_TITEL = re.compile(rf"\b{_TITEL}(?:{_TITEL_ZWEIT}|{_GRAD}\s*)*{_PARTIKEL}?(?!{_ZWEIT_PUNKT})"
                         rf"((?:{_NAME_WORT}[\s-]?){{1,2}})")

_RE = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("email", _MAIL_VERSCHLEIERT),
    ("geburtsdatum", re.compile(r"\b\d{1,2}\.\s?\d{1,2}\.\s?(?:19|20)?\d{2}\b|\b\d{1,2}\.\s(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s(?:19|20)\d{2}\b|\bJg\.\s?\d{2,4}\b")),
    ("kennzeichen", re.compile(r"\b[A-Z]\s?\d(?:\s?\d){8,}\b|\b(?:Az|Akte|Fall|Rechnung|Invoice|Case|File)[\s.:-]*(?:Nr\.?\s*)?[A-Z0-9][A-Z0-9/-]{3,}\b", re.I)),
    ("telefon", _TELEFON_NETZ),
    ("telefon", _TELEFON_GRUPPEN),
    ("adresse", re.compile(r"\b[A-ZÄÖÜ][a-zäöüß]+(?:straße|strasse|str\.|weg|gasse|allee|platz|ring)\s\d+[a-z]?\b|\b\d{5}\s[A-ZÄÖÜ][a-zäöüß]+\b")),
    ("name", _NAME_TITEL),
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
