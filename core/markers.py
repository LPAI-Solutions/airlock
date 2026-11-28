"""The swap. The model only points; this module does the replacing and the way back.

mask(text, merkmale) -> Masked: outgoing text with markers like ⟦NAME_1⟧ plus the mapping.
restore(answer, masked) -> Restored: the cloud answer with the real values back in, plus warnings.

Guarantees (each one has tests in tests/test_markers.py):
- the input is NFC-normalised; every finding must appear in it verbatim (whitespace may differ) on word
  boundaries, otherwise it is rejected and Masked.zweifel is set (the gate then keeps the text inside);
- the same person gets the same marker, also across spelling variants, typos and inflection; different
  person numbers from the model are respected for near-misses (Daniel / Daniela);
- other occurrences of a marked name are masked too: compared word by word after folding (case, umlauts,
  ß/ss, accents, apostrophes, Unicode form) with genitive endings and one typo for longer names;
  lower-case words match only exactly (stop list for function words), particles never alone, no typo
  tolerance for common body/symptom nouns; a later mention that fits two persons equally sets zweifel;
  other forms of marked phone numbers (+49, 0049, brackets), IDs, e-mails, birth dates (3.4.1950,
  3. April 1950) and street addresses (Hauptstraße 5 / Hauptstr. 5) are masked too;
- overlapping findings that cannot both be masked set Masked.zweifel (fail closed);
- on the way back every marker is counted: missing, more often than sent, unknown or damaged -> warning.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

ARTEN = ("name", "geburtsdatum", "adresse", "telefon", "email", "kennzeichen", "sonstiges")
LABEL = {"name": "NAME", "geburtsdatum": "DOB", "adresse": "ADDRESS", "telefon": "PHONE",
         "email": "EMAIL", "kennzeichen": "ID", "sonstiges": "OTHER"}
AUF, ZU = "⟦", "⟧"
TITEL = {"frau", "herr", "herrn", "hr", "fr", "dr", "prof", "mr", "mrs", "ms", "miss",
         "schwester", "pfleger", "nurse", "sister", "familie", "fam"}
APOS = "'’´`"
GENITIV_AUSSEN = ("'s", "’s", "s'", "s’", "'", "’", "s")      # kept outside the marker
ENDUNGEN = ("ens", "es", "en", "s", "n")                       # inflection tolerated when comparing
# lower-case words that stay free even when they equal a name part (Frau Will / "will")
STOPPWORTE = {"will", "mark", "art", "may", "bill", "an", "in", "am", "um", "im", "so", "da", "ja", "du", "er",
              "es", "ob", "wo", "zu", "to", "of", "is", "be", "us", "me", "he", "we", "and", "the", "or", "und"}
# Lower-case common words (adjectives, colours, verbs, nouns) that are also frequent surnames or first names.
# Deliberate choice (gauntlet R3 finding 5), the smaller evil: a lower-case common word that happens to equal a
# name ("80 Jahre alt", "die Zunge ist weiß", "rosa Ausschlag") does not identify anyone on its own, while
# masking it destroys the medical meaning and the way back writes the name into the answer. So these stay free
# in lower case. Lower-case forms that are not common words (anna, eva, li, klee) are still masked (R2-1).
GEMEINWORTE = {"alt", "weiss", "schwarz", "braun", "rot", "gelb", "gruen", "blau", "grau", "rosa", "klein", "gross",
               "lang", "lange", "kurz", "stark", "hart", "weich", "sauer", "suess", "bitter", "jung", "neu", "ernst",
               "gut", "frisch", "frei", "kalt", "warm", "heiss", "still", "hell", "dunkel", "reich", "arm", "fein",
               "fest", "voll", "wild", "froh", "kraus", "schoen", "hoch", "nett", "lieb", "fromm", "kuehn", "mild",
               "mann", "sommer", "winter", "young", "brown", "white", "black", "long", "short", "little", "green",
               "gray", "grey", "strong", "hard", "small", "rich", "sweet", "wise", "hope", "rose", "may", "will"}
# name particles are never carried forward on their own, except as the last token of a reported name
# (Minh Le, Wei Du, Anna Di: the particle is the surname) and then only capitalised and exactly
PARTIKEL = {"von", "vom", "van", "der", "den", "de", "del", "della", "di", "da", "du", "zu", "zur", "ten", "ter",
            "le", "la", "al", "el", "bin", "ibn"}
# common nouns one typo away from frequent surnames: no typo tolerance for these (Weber / Leber)
FACHWORTE = {"leber", "lunge", "lungen", "schulter", "magen", "bauch", "darm", "niere", "nieren", "herz", "blase",
             "galle", "zunge", "nacken", "ruecken", "huefte", "brust", "knie", "hals", "kopf", "haut", "blut",
             "wunde", "narbe", "beule", "kropf", "krampf", "krank", "kranke", "fieber", "husten", "rauch", "nacht",
             "woche", "monat", "morgen", "abend", "leiste", "lippe", "liter", "tablette", "salbe", "spritze"}
# model art values seen in the wild -> canonical art; anything else closes the door
ART_SYNONYME = {"name": "name", "person": "name", "vorname": "name", "nachname": "name", "fullname": "name",
                "firstname": "name", "lastname": "name", "surname": "name", "patient": "name", "patientin": "name",
                "geburtsdatum": "geburtsdatum", "dob": "geburtsdatum", "birthdate": "geburtsdatum",
                "dateofbirth": "geburtsdatum", "geburtstag": "geburtsdatum",
                "adresse": "adresse", "address": "adresse", "anschrift": "adresse",
                "telefon": "telefon", "phone": "telefon", "tel": "telefon", "telefonnummer": "telefon",
                "phonenumber": "telefon", "handy": "telefon", "mobil": "telefon", "mobile": "telefon",
                "email": "email", "mail": "email", "emailadresse": "email",
                "kennzeichen": "kennzeichen", "id": "kennzeichen", "versichertennummer": "kennzeichen",
                "sonstiges": "sonstiges", "other": "sonstiges"}
MONATE = {m: i + 1 for i, m in enumerate(
    ["januar", "februar", "maerz", "april", "mai", "juni", "juli", "august", "september", "oktober",
     "november", "dezember"])}
MONATE.update({m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"])})
# Tolerant marker pattern for the way back: ⟦NAME_1⟧, [[NAME_1]], ⟦ name 1 ⟧, [NAME-1] ...
MARKE_LOCKER = re.compile(r"(⟦|\[\[?)\s*(" + "|".join(LABEL.values()) + r")[\s_\-]?(\d{1,3})\s*(⟧|\]\]?)",
                          re.IGNORECASE)
WORT = re.compile(r"[^\W\d_]+(?:[" + APOS + r"][^\W\d_]+)*[" + APOS + r"]?")


def marke(label: str, n: int) -> str:
    return f"{AUF}{label}_{n}{ZU}"


def nfc(s: str) -> str:
    """NFC plus removal of invisible format characters (soft hyphen, zero width space/joiner, BOM, bidi marks:
    Unicode category Cf). They split a name for the masking but not for a reader (Grabow\u00adski)."""
    s = unicodedata.normalize("NFC", s)
    if s.isascii():
        return s
    return "".join(c for c in s if unicodedata.category(c) != "Cf")


def falte(s: str) -> str:
    """Fold for comparison: NFC, lower case, umlauts as ae/oe/ue, ß as ss, accents and apostrophes removed."""
    s = nfc(s).lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c) and c not in APOS)


def lose(s: str) -> str:
    """Looser fold: also Mueller == Muller (umlaut written without e)."""
    return falte(s).replace("ae", "a").replace("oe", "o").replace("ue", "u")


def _tokens(s: str) -> list[str]:
    return WORT.findall(s)


def _ist_titel(t: str) -> bool:
    return falte(t).rstrip(".") in TITEL


def _name_tokens(s: str) -> list[str]:
    return [t for t in _tokens(s) if not _ist_titel(t)]


def _lev1(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    return any(a == b[:i] + b[i + 1:] for i in range(len(b)))


def _stamm_formen(t: str) -> set[str]:
    """Loose folds of a token with inflection endings stripped (Schulzens -> schulz)."""
    f = lose(t)
    out = {f}
    for e in ENDUNGEN:
        if f.endswith(e) and len(f) - len(e) >= 3:
            out.add(f[: -len(e)])
    return out


def _tok_gleich(a: str, b: str, tippfehler: bool = True) -> bool:
    if _stamm_formen(a) & _stamm_formen(b):
        return True
    la, lb = lose(a), lose(b)
    return tippfehler and min(len(la), len(lb)) >= 5 and _lev1(la, lb)


def _namen_passen(kurz: str, lang: str, tippfehler: bool = True) -> bool:
    """Every name token of the shorter form has an equal token in the longer form."""
    tk, tl = _name_tokens(kurz), _name_tokens(lang)
    if not tk or not tl:
        return False
    if len(tk) > len(tl):
        tk, tl = tl, tk
    return all(any(_tok_gleich(a, b, tippfehler) for b in tl) for a in tk)


def _datum(s: str):
    """(day, month, year) or None; the year as written (1950 or 50), compare with daten_gleich."""
    f = falte(s)
    zahlen = [int(x) for x in re.findall(r"\d+", f)]
    for name, nr in MONATE.items():
        if name in f and len(zahlen) == 2:
            return (zahlen[0], nr, zahlen[1])
    if len(zahlen) == 3:
        return (zahlen[0], zahlen[1], zahlen[2])
    return None


def daten_gleich(a, b) -> bool:
    """Same day and month; four-digit years must be equal, a two-digit year matches by year % 100."""
    if not a or not b or a[:2] != b[:2]:
        return False
    return a[2] == b[2] if a[2] >= 100 and b[2] >= 100 else a[2] % 100 == b[2] % 100


DATUM_RX = re.compile(r"(?<![\d.])(\d{1,2})\.\s?(?:(\d{1,2})\.|([^\W\d_]{3,})\.?)\s?(\d{4}|\d{2})(?![\d.]?\d)"
                      r"|(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
STRASSE_RX = re.compile(r"(?<![^\W\d_])([^\W\d_]+?)[\s\-]?(stra(?:ß|ss)e|str\.|weg|platz|allee|gasse)\s*(\d+\s?[a-z]?)(?!\w)",
                        re.IGNORECASE)


def datum_stellen(text: str) -> list[tuple[int, int, tuple]]:
    """Every date-like form in the text with its (day, month, year): 3.4.1950, 03.04.50, 3. April 1950, 1950-04-03."""
    out = []
    for m in DATUM_RX.finditer(text):
        if m.group(5):
            out.append((m.start(), m.end(), (int(m.group(7)), int(m.group(6)), int(m.group(5)))))
            continue
        if m.group(3) and falte(m.group(3)).rstrip(".") not in MONATE:
            continue
        d = _datum(m.group(0))
        if d:
            out.append((m.start(), m.end(), d))
    return out


def tel_kern(s: str) -> str | None:
    """National digits of a German-style phone number without trunk/country prefix (+49 / 0049 / 0), or None."""
    ziffern = re.sub(r"\D", "", s)
    if s.lstrip("( ").startswith("+49") or ziffern.startswith("0049"):
        return ziffern[2:] if s.lstrip("( ").startswith("+") else ziffern[4:]
    return ziffern[1:] if ziffern.startswith("0") and len(ziffern) >= 6 else None


def tel_rx(kern: str) -> re.Pattern:
    """Pattern for the same number with +49 / 0049 / (0) / 0 prefix and any separators or brackets."""
    return re.compile(r"(?<![0-9A-Za-z+])(?:(?:\+|00)\s?49[\s/.\-]*(?:\(0\))?|\(?0)"
                      + "".join(r"[\s/.\-()]*" + c for c in kern) + r"(?![0-9A-Za-z])")


# ---- residual check (gauntlet R3, general rule instead of one more variant pattern) ----------------------------
# After masking, nothing of a finding may still be in the outgoing text in any normalised form. Masking tries the
# known variants; whatever variant it does not know (03/04/1950, 0660 1234567 for +43 660 1234567, Amselstieg 7,
# a copied "Tel."/"AZ" label, Grabow-ski) is caught here and closes the door instead of leaving.
ZIFFERN_RX = re.compile(r"\d(?:[ /.\-()]{0,2}\d)*")
JAHR_RX = re.compile(r"(?:19|20)\d\d")
STRASSENTYP = re.compile(r"(?:strasse|str|weg|platz|allee|gasse|ring|damm|ufer|stieg|steig|pfad|chaussee|markt|hof|"
                         r"deich|wall|graben|kamp|redder|twiete)$")
ADRESSWORTE = {"strasse", "str", "weg", "platz", "haus", "wohnung", "nummer", "hausnummer", "postfach", "bei",
               "nahe", "beim", "dem", "der", "die", "das", "und", "zum", "zur", "wohnhaft", "anschrift", "adresse"}
GENERISCH = {"info", "kontakt", "mail", "post", "praxis", "office", "service", "team", "hallo", "noreply"}


def ziffern_teile(wert: str, art: str) -> set[str]:
    """Digit pieces of a value that must not leave: every run of >= 4 digits as written, the whole number without
    separators, its national part and its last 7 digits. A bare 4-digit year counts only for birth dates."""
    out = set()
    for m in ZIFFERN_RX.finditer(wert):
        ganz = re.sub(r"\D", "", m.group(0))
        for r in re.findall(r"\d+", m.group(0)):
            if len(r) >= 4 and not (art != "geburtsdatum" and len(r) == 4 and JAHR_RX.fullmatch(r)):
                out.add(r)
        if len(ganz) >= 5:
            out.add(ganz)
        if len(ganz) >= 8:
            out.add(ganz[-7:])
        k = tel_kern(m.group(0))
        if k and len(k) >= 5:
            out.add(k)
    return out


def _adress_schluessel(w: str) -> tuple[str, bool]:
    f = falte(w)
    k = STRASSENTYP.sub("", f)
    return (k, True) if k != f and len(k) >= 3 else (f, False)


def _adress_gleich(a: str, b: str) -> bool:
    """Same street/town word: folded equal, or both carry a street type and the stems agree (Hauptstraße / Hauptstr)."""
    ka, kb = _adress_schluessel(a), _adress_schluessel(b)
    return falte(a) == falte(b) or (ka[1] and kb[1] and ka[0] == kb[0])


def rest_im_text(hinaus: str, wert: str, art: str, toks: list[str] | None = None) -> str | None:
    """The piece of a finding that is still in the outgoing text (markers ignored), or None."""
    rein = nfc(MARKE_LOCKER.sub(" ", hinaus))
    if art == "name":
        rein = re.sub(r"(?<=[^\W\d_])-\s+(?=[^\W\d_])", "-", rein)        # Grabow-<line break>ski
        for chunk in rein.split():
            buchst = "".join(c for c in chunk if c.isalpha())
            if len(buchst) >= 2 and _wort_stufe(buchst, toks or _name_tokens(wert)) is not None:
                return chunk
        return None
    teile = ziffern_teile(wert, art)
    if teile:
        for m in ZIFFERN_RX.finditer(rein):
            z = re.sub(r"\D", "", m.group(0))
            for t in teile:
                if t in z:
                    return t
    erste = re.search(r"\d", wert)
    if erste and art in ("kennzeichen", "sonstiges"):     # 12-AB-345 -> 12AB345 / 12 ab 345 anywhere
        stueck = re.sub(r"[^0-9a-z]", "", falte(wert[erste.start():]))
        if len(stueck) >= 5 and re.search(r"[a-z]", stueck) and stueck in re.sub(r"[^0-9a-z]", "", falte(rein)):
            return stueck
    if art == "email" and "@" in wert:
        lokal = re.sub(r"[^0-9a-z]", "", falte(wert.split("@")[0]))
        if len(lokal) >= 4 and lokal not in GENERISCH:
            for w in re.findall(r"[\w.+\-]+", rein):
                if re.sub(r"[^0-9a-z]", "", falte(w)) == lokal:
                    return w
    if art == "adresse":
        gold = [t for t in re.findall(r"[^\W\d_]+", wert) if len(t) >= 4 and falte(t) not in ADRESSWORTE]
        for w in re.findall(r"[^\W\d_]+", rein):
            if len(w) >= 4 and any(_adress_gleich(w, g) for g in gold):
                return w
    return None


def _wert_norm(art: str, s: str) -> str:
    if art == "geburtsdatum" and _datum(s):
        d = _datum(s)
        return "D%d.%d.%d" % (d[0], d[1], d[2] % 100)
    if art in ("telefon", "kennzeichen") and re.search(r"\d", s):
        return re.sub(r"[^0-9A-Z]", "", nfc(s).upper())
    return re.sub(r"\s+", " ", falte(s)).strip()


@dataclass
class Fund:
    text: str
    art: str
    person: object = None
    marke: str = ""


@dataclass
class Masked:
    original: str                      # NFC-normalised input as masked
    hinaus: str
    funde: list[Fund]
    zuordnung: dict[str, str]          # marker -> value put back on the way home
    spannen: list[tuple[int, int, str]] = field(default_factory=list)   # (start, end, marker) in original
    warnungen: list[str] = field(default_factory=list)
    zweifel: bool = False              # True -> the gate must keep the text inside
    unsicher: set = field(default_factory=set)   # markers joined over a spelling difference without person numbers


@dataclass
class Restored:
    text: str
    warnungen: list[str]
    zaehlung: dict[str, int]


def _wortgrenze(text: str, s: int, e: int) -> bool:
    links = s == 0 or not (text[s - 1].isalnum() or text[s - 1] == "_")
    rechts = e == len(text) or not (text[e].isalnum() or text[e] == "_")
    return links and rechts


def _fundstellen(text: str, t: str) -> list[tuple[int, int]]:
    """Occurrences of t on word boundaries; whitespace inside t may differ."""
    teile = [re.escape(x) for x in t.split()]
    rx = re.compile(r"\s+".join(teile)) if teile else None
    if rx is None:
        return []
    return [(m.start(), m.end()) for m in rx.finditer(text) if _wortgrenze(text, m.start(), m.end())]


def pruefe_funde(text: str, merkmale) -> tuple[list[Fund], list[str], int]:
    """Schema + verbatim check. Returns accepted findings, warnings, number rejected."""
    funde, warn, weg = [], [], 0
    if not isinstance(merkmale, list):
        return [], ["findings are not a list: ignored"], 1
    for m in merkmale:
        if not isinstance(m, dict) or not isinstance(m.get("text"), str) or not m["text"].strip():
            warn.append("finding without text: rejected")
            weg += 1
            continue
        t = nfc(m["text"]).strip()
        person = m.get("person")
        if person is not None and not isinstance(person, (int, str)):
            warn.append("finding with an unusable person number: rejected")
            weg += 1
            continue
        roh = m.get("art")
        art = ART_SYNONYME.get(re.sub(r"[^a-z]", "", falte(roh)) if isinstance(roh, str) else "")
        if art is None:
            # masked as sonstiges, but counted as rejected: the door stays shut (we cannot tell what it was)
            art = "sonstiges"
            warn.append(f"unknown type {roh!r}: masked as sonstiges, kept inside")
            weg += 1
        if not re.search(r"[^\W_]", t) or (art == "name" and not _name_tokens(t)) or len(re.sub(r"\W", "", t)) < 2:
            warn.append(f"finding too weak to mask ({LABEL[art]}): rejected")
            weg += 1
            continue
        stellen = _fundstellen(text, t)
        if not stellen:
            warn.append(f"finding not found verbatim in the input ({LABEL[art]}): rejected")
            weg += 1
            continue
        funde.append(Fund(text[stellen[0][0]:stellen[0][1]], art, person))
    return funde, warn, weg


def _gruppen(funde: list[Fund]) -> list[list[Fund]]:
    """Union-find over findings: who is the same person / the same value."""
    eltern = list(range(len(funde)))

    def wurzel(i):
        while eltern[i] != i:
            eltern[i] = eltern[eltern[i]]
            i = eltern[i]
        return i

    def vereine(i, j):
        eltern[wurzel(i)] = wurzel(j)

    def verschieden(a, b):
        pa, pb = funde[a].person, funde[b].person
        return pa is not None and pb is not None and pa != pb

    namen = [i for i, f in enumerate(funde) if f.art == "name"]
    for a in namen:                                   # same explicit person number
        for b in namen:
            if a < b and funde[a].person is not None and funde[a].person == funde[b].person:
                vereine(a, b)
    for a in namen:                                   # full match: same token count
        for b in namen:
            if a < b and len(_name_tokens(funde[a].text)) == len(_name_tokens(funde[b].text)):
                if _namen_passen(funde[a].text, funde[b].text, tippfehler=False) or \
                        (not verschieden(a, b) and _namen_passen(funde[a].text, funde[b].text)):
                    vereine(a, b)
    for k in namen:                                   # partial match only if it fits exactly one person
        nk = len(_name_tokens(funde[k].text))
        treffer = {wurzel(c) for c in namen if len(_name_tokens(funde[c].text)) > nk
                   and _namen_passen(funde[k].text, funde[c].text, tippfehler=not verschieden(k, c))}
        if len(treffer) == 1 and not any(verschieden(k, c) for c in namen if wurzel(c) in treffer):
            vereine(k, next(iter(treffer)))
    andere = [i for i, f in enumerate(funde) if f.art != "name"]
    for a in andere:
        for b in andere:
            if a < b and funde[a].art == funde[b].art and \
                    _wert_norm(funde[a].art, funde[a].text) == _wert_norm(funde[b].art, funde[b].text):
                vereine(a, b)
    gruppen: dict[int, list[Fund]] = {}
    for i, f in enumerate(funde):
        gruppen.setdefault(wurzel(i), []).append(f)
    return list(gruppen.values())


def _ohne_titel(s: str) -> str:
    m = re.match(r"^(?:\s*(?:[^\W\d_]+)\.?\s+)", s)
    while m and _ist_titel(m.group(0).strip()) and len(s) > len(m.group(0)):
        s = s[len(m.group(0)):]
        m = re.match(r"^(?:\s*(?:[^\W\d_]+)\.?\s+)", s)
    return s.strip()


def _rueckform(gruppe: list[Fund]) -> str:
    """Value that comes back home: the fullest form, without leading titles and genitive ending."""
    if gruppe[0].art != "name":
        return max(gruppe, key=lambda f: len(f.text)).text
    best = _ohne_titel(max(gruppe, key=lambda f: (len(_name_tokens(f.text)), len(f.text))).text)
    alle = {lose(t) for f in gruppe for t in _name_tokens(f.text)}
    for suf in GENITIV_AUSSEN:
        if best.endswith(suf) and (suf != "s" or lose(best[:-1].split()[-1]) in alle):
            if suf in ("'s", "’s") or lose(best[: -len(suf)].split()[-1]) in alle:
                return best[: -len(suf)]
    return best


def _titel_abziehen(text: str, start: int, end: int) -> int:
    """Keep 'Frau'/'Herrn'/'Dr.' outside the marker: returns the new start."""
    while True:
        m = re.match(r"[^\W\d_]+\.?\s+", text[start:end])
        if m and _ist_titel(m.group(0).strip()) and end - start > len(m.group(0)):
            start += len(m.group(0))
        else:
            return start


def _genitiv_abziehen(text: str, start: int, end: int, basen: set[str]) -> int:
    """Keep a genitive ending outside the marker ("Müllers" -> "⟦NAME_1⟧s") when the base is known."""
    wort = text[start:end]
    for suf in GENITIV_AUSSEN:
        if wort.endswith(suf) and len(wort) - len(suf) >= 2:
            rest = _tokens(wort[: -len(suf)])
            if rest and lose(rest[-1]) in basen:
                return end - len(suf)
    return end


def _wort_stufe(wort: str, gruppe_tokens: list[str]) -> int | None:
    """How well does this word of the text match one of the group's name tokens?
    1 exact fold, 2 inflection ending, 3 one typo, None no match. Lower-case words match only exactly or
    with a genitive ending (unless on the stop list or a common word); particles match only capitalised, exactly,
    and only when gruppe_tokens still contains them (the caller keeps a particle only as a surname)."""
    w = lose(wort)
    if wort.islower() and (w in STOPPWORTE or w in GEMEINWORTE or w in PARTIKEL or w in FACHWORTE):
        return None
    if w in PARTIKEL:
        return 1 if any(lose(t) == w for t in gruppe_tokens) else None
    best = None
    for t in gruppe_tokens:
        lt = lose(t)
        if lt in PARTIKEL:
            continue
        if w == lt:
            return 1
        if wort.islower() or len(lt) <= 3:
            stufe = 2 if w in (lt + "s", lt + "ens") else None
        elif _stamm_formen(wort) & _stamm_formen(t):
            stufe = 2
        elif min(len(w), len(lt)) >= 5 and _lev1(w, lt) and w not in FACHWORTE:
            stufe = 3
        else:
            stufe = None
        if stufe is not None and (best is None or stufe < best):
            best = stufe
    return best


def mask(text: str, merkmale) -> Masked:
    warn: list[str] = []
    text = nfc(text)
    if AUF in text or ZU in text:
        text = text.replace(AUF, "[").replace(ZU, "]")
        warn.append("input contained marker brackets: replaced by plain brackets")
    if MARKE_LOCKER.search(text):
        text = MARKE_LOCKER.sub(lambda m: f"({m.group(2)} {m.group(3)})", text)
        warn.append("input contained marker-like text: neutralised")
    funde, w, verworfen = pruefe_funde(text, merkmale)
    warn += w
    gruppen = _gruppen(funde)
    zaehler: dict[str, int] = {}
    zuordnung: dict[str, str] = {}
    kandidaten: list[tuple[int, int, str, int]] = []      # start, end, marker, priority (0 direct)
    direkt: list[tuple[int, int, str]] = []
    namen: list[tuple[str, list[str], set[str]]] = []      # marker, name tokens, genitive bases
    for g in gruppen:
        art = g[0].art
        label = LABEL[art]
        zaehler[label] = zaehler.get(label, 0) + 1
        mk = marke(label, zaehler[label])
        zuordnung[mk] = _rueckform(g)
        toks = [t for f in g for t in _name_tokens(f.text)] if art == "name" else []
        nachnamen = {lose(_name_tokens(f.text)[-1]) for f in g if art == "name" and _name_tokens(f.text)}
        toks = [t for t in toks if lose(t) not in PARTIKEL or lose(t) in nachnamen]
        basen = {lose(t) for t in toks}
        for f in g:
            f.marke = mk
            for s, e in _fundstellen(text, f.text):
                if art == "name":
                    s = _titel_abziehen(text, s, e)
                    e = _genitiv_abziehen(text, s, e, basen)
                kandidaten.append((s, e, mk, 0))
                direkt.append((s, e, mk))
        if art == "name":
            namen.append((mk, toks, basen))
        elif art in ("telefon", "kennzeichen", "email"):
            for f in g:
                zeichen = re.sub(r"[^0-9A-Za-z@.]" if art == "email" else r"[^0-9A-Za-z]", "", f.text)
                if len(zeichen) < 4:
                    continue
                trenn = "" if art == "email" else r"[\s/.\-]*"
                rx = re.compile(r"(?<![0-9A-Za-z])" + trenn.join(re.escape(c) for c in zeichen) + r"(?![0-9A-Za-z])",
                                re.IGNORECASE)
                for m in rx.finditer(text):
                    kandidaten.append((m.start(), m.end(), mk, 1))
                kern = tel_kern(f.text) if art == "telefon" else None
                if kern:
                    for m in tel_rx(kern).finditer(text):
                        kandidaten.append((m.start(), m.end(), mk, 1))
        elif art == "geburtsdatum":
            daten = {_datum(f.text) for f in g} | {d for f in g for _s, _e, d in datum_stellen(f.text)}
            for s, e, d in datum_stellen(text):
                if any(daten_gleich(d, x) for x in daten):
                    kandidaten.append((s, e, mk, 1))
        elif art == "adresse":
            strassen = {(falte(m.group(1)), re.sub(r"\s", "", m.group(3).lower())) for f in g
                        for m in STRASSE_RX.finditer(f.text)}
            for m in STRASSE_RX.finditer(text):
                if (falte(m.group(1)), re.sub(r"\s", "", m.group(3).lower())) in strassen:
                    kandidaten.append((m.start(), m.end(), mk, 1))
    # carried-forward names: each word goes to the group with the best match; a tie is ambiguous
    mehrdeutig: list[tuple[int, int]] = []
    for m in WORT.finditer(text):
        wort = m.group(0)
        if _ist_titel(wort):
            continue
        stufen = [(st, mk, basen) for mk, toks, basen in namen if (st := _wort_stufe(wort, toks)) is not None]
        if not stufen:
            continue
        best = min(st for st, _mk, _b in stufen)
        sieger = [(mk, basen) for st, mk, basen in stufen if st == best]
        if len(sieger) > 1:
            mehrdeutig.append((m.start(), m.end()))
        mk, basen = sieger[0]
        kandidaten.append((m.start(), _genitiv_abziehen(text, m.start(), m.end(), basen), mk, best))
    # longest first; on equal length a direct finding beats a carried-forward one
    kandidaten.sort(key=lambda k: (-(k[1] - k[0]), k[3], k[0]))
    belegt: list[tuple[int, int, str]] = []
    for s, e, mk, _ in kandidaten:
        if all(e <= bs or s >= be for bs, be, _m in belegt):
            belegt.append((s, e, mk))
    belegt.sort()
    zweifel = verworfen > 0
    # a word that fits two persons equally well and is not inside a direct finding: we cannot choose
    for s, e in mehrdeutig:
        if not any(ds <= s and e <= de for ds, de, _m in direkt):
            zweifel = True
            warn.append("a later mention fits two persons equally well: kept inside")
            break
    # every direct finding must be fully inside chosen spans, otherwise part of it would leave
    for s, e, mk in direkt:
        abgedeckt = sum(min(e, be) - max(s, bs) for bs, be, _m in belegt if bs < e and be > s)
        if abgedeckt < len(text[s:e].strip()) and abgedeckt < e - s:
            zweifel = True
            warn.append(f"overlapping findings could not both be masked ({mk}): kept inside")
            break
    teile, pos = [], 0
    for s, e, mk in belegt:
        teile.append(text[pos:s])
        teile.append(mk)
        pos = e
    teile.append(text[pos:])
    hinaus = "".join(teile)
    # general fail-closed rule: any piece of any finding still outgoing in a normalised form keeps the text inside
    for mk, toks, _b in namen:
        if rest_im_text(hinaus, "", "name", toks):
            zweifel = True
            warn.append(f"part of a name ({mk}) is still in the outgoing text: kept inside")
            break
    for f in funde:
        if f.art != "name" and rest_im_text(hinaus, f.text, f.art):
            zweifel = True
            warn.append(f"part of a finding ({f.marke}) is still in the outgoing text: kept inside")
            break
    gesendet = {mk for _s, _e, mk in belegt}
    zuordnung = {mk: v for mk, v in zuordnung.items() if mk in gesendet}
    # Schmidt / Schmitt or Maier / Meier: one marker for two spellings is only proven by a shared person number.
    # Without it the way back cannot tell one person with a typo from two people: say so (R4 M8).
    unsicher = set()
    for mk in gesendet:
        namen_mk = [f for f in funde if f.marke == mk and f.art == "name"]
        if len({lose(_ohne_titel(f.text)) for f in namen_mk}) > 1 and any(f.person is None for f in namen_mk):
            unsicher.add(mk)
    return Masked(text, hinaus, funde, zuordnung, belegt, warn, zweifel, unsicher)


def restore(antwort: str, masked: Masked) -> Restored:
    warn: list[str] = []
    zaehlung = {mk: 0 for mk in masked.zuordnung}
    gesendet = {mk: masked.hinaus.count(mk) for mk in masked.zuordnung}

    def ersetze(m: re.Match) -> str:
        mk = marke(m.group(2).upper(), int(m.group(3)))
        if mk not in masked.zuordnung:
            warn.append(f"unknown marker {m.group(0)} in the answer: left as is")
            return m.group(0)
        if m.group(0) != mk:
            warn.append(f"marker {mk} came back damaged as {m.group(0)!r}: restored")
        zaehlung[mk] += 1
        return masked.zuordnung[mk]

    text = MARKE_LOCKER.sub(ersetze, antwort or "")
    for mk, n in zaehlung.items():
        if n == 0:
            warn.append(f"marker {mk} did not come back in the answer")
        elif n > max(1, gesendet[mk]):
            warn.append(f"marker {mk} came back {n} times, sent {gesendet[mk]} (all restored)")
    for mk in sorted(masked.unsicher):
        if zaehlung.get(mk):
            warn.append(f"{mk} stands for two spellings without person numbers: check who is meant")
    if AUF in text or ZU in text:
        warn.append("answer still contains marker brackets after restoring")
    return Restored(text, warn, zaehlung)
