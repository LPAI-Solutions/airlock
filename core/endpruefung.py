"""Last stage before anything leaves: compare VALUES, not spellings. Nothing is masked here; a hit keeps
the text inside (fail closed). Rather blocked once too often than open once.

Two independent checks on the outgoing text (markers removed, Unicode folded, homoglyphs mapped):

1. reste(hinaus, gemeldet)  -- residue of what the model REPORTED, whatever `art` it gave:
   - letters: every part of every reported finding is searched in the outgoing text
       only where it stands on its own: from boundary to boundary (start and end of a word, a change of case,
       digit, underscore, dash, dot, @, #, anything not a letter), or at a boundary followed only by an inflection
       ending (Annas, Wiesmannsche), or when the whole word is built from reported parts, their initials and titles
       (jonaspietsch, iwiesmann, frauwiesmann; one unreported initial before a part >= 5 letters: mwiesmann).
       A part as a plain substring in the middle of another word is not the name (Annahme, Jonasson, Hahnemann).
       >= 5 letters: also across spaces, line breaks and punctuation (J o n a s, Wies-\\nmann)
       4 letters:   within one whitespace chunk (AnnaWiesmann, An-na)
       2-3 letters: as a whole word
     no common-word exception for reported names (frau braun, dr. lange); titles and month words are skipped;
   - dates: every date-like spot (3 number/month groups, any separators, day/month in both orders, year 2 or 4
     digits, German and English month names, 6/8 digit runs without separators) compared with the reported date;
   - digits: the digit chain of a reported finding (phone also without country code and leading zero) anywhere
     in the digit stream of the outgoing text, and any outgoing chain of >= 6 digits inside a reported one;
   - mixed ids: letters+digits of a reported finding as one folded chain anywhere in the folded text.
2. netz(hinaus) -- the safety net: the regex bar on the outgoing text. Anything it finds (date of birth, phone,
   e-mail, id, address pattern, titled name) was not masked, so the model did not report it: the door stays shut.
   The net never masks; only reported and verified findings are replaced.

Standard library only.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from .markers import FACHWORTE, GEMEINWORTE, MARKE_LOCKER, MONATE, PARTIKEL, STOPPWORTE, TITEL, lose, tel_kern

# Latin look-alikes from Cyrillic and Greek (the reader sees "Anna", the code sees another letter).
_HOMOGLYPHEN = str.maketrans({
    "а": "a", "в": "b", "е": "e", "ё": "e", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p", "с": "c",
    "т": "t", "у": "y", "х": "x", "і": "i", "ї": "i", "ј": "j", "ѕ": "s", "ԁ": "d", "ԛ": "q", "ԝ": "w",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T",
    "Х": "X", "І": "I", "Ј": "J", "Ѕ": "S", "Ү": "Y",
    "α": "a", "β": "b", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ο": "o", "ρ": "p", "τ": "t", "υ": "u",
    "χ": "x", "Α": "A", "Β": "B", "Ε": "E", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O",
    "Ρ": "P", "Τ": "T", "Χ": "X", "Υ": "Y", "Ζ": "Z",
    "ɑ": "a", "ɒ": "a", "ɡ": "g", "ı": "i", "ɩ": "i", "ȷ": "j", "ʋ": "v", "ɴ": "N", "ʀ": "R", "ʏ": "Y",
})
_AUSLASSEN = set(TITEL) | {"med", "dipl", "ing", "phil", "rer", "nat", "dent", "jun", "sen", "geb", "tel", "nr"}
# Parts that are also ordinary words (klein, lange, an, le, of): never skipped, but searched as a NAME use only:
# right after a title ("frau braun", "herr le") or as a capitalised word ("Klein kommt"). Lower case elsewhere
# ("zu klein", "ruft an", "innkeeper of") is the ordinary word.
_MEHRDEUTIG = {lose(w) for w in set(PARTIKEL) | STOPPWORTE | GEMEINWORTE | FACHWORTE} | {
    "of", "the", "and", "or", "for", "to", "at", "on", "in", "with", "from", "a", "und", "oder", "im", "am",
    "an", "bei", "aus", "mit", "fuer", "ein", "eine", "einer", "eines", "dem", "des", "die", "das", "lange"}
_MON_PREFIX = {}
for _name, _nr in MONATE.items():
    for _k in range(3, len(_name) + 1):
        _MON_PREFIX.setdefault(_name[:_k], _nr)
_MON_PREFIX.update({"mar": 3, "maer": 3, "mrz": 3, "sept": 9})
_ROEMISCH = {r: i + 1 for i, r in enumerate(["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"])}
_ORDINAL = {"st", "nd", "rd", "th", "ter", "ten"}


def norm(s: str) -> str:
    """Outgoing or reported text, folded for value comparison: markers out, NFKC (math letters, full-width
    digits), homoglyphs mapped, then the house fold (lower case, umlauts, accents, Mueller == Muller)."""
    s = MARKE_LOCKER.sub(" ", s)
    s = unicodedata.normalize("NFKC", s).translate(_HOMOGLYPHEN)
    s = "".join(c for c in s if unicodedata.category(c) != "Cf")
    return lose(s)


# --- dates ----------------------------------------------------------------------------------------
_ATOM = re.compile(r"\d+|[a-z]+")
_LUECKE = re.compile(r"[\s./\-,'`’´]{0,8}")


def _monat(w: str) -> int | None:
    return _MON_PREFIX.get(w)


def _gleich(d, m, y, ziel) -> bool:
    D, M, Y = ziel
    if (d, m) != (D, M):
        return False
    if y >= 100 and Y >= 100:
        return y == Y
    return y % 100 == Y % 100


def _deutungen(a: int, b: int, c: int):
    yield a, b, c            # day month year
    yield b, a, c            # month day year
    yield c, b, a            # year month day


def _ketten_deutungen(z: str):
    if len(z) == 6:
        a, b, c = int(z[:2]), int(z[2:4]), int(z[4:])
        yield from _deutungen(a, b, c)
    elif len(z) == 8:
        yield int(z[:2]), int(z[2:4]), int(z[4:])          # DDMMYYYY
        yield int(z[2:4]), int(z[:2]), int(z[4:])          # MMDDYYYY
        yield int(z[6:]), int(z[4:6]), int(z[:4])          # YYYYMMDD


def datum_wert(s: str):
    """(day, month, year) of a reported finding, or None. Order as written: day first unless the month is a word
    in first position (April 3rd, 1950) or the year comes first (1950-04-03)."""
    f = norm(s)
    atome = []
    for m in _ATOM.finditer(f):
        w = m.group(0)
        if w.isdigit():
            atome.append(int(w))
        elif _monat(w):
            atome.append(("M", _monat(w)))
    nums = [a for a in atome if isinstance(a, int)]
    mon = [a[1] for a in atome if isinstance(a, tuple)]
    if len(mon) == 1 and len(nums) == 2:
        return nums[0], mon[0], nums[1]
    if not mon and len(nums) == 3:
        a, b, c = nums
        return (c, b, a) if a >= 1000 else (a, b, c)
    if not mon and len(nums) == 1:
        z = re.sub(r"\D", "", f)
        if len(z) == 8:
            return int(z[:2]), int(z[2:4]), int(z[4:])
    return None


def datum_im_text(f: str, ziel) -> bool:
    """Is the date `ziel` anywhere in the folded text f, in any common form?"""
    atome = []                                   # (value, start, end) with month words as numbers
    for m in _ATOM.finditer(f):
        w = m.group(0)
        if w.isdigit():
            if len(w) in (6, 8) and any(_gleich(d, mo, y, ziel) for d, mo, y in _ketten_deutungen(w)):
                return True
            atome.append((int(w) if len(w) <= 4 else None, m.start(), m.end()))
        elif w in _ORDINAL and atome and atome[-1][2] == m.start():
            continue                             # 3rd, 3th: suffix of the number before
        elif _monat(w) or w in _ROEMISCH:
            atome.append((_monat(w) or _ROEMISCH[w], m.start(), m.end()))
        elif len(w) <= 3:
            continue                             # filler: the 3rd of April, am 3. im April (R4 H5)
        else:
            atome.append((None, m.start(), m.end()))
    for i in range(len(atome) - 2):
        drei = atome[i:i + 3]
        if any(v is None for v, _, _ in drei):
            continue
        if not all(_LUECKE.fullmatch(_luecke(f, drei[k][2], drei[k + 1][1])) for k in range(2)):
            continue
        if any(_gleich(d, mo, y, ziel) for d, mo, y in _deutungen(*(v for v, _, _ in drei))):
            return True
    return False


def _luecke(f: str, a: int, b: int) -> str:
    return re.sub(r"[a-z]{1,3}", "", f[a:b])     # ordinal endings and short filler words between the groups


# --- residue of reported findings -----------------------------------------------------------------
def _teile(text: str) -> list[str]:
    f = norm(text.split("@")[0] if "@" in text else text)     # e-mail: the domain is not the person
    monate = set(_MON_PREFIX) if datum_wert(text) else set()  # month words only skipped inside a date (Jan, June)
    return [t for t in re.findall(r"[a-z]+", f) if len(t) >= 2 and t not in _AUSLASSEN and t not in monate]


def _paare(teile: list[str]) -> set[str]:
    """Neighbouring parts written together, both orders: liwei, weili, boek (R4 L7, L9)."""
    return {lose(x) for a, b in zip(teile, teile[1:]) for x in (a + b, b + a) if len(x) >= 4}   # bo+ek -> boek -> bok


def _wortfolge(hinaus: str) -> list[tuple[str, bool]]:
    """(folded word, starts upper case) in reading order, markers out, look-alikes mapped."""
    s = unicodedata.normalize("NFKC", MARKE_LOCKER.sub(" ", hinaus)).translate(_HOMOGLYPHEN)
    return [(lose(w), w[0].isupper()) for w in re.findall(r"[^\W\d_]+", s)]


_BEUGUNG = ("", "s", "es", "n", "en", "sche", "schen")     # 's and ’s: the apostrophe is a boundary already
_SPANNE_EXTRA = max(map(len, _BEUGUNG)) + 1


def _segmente(hinaus: str) -> list[tuple[str, int]]:
    """(letters, whitespace chunk number) in reading order. A segment ends at every non-letter and at every change
    of case: Befund_AnnaWiesmann.pdf -> Befund | A | nna | W | iesmann | pdf."""
    s = unicodedata.normalize("NFKC", MARKE_LOCKER.sub(" ", hinaus)).translate(_HOMOGLYPHEN)
    s = "".join(c for c in s if unicodedata.category(c) != "Cf")
    out, chunk, seg, vorher = [], 0, "", None
    for c in s:
        if c.isalpha():
            fall = c.isupper() if c.isupper() != c.islower() else vorher
            if seg and fall is not None and vorher is not None and fall != vorher:
                out.append((seg, chunk))
                seg = ""
            seg, vorher = seg + c, fall
            continue
        if seg:
            out.append((seg, chunk))
        seg, vorher = "", None
        if c.isspace():
            chunk += 1
    if seg:
        out.append((seg, chunk))
    return out


def _spannen(segmente: list[tuple[str, int]], laenge: int) -> tuple[set[str], set[str]]:
    """Folded runs of whole neighbouring segments, up to `laenge` letters: (any, within one whitespace chunk).
    A run starts and ends at a segment border, so it never starts or ends in the middle of a word."""
    alle, im_chunk = set(), set()
    for i in range(len(segmente)):
        roh = ""
        for j in range(i, min(len(segmente), i + 2 * laenge)):   # letters folding to nothing: bounded anyway
            roh += segmente[j][0]
            v = lose(roh)
            if len(v) > laenge:
                break
            alle.add(v)
            if segmente[j][1] == segmente[i][1]:
                im_chunk.add(v)
    return alle, im_chunk


def _gebaut(w: str, teile: set[str], anfaenge: set[str]) -> bool:
    """Is the whole word w built without a gap from reported parts, initials of reported parts and titles, with
    at least one reported part of >= 4 letters that is not an ordinary word, and an optional inflection ending?"""
    stuecke = [(t, len(t) >= 4 and t not in _MEHRDEUTIG) for t in teile] + [(a, False) for a in anfaenge] + \
              [(t, False) for t in _TITEL_LOSE]
    for e in _BEUGUNG:
        if e and not w.endswith(e):
            continue
        kern = w[:len(w) - len(e)] if e else w
        # reach[k]: set of "anchor seen" flags for a split of kern[:k]
        reach = [set() for _ in range(len(kern) + 1)]
        reach[0].add(False)
        for k in range(len(kern)):
            if not reach[k]:
                continue
            for t, anker in stuecke:
                if kern.startswith(t, k):
                    reach[k + len(t)] |= {a or anker for a in reach[k]}
        if True in reach[len(kern)]:
            return True
    return False


_TITEL_LOSE = {lose(t) for t in TITEL}


def _als_name(t: str, folge: list[tuple[str, bool]]) -> bool:
    return any(w == t and (gross or (i and folge[i - 1][0] in TITEL)) for i, (w, gross) in enumerate(folge))


def _ziffern_varianten(text: str) -> set[str]:
    z = re.sub(r"\D", "", unicodedata.normalize("NFKC", text))
    if len(z) < 4:
        return set()
    out = {z}
    kern = tel_kern(text)
    if kern:
        out.add(kern)
    if z.startswith("00"):
        out.add(z[2:])
    if text.lstrip("( ").startswith("+") and len(z) > 4:
        for k in (1, 2, 3):
            out.add(z[k:])                                     # without country code (+43 660 ... -> 660 ...)
    out |= {v.lstrip("0") for v in list(out)}
    return {v for v in out if len(v) >= 4}


def _ziffernstrom(f: str) -> list[str]:
    """Digit chains: letters break a chain, everything else (spaces, dashes, line breaks) does not."""
    return [re.sub(r"\D", "", stueck) for stueck in re.split(r"[a-z]+", f) if re.search(r"\d", stueck)]


def _text_von(g):
    t = g.get("text") if isinstance(g, dict) else getattr(g, "text", None)
    return t if isinstance(t, str) and t.strip() else ""


def reste(hinaus: str, gemeldet) -> list[str]:
    """Reasons (art + kind, never the value) why the outgoing text still holds a reported finding."""
    f = norm(hinaus)
    strom = re.sub(r"[^a-z0-9]", "", f)
    woerter = set(re.findall(r"[a-z]+", f))
    chunks = [re.sub(r"[^a-z0-9]", "", c) for c in f.split()]
    ketten = _ziffernstrom(f)
    folge = _wortfolge(hinaus)
    gemeldet = list(gemeldet)                                   # read twice below; an iterator must not run dry
    segmente = _segmente(hinaus)
    alle_teile = {t for g in gemeldet for t in _teile(_text_von(g))}
    anfaenge = {t[0] for t in alle_teile}
    laenge = max(map(len, alle_teile), default=0) + _SPANNE_EXTRA
    spannen, spannen_chunk = _spannen(segmente, laenge) if alle_teile else (set(), set())
    gebaut = {w for w in woerter if len(w) >= 5 and _gebaut(w, alle_teile, anfaenge)}
    gruende = []
    for g in gemeldet:
        text = _text_von(g)
        art = (g.get("art") if isinstance(g, dict) else getattr(g, "art", None)) or "?"
        if not isinstance(text, str) or not text.strip():
            continue
        grund = None
        teile = _teile(text)
        for t in teile:
            if t in _MEHRDEUTIG:
                treffer = _als_name(t, folge)
            else:
                formen = {t + e for e in _BEUGUNG}
                treffer = (t in woerter
                           or (len(t) >= 5 and not formen.isdisjoint(spannen))
                           or (len(t) == 4 and not formen.isdisjoint(spannen_chunk))
                           or (len(t) >= 5 and any(len(w) > 1 and w[1:] in formen for w in woerter)))
            if treffer:
                grund = "a part of a reported finding"
                break
        if not grund and (any(x in c for x in _paare(teile) for c in chunks)
                          or any(t in w for w in gebaut for t in teile if len(t) >= 4)):
            grund = "reported name parts written together"
        if not grund:
            d = datum_wert(text)
            if d and datum_im_text(f, d):
                grund = "a form of a reported date"
        if not grund:
            var = _ziffern_varianten(text)
            if var and any(v in k or (len(k) >= 6 and k in v) for k in ketten for v in var):
                grund = "the digits of a reported finding"
        if not grund:
            fn = norm(text)
            kette = re.sub(r"[^a-z0-9]", "", fn)
            if re.search(r"\d", kette) and re.search(r"[a-z]", kette) and len(kette) >= 5 and kette in strom:
                grund = "a reported id"
        if grund:
            gruende.append(f"final check: {grund} ({art}) is still in the outgoing text: kept inside")
    return gruende


# --- safety net -----------------------------------------------------------------------------------
def _zaehlt(m: dict) -> bool:
    if m["art"] == "kennzeichen":
        return bool(re.search(r"\d", m["text"]))
    if m["art"] == "geburtsdatum":                   # a date after this year is a deadline, not a date of birth
        d = datum_wert(m["text"])
        return not (d and d[2] >= 1000 and d[2] > date.today().year)
    return True


def netz(hinaus: str) -> list[str]:
    """The regex bar over the outgoing text. Returns reasons (art only, never the value)."""
    from .detect import RegexDetector
    rein = unicodedata.normalize("NFKC", MARKE_LOCKER.sub(" x ", hinaus)).translate(_HOMOGLYPHEN)
    treffer = RegexDetector().check(rein).merkmale
    # an id needs a digit here ("in diesem Fall wurde" is not an id); the regex bar itself stays unchanged
    arten = sorted({m["art"] for m in treffer if _zaehlt(m)})
    return [f"safety net: the regex bar found a {a} the model did not report: kept inside" for a in arten]
