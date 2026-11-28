"""Last stage before anything leaves: compare VALUES, not spellings. Nothing is masked here; a hit keeps
the text inside (fail closed). Rather blocked once too often than open once.

Two independent checks on the outgoing text (markers removed, Unicode folded, homoglyphs mapped):

1. reste(hinaus, gemeldet)  -- residue of what the model REPORTED, whatever `art` it gave:
   - letters: every part of every reported finding is searched in the outgoing text
       >= 5 letters: inside a word, or across spaces, line breaks and punctuation as WHOLE consecutive words
                    (Wies mann, Wies-\\nmann, Befund_AnnaWiesmann.pdf; not "ist ein" for Stein, Empfang 14:14)
       4 letters:   inside any word (jonaspietsch, #PietschJonas, iwiesmann@...)
       2-3 letters: as a whole word
       4 letters and parts written together: also spelled out letter by letter (B A C H, L I W E I,
       B wie Berta, A wie Anton ...)
     a reported part as a whole word always blocks, common words too (klein, braun, lange, le, an: "zu klein"
     blocks when Klein was reported); titles and month words are skipped; a name particle (von, der, de, of, le,
     ...) alone as a whole word is exempt only in lower case (reported AND outgoing text, H3 pruef-7: "Von wann"
     counts) between two other parts (Anna von der Heide); first,
     last, before a comma or capitalised (Le Thi Hoa, le thi hoa, "Le, Minh", Ludwig Van Beethoven) it counts;
     in every other check (written together, substring) the particle counts always (liu de hua -> dehua);
   - other scripts (compared after NFKC + casefold, accents off, look-alikes mapped):
       with word boundaries (Cyrillic, Greek, Arabic, Latin letters the house fold keeps such as l-stroke, o-slash):
         a word that starts with the reported part minus its last 1-2 letters, stem >= 3 (Yuliya -> Yulii);
         a 3-letter part also as its first 2 letters in a word of <= 5 letters (case endings: Яна -> Яне, Иры);
         Arabic and Hebrew: the stem anywhere in a word (prefixes wa-, li-, bi-, al- / ve-, le-, be-, ha-, mi-);
         shorter parts as a whole word;
       without word boundaries (Han, Kana, Hangul, Thai, Lao, Khmer, Myanmar): any substring of >= 2 characters;
         one character only when the reported run is one character; for a Han name of 2-4 characters the first
         character (family name) alone, for a Hangul name of 2-4 syllables the first syllable alone;
   - Cyrillic <-> Latin: a reported Cyrillic part also in its German, English and scientific Latin spellings
     (Щукина: Schtschukina, Shchukina, Ščukina, also Schukina), a reported Latin part also in Cyrillic text
     (Petrov: Петрова); both sides folded to one coarse Latin form, stem >= 4 letters (Юлия blocks Juli);
   - dates: every date-like spot (3 number/month groups, any separators, day/month in both orders, year 2 or 4
     digits, German and English month names, 6/8 digit runs without separators) compared with the reported date;
     decimal digits of any script count as 0-9 (Arabic-Indic, Persian, Devanagari);
   - digits: the digit chain of a reported finding (phone also without country code and leading zero) anywhere
     in the digit stream of the outgoing text, and any outgoing chain of >= 6 digits inside a reported one;
   - mixed ids: letters+digits of a reported finding as one folded chain anywhere in the folded text.
2. netz(hinaus) -- the safety net: the regex bar on the outgoing text. Anything it finds (date of birth, phone,
   e-mail, id, address pattern, titled name) was not masked, so the model did not report it: the door stays shut.
   The net never masks; only reported and verified findings are replaced.
3. schrift(eingang, gemeldet) -- the script bar, called by the gate on the RAW input and every reported finding
   before anything else: only Latin and Cyrillic pass (see fremde_schrift); the other-script rules in 1. stay.
   Any invisible / format character holds the text too (unsichtbar, V9); emoji sequences pass.

Standard library only.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date

from .markers import APOS, MARKE_LOCKER, MONATE, TITEL, lose, tel_kern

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
# Name particles (decision 13:15, plus vom, zur, della, ibn of the house list markers.PARTIKEL): closed list.
_NAMENSPARTIKEL = {"von", "vom", "van", "der", "den", "de", "di", "du", "da", "zu", "zur", "of", "la", "le", "del",
                   "della", "ten", "ter", "bin", "ibn", "al", "el"}
_MON_PREFIX = {}
for _name, _nr in MONATE.items():
    for _k in range(3, len(_name) + 1):
        _MON_PREFIX.setdefault(_name[:_k], _nr)
_MON_PREFIX.update({"mar": 3, "maer": 3, "mrz": 3, "sept": 9})
_ROEMISCH = {r: i + 1 for i, r in enumerate(["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"])}
_ORDINAL = {"st", "nd", "rd", "th", "ter", "ten"}


# Keycap digits (pruef-9 R1 Fund 1, Empfang): a digit with U+FE0F and U+20E3 ("0️⃣"), U+20E3 alone ("0⃣") or U+FE0F
# alone right after it is the plain digit. Folded after NFKC and before every number rule (net and final check).
_KEYCAP = re.compile(r"(?<=\d)(?:\ufe0f\u20e3?|\u20e3)")


def keycap_falte(s: str) -> str:
    return _KEYCAP.sub("", s)


def norm(s: str) -> str:
    """Outgoing or reported text, folded for value comparison: markers out, NFKC (math letters, full-width
    digits), homoglyphs mapped, then the house fold (lower case, umlauts, accents, Mueller == Muller)."""
    s = MARKE_LOCKER.sub(" ", s)
    s = keycap_falte(unicodedata.normalize("NFKC", s)).translate(_HOMOGLYPHEN)
    s = "".join(c for c in s if unicodedata.category(c) != "Cf")
    return lose(_ziffern_ascii(s))


def _ziffern_ascii(s: str) -> str:
    """Decimal digits of every script as 0-9 (NFKC leaves Arabic-Indic, Persian, Devanagari digits alone)."""
    return "".join(str(unicodedata.decimal(c)) if not c.isascii() and unicodedata.category(c) == "Nd" else c
                   for c in s)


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
# V6: case endings of a reported part of 2-3 letters, CLOSED lists (from 4 letters: no list)
# (13:56) a LATIN part of 2 letters blocks only as the whole word (Ma not 'man', Al not 'als'; known limit: 'Als'
# as a case form of Al leaves); Cyrillic 2-letter parts keep the endings (Ян -> Яна).
_KURZ_END = {"s", "es", "ens", "n", "en", "a", "e", "i", "o", "u", "y", "em", "om", "ie", "owi", "ovi", "ego",
             "emu", "ow"}
_KYR_END = {"а", "у", "ом", "е", "ем", "ы", "и", "ой", "ей", "ю", "я"}


# M1 (13:58): German / English function words (articles, pronouns, prepositions, conjunctions, auxiliaries) that read
# as a 3-letter part plus s or n (Ali -> als, Ana -> ans, Ina -> ins, Dan -> dann, Den -> denn, Mai -> man, Mei -> mein,
# Cao -> can, Tha -> than). Only 3 and 4 letters can arise (part + s/n, or part minus its final vowel + s/n); the
# endings s and n do not count for these words, every other ending stays. Compared in the norm() form (fuers -> furs).
_FUNKTIONSWOERTER = {
    # German: articles / pronouns
    "das", "den", "des", "dein", "dies", "ein", "eins", "ihn", "kein", "man", "mein", "sein", "uns", "was", "wen",
    # German: prepositions (also fused with the article)
    "ans", "aufs", "aus", "bis", "fuers", "ins", "ums", "von", "vors",
    # German: conjunctions, auxiliaries
    "als", "dann", "dass", "denn", "wann", "wenn", "bin", "kann", "muss", "tun",
    # English: pronouns / determiners
    "his", "hers", "its", "ours", "own", "this", "less",
    # English: prepositions, conjunctions, auxiliaries
    "down", "plus", "upon", "than", "then", "thus", "when", "has", "was", "does", "been", "can",
}


def _kurz_form(t: str, w: str, endungen) -> bool:
    """Is w the short part t (2-3 letters) plus a listed ending, or t without its final vowel plus one (Ewa -> Ewy)?"""
    return ((w.startswith(t) and w[len(t):] in endungen)
            or (len(t) == 3 and t[-1] in "aeiouy" and w.startswith(t[:-1]) and w[2:] in endungen))


def _funktionswort(t: str, w: str) -> bool:
    """M1: is w a function word made from the 3-letter part t by the ending s or n?"""
    return (len(t) == 3 and w in _FUNKTION_NORM and w[-1] in "sn"
            and (w[:-1] == t or (t[-1] in "aeiouy" and w[:-1] == t[:-1])))


def _teile(text: str) -> list[tuple[str, bool]]:
    """(part, exempt from the whole-word block) per reported part. Every part takes part in every check (written
    together, substring, stem); the particle exception only exempts the lone particle word from the whole-word
    block (decision: liu de hua -> "dehua" blocks, "de" alone does not)."""
    quelle = text.split("@")[0] if "@" in text else text      # e-mail: the domain is not the person
    # H2 (pruef-7): norm() drops ' ’ ´ ` (O'Neil -> oneil); every apostrophe is kept as ʼ so the pieces around it
    # of >= 3 letters count as parts of their own besides the whole (O'Neil -> oneil, neil; Gʻulom -> gulom, ulom)
    f = norm("".join("ʼ" if c in _APOSTROPH or c in APOS else c for c in quelle))
    monate = set(_MON_PREFIX) if datum_wert(text) else set()  # month words only skipped inside a date (Jan, June)
    roh = []
    for m in re.finditer(r"[a-z]+(?:ʼ+[a-z]+)*", f):
        komma = bool(re.match(r"\s*,", f[m.end():]))
        stuecke = m.group(0).split("ʼ")
        roh.append(("".join(stuecke), komma))
        if len(stuecke) > 1:
            roh += [(s, komma) for s in stuecke if len(s) >= 3]
    # abbreviations (sen, jun, med, dent ...) only with a dot behind them (Sen. vs. Sen as a name); titles always
    roh = [(t, komma) for t, komma in roh if len(t) >= 2 and t not in monate
           and not (t in TITEL or (t in _AUSLASSEN and re.search(r"\b" + t + r"\.", f)))]
    # a name particle is exempt only BETWEEN two other parts (Anna von der Heide, innkeeper of Oberlauchingen);
    # first, last or before a comma it is the family name (Le Thi Hoa, Du Wei, "Le, Minh", Herr Le)
    # and only when written in lower case in the reported text (Ludwig Van Beethoven: Van counts)
    namen = [i for i, (t, _) in enumerate(roh) if t not in _NAMENSPARTIKEL]
    return [(t, t in _NAMENSPARTIKEL and not komma and bool(namen) and namen[0] < i < namen[-1]
             and _nur_klein(t, text)) for i, (t, komma) in enumerate(roh)]


def _nur_klein(t: str, text: str) -> bool:
    """Is the word t written in the reported text, and every time in lower case?"""
    s = unicodedata.normalize("NFKC", text).translate(_HOMOGLYPHEN)
    vor = [m.group(0) for m in re.finditer(r"(?<![^\W\d_])" + re.escape(t) + r"(?![^\W\d_])", s, re.I)]
    return bool(vor) and all(w == t for w in vor)


def _paare(teile: list[str]) -> set[str]:
    """Neighbouring parts written together, both orders: liwei, weili, boek (R4 L7, L9)."""
    return {lose(x) for a, b in zip(teile, teile[1:]) for x in (a + b, b + a) if len(x) >= 4}   # bo+ek -> boek -> bok


_BUCHSTABIERTAFEL = re.compile(r"\b([a-z])\s+(?:wie|as in|for|like)\s+[a-z]+\b")


def _buchstabiert(f: str) -> list[str]:
    """Runs of >= 2 single letters with short non-digit gaps, joined: "b a c h" -> bach, "l.i.w.e.i" -> liwei."""
    f = _BUCHSTABIERTAFEL.sub(r"\1", f)                       # "b wie berta, a wie anton" -> "b, a"
    out, lauf, ende = [], "", None
    for m in re.finditer(r"[a-z]+", f):
        einzeln = len(m.group(0)) == 1
        anschluss = ende is not None and re.fullmatch(r"[^a-z0-9]{1,3}", f[ende:m.start()])
        if einzeln and lauf and anschluss:
            lauf += m.group(0)
        else:
            if len(lauf) >= 2:
                out.append(lauf)
            lauf = m.group(0) if einzeln else ""
        ende = m.end()
    if len(lauf) >= 2:
        out.append(lauf)
    return out


# --- other scripts ----------------------------------------------------------------------------------
_OHNE_GRENZE = (("CJK UNIFIED IDEOGRAPH", "han"), ("CJK COMPATIBILITY IDEOGRAPH", "han"), ("HIRAGANA", "kana"),
                ("KATAKANA", "kana"), ("HANGUL", "hangul"), ("THAI", "thai"), ("LAO", "thai"), ("KHMER", "thai"),
                ("MYANMAR", "thai"))
_FAMILIENNAME = {"han", "hangul"}            # first character / syllable of a 2-4 character name is the family name
_HOMO_KLEIN = {k: v for k, v in _HOMOGLYPHEN.items() if chr(k).lower() == chr(k)}
_KYR_END_KEY = {x.translate(_HOMO_KLEIN) for x in _KYR_END}        # endings as the comparison key spells them
_RESTFALTE = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ħ": "h", "ŧ": "t", "ŀ": "l", "æ": "ae", "œ": "oe",
                            "þ": "th", "ð": "d"})


def _klasse(c: str) -> str:
    name = unicodedata.name(c, "")
    return next((k for p, k in _OHNE_GRENZE if name.startswith(p)), "wort")


def _fremd_laeufe(s: str) -> list[tuple[str, str, bool]]:
    """(class, comparison key, has letters outside a-z) per run of letters of one class. Casefold after NFKC,
    accents and other marks off (Hangul recomposed), markers out; the key also maps look-alikes and the letters
    NFKD leaves (l-stroke -> l), so a mixed or plain-Latin spelling of the same word compares equal."""
    s = unicodedata.normalize("NFKC", MARKE_LOCKER.sub(" ", s))
    s = "".join(c for c in s if unicodedata.category(c) != "Cf").casefold()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.category(c).startswith("M"))
    s = unicodedata.normalize("NFC", s)
    out = []
    for wort in re.findall(r"[^\W\d_]+", s):
        start, akt = 0, _klasse(wort[0])
        for i in range(1, len(wort) + 1):
            k = _klasse(wort[i]) if i < len(wort) else None
            if k != akt:
                lauf = wort[start:i]
                schluessel = lauf.translate(_HOMO_KLEIN).translate(_RESTFALTE)
                out.append((akt, schluessel, not re.fullmatch(r"[a-z]+", lauf)))
                start, akt = i, k
    return out


def _arabisch(p: str) -> bool:
    """Arabic or Hebrew: prefixes attach in front (Arabic wa-, li-, bi-, al-; Hebrew ve-, le-, be-, ha-, mi-)."""
    return any(unicodedata.name(c, "").startswith(("ARABIC", "HEBREW")) for c in p)


def _fremd_treffer(text: str, woerter: set[str], laeufe: set[str]) -> bool:
    """Does a run of the reported text outside a-z still stand in the outgoing text (words / runs given)?"""
    for klasse, p, fremd in _fremd_laeufe(text.split("@")[0] if "@" in text else text):
        if not fremd:
            continue                                     # plain a-z: the letter check above
        if klasse == "wort":
            if len(p) < 3:
                if p in woerter or any(w.startswith(p) and w[len(p):] in _KYR_END_KEY for w in woerter):
                    return True
            elif _arabisch(p):                           # prefixes attach in front (wa-, li-; ve-, le-): anywhere
                if any(p[:max(3, len(p) - 2)] in w for w in woerter):
                    return True
            elif any(w.startswith(p[:max(3, len(p) - 2)]) for w in woerter):
                return True
            elif len(p) == 3 and any(w.startswith(p[:2]) and len(w) <= 5 for w in woerter):
                return True                              # 3 letters: case endings replace the last (Яна -> Яне, Иры)
            continue
        if len(p) == 1 or (klasse in _FAMILIENNAME and 2 <= len(p) <= 4):
            if any(p[0] in r for r in laeufe):
                return True
        if any(p[i:i + 2] in r for i in range(len(p) - 1) for r in laeufe):
            return True
    return False


# --- script bar ---------------------------------------------------------------------------------------
# Only Latin and Cyrillic leave (decision 13:32/13:44): allow list per letter, never by Unicode name. A letter passes
# when every base letter of its NFKD form (marks off) is a-z/A-Z, a house letter, or Cyrillic of the languages of
# Europe, Turkey and Central Asia. Anything else keeps the text inside; other scripts are held, not cleaned.
_LATEIN_HAUS = set("ßẞıəƏŋŊĸ") | {chr(k) for k in _RESTFALTE} | {chr(k).upper() for k in _RESTFALTE}
_KYR_ZUSATZ = set("ҐґҒғҚқҢңҮүҰұҺһӘәӨөҲҳҶҷӢӣӮӯҖҗҘҙҪҫҠҡҸҹҜҝӀӏ")   # Ukrainian, Kazakh, Uzbek, Tajik, Tatar, ...
_APOSTROPH = set("'’`´ʹʺʻʼʽʾʿꞋꞌ")                                  # modifier letters that serve as apostrophes
# (ʾ hamza, ʿ ain: Empfang 14:11, Qurʾan, ʿAbd)
_MY = {"µ", "μ"}                                         # micro sign and Greek mu
# V10c (Empfang 14:08, replaces V10a): these pass as a SINGLE letter (no letter or mark of any script right before or
# after: α1-Antitrypsin, β-Blocker, Δ 5, "α- und β-"), µ / μ also right before a unit (5 µg, µmol/l)
_GR_EINZEL = set("αβγδΔ") | _MY
_MY_EINHEIT = re.compile(r"(?:mol|g|l|L|m)(?![^\W\d_])")
SCHRIFT_WARNUNG = "unsupported script: held back"
UNSICHTBAR_WARNUNG = "invisible characters: held back"


def _buchstabe(c: str) -> str:
    """Class of one letter: lat, kyr, gr (Greek, allowed only in the narrow V10c exception), my (µ / μ) or fremd."""
    if c in _MY:
        return "my"
    o = ord(c)
    if (0x0250 <= o <= 0x02AF and c != "ə") or 0x1D00 <= o <= 0x1DBF:
        return "fremd"                                             # IPA and small-capital / modifier look-alikes
    klassen = set()
    for b in unicodedata.normalize("NFKD", c):
        if not unicodedata.category(b).startswith("L"):
            continue                                               # marks (Vietnamese, Romanian comma below)
        ob = ord(b)
        if ("a" <= b <= "z") or ("A" <= b <= "Z") or b in _LATEIN_HAUS:
            klassen.add("lat")
        elif 0x0400 <= ob <= 0x045F or b in _KYR_ZUSATZ:
            klassen.add("kyr")
        elif 0x0370 <= ob <= 0x03FF or 0x1F00 <= ob <= 0x1FFF:
            klassen.add("gr")
        else:
            return "fremd"
    return klassen.pop() if len(klassen) == 1 else "fremd"


def _emoji(c: str) -> bool:
    return bool(c) and unicodedata.category(c) == "So"


def unsichtbar(s: str) -> bool:
    """V9: does the raw text hold a format / zero-width character (category Cf: U+200B-U+200F, U+2060-U+2064, U+FEFF,
    bidi U+202A-U+202E / U+2066-U+2069, U+00AD, tags ...) or a variation selector? Held, never removed and passed on.
    Only exception: U+200D between two emoji (after skin tones / U+FE0F) and U+FE0F right after an emoji or in a
    keycap (1 U+FE0F U+20E3). Empfang 14:43: a control character (Cc) other than tab, line feed and carriage return
    holds the text too (NUL, escape, DEL, vertical tab, form feed, C1 such as NEL)."""
    for i, c in enumerate(s):
        o = ord(c)
        if unicodedata.category(c) == "Cc" and c not in "\t\n\r":
            return True
        if c == "\ufe0f":
            vor = s[i - 1] if i else ""
            if _emoji(vor) or (vor in "0123456789#*" and vor and s[i + 1:i + 2] == "\u20e3"):
                continue
            return True
        if 0xFE00 <= o <= 0xFE0E or 0xE0100 <= o <= 0xE01EF or o == 0x034F or 0x180B <= o <= 0x180F:
            return True                                            # other variation selectors, grapheme joiner
        if unicodedata.category(c) != "Cf":
            continue
        if c == "\u200d":
            j = i - 1
            while j >= 0 and (s[j] == "\ufe0f" or 0x1F3FB <= ord(s[j]) <= 0x1F3FF):
                j -= 1                                             # skin tone / emoji presentation before the ZWJ
            if j >= 0 and _emoji(s[j]) and _emoji(s[i + 1:i + 2]):
                continue
        return True
    return False


def _faltet_fremd(c: str) -> bool:
    """V10b: does the NFKC form of a non-letter hold a letter outside the allow list (㋟ -> タ, ㊎ -> 金, ㏀ -> kΩ)?"""
    n = unicodedata.normalize("NFKC", c)
    if n == c:
        return False
    for b in n:
        kat = unicodedata.category(b)
        if kat[0] == "L" and _buchstabe(b) in ("fremd", "gr"):
            return True
        if kat == "Nd" and not ("0" <= b <= "9"):
            return True
    return False


def _marke_erlaubt(s: str, i: int) -> bool:
    """NFC rule (Empfang 14:11): a combining mark (Mn/Mc/Me) left after NFC joined no allowed letter (Ки́м, Ivá́nova,
    U+0363 ff.) and holds the text. Only exceptions: variation selectors and joiners, which unsichtbar (V9) judges
    (U+FE0F inside emoji), and the keycap mark U+20E3 after 0-9 # * (with or without U+FE0F)."""
    o = ord(s[i])
    if 0xFE00 <= o <= 0xFE0F or 0xE0100 <= o <= 0xE01EF or o == 0x034F or 0x180B <= o <= 0x180F:
        return True
    if s[i] == "\u20e3":
        j = i - 1 if i and s[i - 1] == "\ufe0f" else i
        return j > 0 and s[j - 1] in "0123456789#*"
    return False


# Empfang 14:11 (principle: what is not expressly allowed is held): private use (Co), unassigned code points (Cn,
# as far as this Python's Unicode tables know), lone surrogates (Cs), letter numbers (Nl: Ⅿ Ⅻ, NFKC Latin).
_NIE_ERLAUBT = {"Co", "Cn", "Cs", "Nl"}


def fremde_schrift(s: str) -> bool:
    """Raw text (before any normalisation): does it hold a script other than Latin / Cyrillic? Also: a word mixing
    Latin and Cyrillic letters (homoglyph rule), any Greek letter outside V10c (α β γ δ Δ µ μ as a single letter,
    µ / μ also before a unit: β-Blocker, Δ 5, 5 µg), symbols that draw letters (So with LETTER in the name: circled,
    squared, regional indicators), Braille, a non-letter whose NFKC form is such a letter (V10b), decimal digits
    outside ASCII 0-9, private use / unassigned / surrogate / letter-number characters (_NIE_ERLAUBT). Invisible
    characters (bidi controls included) are checked by unsichtbar (V9). The text is taken in NFC first: a combining mark that joins no letter there holds it (_marke_erlaubt)."""
    s = unicodedata.normalize("NFC", s)
    wort = set()
    for i, c in enumerate(s):
        kat = unicodedata.category(c)
        if kat[0] == "M" and not _marke_erlaubt(s, i):
            return True
        if kat in _NIE_ERLAUBT:                            # Empfang 14:11: not expressly allowed is held
            return True
        if kat == "Nd" and not ("0" <= c <= "9"):
            return True
        if kat == "So" and (0x2800 <= ord(c) <= 0x28FF or "LETTER" in unicodedata.name(c, "")):
            return True
        if kat[0] not in "LMC" and _faltet_fremd(c):
            return True
        if kat[0] in "LM" or c in _APOSTROPH:
            if kat[0] == "L" and c not in _APOSTROPH:
                k = _buchstabe(c)
                if k == "fremd":
                    return True
                if k in ("gr", "my"):                      # V10c: single letter only, µ / μ also before a unit
                    vor, nach = s[i - 1:i] if i else "", s[i + 1:i + 2]
                    einzeln = not (vor and unicodedata.category(vor)[0] in "LM") and \
                        (not (nach and unicodedata.category(nach)[0] in "LM")
                         or (c in _MY and _MY_EINHEIT.match(s, i + 1)))
                    if c not in _GR_EINZEL or not einzeln:
                        return True
                    continue                               # neutral: counts for no script of the word
                wort.add(k)
                if {"lat", "kyr"} <= wort:
                    return True
        else:
            wort = set()
    return False


def schrift(eingang: str, gemeldet) -> list[str]:
    """The script bar on the input and on every reported finding (also one not in the text): invisible characters
    (V9) and other scripts, each with its own warning."""
    texte = [eingang] + [str(m.get("text", "")) if isinstance(m, dict) else str(m) for m in (gemeldet or [])]
    return ([UNSICHTBAR_WARNUNG] if any(unsichtbar(t) for t in texte) else []) + \
        ([SCHRIFT_WARNUNG] if any(fremde_schrift(t) for t in texte) else [])


# --- Cyrillic <-> Latin spellings ---------------------------------------------------------------------
# Not every spelling is listed (Щукина alone has 3 x 2 x 3 x ... forms): both sides go to ONE coarse Latin form.
# Cyrillic first to one base spelling, then the same coarse fold for the base spelling and for Latin text:
#   one class S for s z c ts tz sch sh zh (ш ж щ с з ц; German z = ц, English z = з, scientific c = ц,
#     š ž fold to s z), one class H for h g ch kh tsch č (х ч г; German ch = х, English ch = ч, Ukrainian г = h),
#     S followed by H is S (щ = schtsch / shch / šč, also written sch);
#   j y -> i, w -> v, x -> ks, doubled letters once, then ie -> e (е = e / je / ye), io -> e (ё = jo / yo / e).
# The classes are wide, so the comparison runs ONLY across scripts (a reported Cyrillic part against Latin words,
# a reported Latin part against Cyrillic words), never Latin against Latin: German text keeps its own rules.
_KYRILLISCH = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z",
               "и": "i", "й": "j", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s",
               "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "",
               "ы": "y", "ь": "", "э": "e", "ю": "ju", "я": "ja", "і": "i", "ї": "ji", "є": "je", "ґ": "g",
               "ў": "u"}
_HATSCHEK = str.maketrans({"š": "sh", "ž": "zh", "č": "ch"})
_GROB_LAUTE = re.compile(r"tsch|sch|sh|zh|ts|tz|ch|kh|[szc]|[hg]")


def _grob(b: str) -> str:
    """Coarse Latin form of a base spelling (a-z)."""
    b = b.replace("x", "ks").replace("w", "v").replace("y", "i").replace("j", "i")
    b = _GROB_LAUTE.sub(lambda m: "H" if m.group(0) in ("tsch", "ch", "kh", "h", "g") else "S", b)
    b = re.sub(r"(.)\1+", r"\1", b.replace("SH", "S"))
    return re.sub(r"(.)\1+", r"\1", b.replace("ie", "e").replace("io", "e"))


_FUNKTION_NORM = {norm(w) for w in _FUNKTIONSWOERTER}   # M1 list in the form reste() compares
_KURZ_END_GROB = {_grob(e) for e in _KURZ_END}       # V6 endings in the coarse form (s -> S, owi -> ovi)


def _umschrift_woerter(s: str) -> list[tuple[bool, str, str]]:
    """(Cyrillic, folded word, coarse form) per word: markers out, NFKC, casefold, apostrophes out (Natal'ja)."""
    s = unicodedata.normalize("NFKC", MARKE_LOCKER.sub(" ", s))
    s = "".join(c for c in s if unicodedata.category(c) != "Cf" and c not in APOS).casefold()
    out = []
    for w in re.findall(r"[^\W\d_]+", s):
        kyr = any(c in _KYRILLISCH for c in w)
        basis = lose("".join(_KYRILLISCH.get(c, c) for c in w.translate(_HATSCHEK)))
        basis = re.sub(r"[^a-z]", "", basis)
        if basis:
            out.append((kyr, lose(w), _grob(basis)))
    return out


def _umschrift_treffer(text: str, im_text: list[tuple[bool, str, str]]) -> bool:
    """Does a reported part stand in the outgoing text in the other script? Stem rule of the other scripts above,
    measured on the coarse form and >= 4 letters: a word that starts with the part minus its last 2 letters;
    shorter forms as the whole word. Latin parts are those the letter check uses (titles and months out); a lone
    name particle between two parts is exempt from the whole-word comparison only, as above."""
    roh = text.split("@")[0] if "@" in text else text
    latein = dict(_teile(roh))
    for kyr, wort, g in _umschrift_woerter(roh):
        if not kyr and wort not in latein:
            continue
        gegen = [x for k, _, x in im_text if k != kyr]
        partikel = not kyr and latein[wort]
        if len(g) < 4:
            endung = kyr or len(wort) > 2                # V6 13:56: a Latin part of 2 letters only as the whole word
            if not partikel and any(x == g or (endung and _kurz_form(g, x, _KURZ_END_GROB)) for x in gegen):
                return True                              # V6 across scripts: Ян -> Jans, Jana; Jan -> Яна
        else:                                            # V8: stem without final vowels, word at most 2 longer
            stamm = g.rstrip("aeiou") if len(g.rstrip("aeiou")) >= 4 else g[:4]
            if any(x.startswith(stamm) and len(x) <= len(g) + 2 for x in gegen):
                return True
    return False


def _ziffern_varianten(text: str) -> set[str]:
    z = re.sub(r"\D", "", _ziffern_ascii(unicodedata.normalize("NFKC", text)))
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


# Empfang 14:40: the closed list of ordinary German function words a MIDDLE particle may stand for when it is written
# with a capital at the start of a sentence (Der Befund, Von wann, Zur Kontrolle). De Le La Du Di Da Ten Van Bin Al El
# and every other particle get no such release.
_SATZANFANG_WOERTER = {"der", "die", "das", "den", "dem", "des", "von", "vom", "zum", "zur", "am", "im", "an", "auf",
                       "aus", "in", "zu", "und"}
_SATZANFANG = re.compile(r"(?:\A|[.!?:\n\r  ])\s*\Z")    # text start, after . ! ? : or a line break
_LUECKE_MARKE = "⟦⟧"                                                 # a marker stays a token: never a sentence start


def _partikel_frei(t: str, hinaus: str, text: str) -> bool:
    """H3 (pruef-7) + Empfang 14:40: may the middle particle t of the reported text leave? Every word of the OUTGOING
    text that folds to t is written in lower case ("von gestern"), or is a listed function word in Title case at the
    start of a sentence whose next word is no part of the reported name (not inflected with _KURZ_END, not in the
    other script): "Der Befund" leaves, "Der Berg ruft an" for Anna von der Berg and "Herr Von" mid-sentence do not."""
    s = unicodedata.normalize("NFKC", MARKE_LOCKER.sub(f" {_LUECKE_MARKE} ", hinaus)).translate(_HOMOGLYPHEN)
    s = "".join(c if c in "\n\r" else " " if unicodedata.category(c) == "Cc" else c   # tab / line break: a gap
                for c in unicodedata.normalize("NFKD", s) if not unicodedata.category(c).startswith(("M", "Cf", "Co",
                                                                                                         "Cn", "Cs")))
    teile = [p for p, _ in _teile(text)]
    for m in re.finditer(r"[^\W\d_]+", s):
        w = m.group(0)
        if lose(w) != t or w == w.lower():
            continue
        if t not in _SATZANFANG_WOERTER or not (w[0].isupper() and w[1:] == w[1:].lower()) \
                or not _SATZANFANG.search(s[:m.start()]):
            return False
        nach = re.match(r"[^\w⟦]*(⟦⟧|[^\W\d_]+)", s[m.end():])
        if nach:
            fw = nach.group(1)
            if fw == _LUECKE_MARKE:
                return False                                     # "Von ⟦NAME_1⟧": the name itself follows
            g = norm(fw)
            if any(g == p or _kurz_form(p, g, _KURZ_END) or (len(p) >= 4 and p in g) for p in teile) \
                    or _umschrift_treffer(text, _umschrift_woerter(fw)):
                return False
    return True


_TRENNUNG = re.compile(r"(?<=[a-z])-[ \t]*\r?\n\s*(?=[a-z])")      # hyphen + line break between letters


def _ueber_woerter(t: str, folge: list[str]) -> bool:
    """A part of >= 5 letters: inside one word (Befund_AnnaWiesmann.pdf -> annawiesmann), or across word boundaries
    only as WHOLE consecutive words (Wies mann, W-i-e-s-m-a-n-n, Wies3mann), never from word pieces: "ist ein" is not
    Stein, "aber ich" is not Erich (Empfang 14:14). Known limit: "has an" is Hasan. The LAST whole word of the run
    may carry an ending of the closed list _KURZ_END (Wies manns, Kranz bergers; Empfang 14:34)."""
    for i, w in enumerate(folge):
        if t in w:
            return True
        kette = w
        for x in folge[i + 1:]:
            if len(kette) >= len(t) or not t.startswith(kette):
                break
            rest = t[len(kette):]
            if len(x) > len(rest) and x.startswith(rest) and x[len(rest):] in _KURZ_END:
                return True
            kette += x
        if kette == t:
            return True
    return False


def reste(hinaus: str, gemeldet) -> list[str]:
    """Reasons (art + kind, never the value) why the outgoing text still holds a reported finding."""
    f = _TRENNUNG.sub("", norm(hinaus))                  # TR3: Wies-\nmann, Ot-\nto is one word
    strom = re.sub(r"[^a-z0-9]", "", f)
    folge = re.findall(r"[a-z]+", f)
    woerter = set(folge)
    chunks = [re.sub(r"[^a-z0-9]", "", c) for c in f.split()]
    ketten = _ziffernstrom(f)
    buchstabiert = _buchstabiert(f)
    fl = _fremd_laeufe(hinaus)
    fremd_woerter = {p for k, p, _ in fl if k == "wort"}
    fremd_laeufe = {p for k, p, _ in fl if k != "wort"}
    umschrift = _umschrift_woerter(hinaus)
    gruende = []
    for g in gemeldet:
        text = g.get("text") if isinstance(g, dict) else getattr(g, "text", None)
        art = (g.get("art") if isinstance(g, dict) else getattr(g, "art", None)) or "?"
        if not isinstance(text, str) or not text.strip():
            continue
        grund = None
        teile = [t for t, _ in _teile(text)]
        kurz = 2 if any(_buchstabe(c) == "kyr" for c in text if c.isalpha()) else 3   # V6 13:56: Latin 2 = word
        for t, partikel in _teile(text):  # a reported part as a whole word blocks always, common words too (13:05)
            partikel = partikel and _partikel_frei(t, hinaus, text)   # H3 + 14:40: lower case, or listed at sentence start
            if ((len(t) >= 5 and _ueber_woerter(t, folge)) or (len(t) == 4 and any(t in c for c in chunks + buchstabiert))
                    or (t in woerter and not partikel)
                    or (kurz <= len(t) <= 3 and not partikel
                        and any(_kurz_form(t, w, _KURZ_END) and not _funktionswort(t, w) for w in woerter))):
                grund = "a part of a reported finding"
                break
        if not grund and _fremd_treffer(text, fremd_woerter, fremd_laeufe):
            grund = "a part of a reported finding"
        if not grund and _umschrift_treffer(text, umschrift):
            grund = "a part of a reported finding in the other script"
        if not grund and any(x in c for x in _paare(teile) for c in chunks + buchstabiert):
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
# a dose or a clock time right after the keyword is not the number of the id ("Fall erhielt 500 mg", "Fall um 14:30")
_MASS_ZEIT = re.compile(r"\d+(?:[.,]\d+)?\s*(?:mg|µg|mcg|ml|mmol|kg|g|l|ie|i\.e\.|%|uhr|h)(?!\w)|\b\d{1,2}:\d{2}\b", re.I)


# Empfang 14:03/14:05: a date behind a birth keyword is always a date of birth, whatever the year. The regex bar knows
# only the dot form; ISO (1950-01-02) and slash (01/02/1950, 1/2/50) count here, but only behind such a keyword,
# so lab values and schemes like 1/2 stay free.
# H-B (pruef-9, Empfang 14:43): the birth keywords are a CLOSED list in six languages, compared on the folded text
# (_geb_falte: casefold, accents off, so Doğum = dogum): date of birth, DOB, D.O.B., birthdate, birth date, birthday
# (pruef-9 14:47), born, geb., geboren, Geburt...,
# *, doğum tarihi, d.t., ur., urodzony/urodzona, data urodzenia, дата рождения, род., д.р., дата народження, нар., д.н.
# Behind one every date form counts (dot, ISO, slash; month words: _MONATSDATUM).
_GEB = (r"(?:\bgeb\.?\s?-?\s?dat\b\.?|\bgeb\b\.?|\bgeboren\b|\bborn\b|\bdob\b|\bgeburt(?:sdatum|stag|sdat)?\b\.?|\*|\bdate\s+of\s+birth\b|\bd\.\s?o\.\s?b\b\.?"
        r"|\bbirth\s?date\b|\bbirthday\b|\bdogum\s+tarihi\b|\bd\.\s?t\.|\bur\.|\burodzon[ya]\b|\bdata\s+urodzenia\b"
        r"|\bдата\s+рождения\b|\bрод\.|\bд\.\s?р\.|\bдата\s+народження\b|\bнар\.|\bд\.\s?н\.)\W{0,5}(?:am\W{0,2})?")
_GEB_KENNWORT = re.compile(rf"(?i){_GEB}$")
# H1 (pruef-14, Empfang 16:06): day-month-year with a hyphen or another dash (U+2010-U+2015, U+2212) between the
# groups, year 4 or 2 digits ("geb. 03-04-1950", "DOB 03-04-50", "д.р. 03–04–1950"); only behind a birth keyword.
_STRICH = "\u2010-\u2015\u2212-"
_GEB_DATUM = re.compile(rf"(?i){_GEB}(?<![\d/-])(?:\d{{4}}-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}/\d{{1,2}}/(?:\d{{4}}|\d{{2}})"
                        rf"|\d{{1,2}}[{_STRICH}]\d{{1,2}}[{_STRICH}](?:\d{{4}}|\d{{2}})"
                        rf"|\d{{1,2}}\.\s?\d{{1,2}}\.\s?(?:\d{{4}}|\d{{2}}))(?![\d/-])")


# gauntlet bau-8 R1 Fund 2: a star (list bullet) counts as birth keyword only when no dose, unit or time follows the
# date ("* 10-12-14 IE", "* 1. März 20 mg", "* 14. Mai 10 Uhr", "* 1 May 10am" stay free; "* 03-04-50" holds).
_STERN_DOSIS = re.compile(r"\s*(?:mg|g|[µμ]g|mcg|ml|mmol|ie|i\.e\.|iu|e|tropfen|trpf|einheiten|units?|uhr|h|am|pm)(?![^\W_])")


def _geb_treffer(t: str) -> bool:
    """A birth date behind a birth keyword in the folded text t (_GEB_DATUM, _GEB_MONAT_JJ)?"""
    for rx in (_GEB_DATUM, _GEB_MONAT_JJ):
        for m in rx.finditer(t):
            if not (m.group(0).lstrip().startswith("*") and _STERN_DOSIS.match(t, m.end())):
                return True
    return False


def _geb_falte(s: str) -> str:
    """Fold for the birth keywords: casefold, combining marks off (Doğum -> dogum, İ -> i)."""
    return "".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(c))


def _hinter_geb(texte: tuple[str, ...], start: int) -> bool:
    """Does a birth keyword stand right before position start (30 characters) in one of the texts (same length)?"""
    return any(_GEB_KENNWORT.search(_geb_falte(t[max(0, start - 30):start])) for t in texte if t)



# H-C (pruef-9, Empfang 14:43): month words as a date form in DE EN TR PL RU UK, full, usual abbreviations and the
# inflected forms of a date (kwietnia, апреля, квітня). Day + month word + 4-digit year (3. April 1950, April 3, 1950,
# 3rd of April 1950, 3 kwietnia 1950). Same rule as for digit dates: up to today it counts, after today it is a
# deadline, except behind a birth keyword.
_MONATE_SPRACHEN = [  # per month: every form, lower case
    "januar jänner jan jän january ocak oca styczeń stycznia sty январь января янв січень січня січ",
    "februar feb february şubat şub luty lutego lut февраль февраля фев февр лютий лютого лют",
    "märz mär mrz march mar mart marzec marca март марта березень березня бер",
    "april apr nisan nis kwiecień kwietnia kwi апрель апреля квітень квітня кві квіт",
    "mai may mayıs maj maja май мая травень травня тра трав",
    "juni jun june haziran haz czerwiec czerwca cze июнь июня июн червень червня чер черв",
    "juli jul july temmuz tem lipiec lipca lip июль июля июл липень липня лип",
    "august aug ağustos ağu sierpień sierpnia sie август августа авг серпень серпня сер серп",
    "september sep sept eylül eyl wrzesień września wrz сентябрь сентября сен сент вересень вересня вер",
    "oktober okt october oct ekim eki październik października paź октябрь октября окт жовтень жовтня жов жовт",
    "november nov kasım kas listopad listopada lis ноябрь ноября ноя нояб листопад листопада лист",
    "dezember dez december dec aralık ara grudzień grudnia gru декабрь декабря дек грудень грудня груд",
]
_MONATSWORT = {}
for _nr, _formen in enumerate(_MONATE_SPRACHEN, 1):
    for _f in _formen.split():
        for _g in {_geb_falte(_f), _geb_falte(_f).replace("ı", "i")}:     # mayıs / mayis (look-alike table: ı -> i)
            assert _MONATSWORT.setdefault(_g, _nr) == _nr, _g
_MONAT_RE = "|".join(sorted(map(re.escape, _MONATSWORT), key=len, reverse=True))
_MONATSDATUM = re.compile(
    rf"(?<![\w.])(?P<t1>\d{{1,2}})(?:st|nd|rd|th)?\.?\s*(?:of\s+)?(?P<m1>{_MONAT_RE})\b\.?,?\s*(?P<j1>\d{{4}})(?!\d)"
    rf"|\b(?P<m2>{_MONAT_RE})\b\.?\s*(?P<t2>\d{{1,2}})(?:st|nd|rd|th)?\.?,?\s+(?P<j2>\d{{4}})(?!\d)")
# N5 (zweitblick-1, Empfang 16:28): behind a birth keyword also a 2-digit year ("geb. 14. Mai 64", "born 14 May 64")
_GEB_MONAT_JJ = re.compile(rf"{_GEB}\d{{1,2}}(?:st|nd|rd|th)?\.?\s*(?:of\s+)?(?:{_MONAT_RE})\b\.?,?\s*\d{{2}}(?!\d)")


def _monatsdatum(texte: tuple[str, ...]) -> bool:
    """H-C: a date with a month word that counts (up to today, or behind a birth keyword at any year)?"""
    heute = date.today()
    for t in {_geb_falte(x) for x in texte if x}:
        for m in _MONATSDATUM.finditer(t):
            tag, monat, jahr = (m["t1"], m["m1"], m["j1"]) if m["t1"] else (m["t2"], m["m2"], m["j2"])
            try:
                d = date(int(jahr), _MONATSWORT[monat], int(tag))
            except ValueError:
                continue                                         # 31 April, day 0: no date
            if d <= heute or _hinter_geb((t,), m.start()):
                return True
    return False


# M (pruef-14, Empfang 16:06): a dose scheme is no phone number ("Metformin 500-500-1000 mg", "400–600–800 mg",
# "Heparin 5000-7500-10000 IE s.c."). A digit run the phone rules found is free when a dose unit of the CLOSED list
# stands right behind it (at most one space: mg g µg mcg ml IE I.E. IU mmol, no letter or digit after the unit) AND
# no phone keyword stands in the 30 characters before it (DE EN TR PL RU UK, see _TEL_KENNWORT) AND it does not
# start with + or 00 ("+49 170 1234567 mg", "0049 170 1234567 IE", "Tel. 0170 1234567 mg" stay phone numbers).
_DOSIS_EINHEIT = re.compile(r" ?(?:(?i:mg|g|[µμ]g|mcg|ml|mmol)|IE|I\.E\.|IU)(?![^\W_])")
# compared on the folded text (_geb_falte: komórka = komorka) of the net's texts, which map look-alikes (Телефон is
# "Teлeфoн" there), so every keyword is listed as written and with the look-alike map; short ones as a whole word
# (tel, not Mittel / Hotel; тел, not тело), the others anywhere in a word (Diensthandy, Mobilnummer, телефона)
_TEL_KURZ = ["tel", "cep", "gsm", "kom", "mob", "cell", "тел", "моб"]
_TEL_LANG = ["telefon", "telephon", "phone", "handy", "mobil", "fax", "faks", "komork", "телефон", "мобил", "мобіл",
             "факс"]


def _tel_formen(woerter: list[str]) -> str:
    return "|".join(sorted({re.escape(f) for w in woerter for f in (w, w.translate(_HOMOGLYPHEN))}, key=len,
                           reverse=True))


_TEL_KENNWORT = re.compile(rf"(?<![^\W\d_])(?:{_tel_formen(_TEL_KURZ)})(?![^\W\d_])|{_tel_formen(_TEL_LANG)}")


def _dosis(text: str, start: int, ende: int) -> bool:
    """M: is the phone-rule match text[start:ende] a dose scheme (unit behind, no keyword before, no + / 00)?"""
    if not _DOSIS_EINHEIT.match(text, ende):
        return False
    kopf = text[start:ende].lstrip("( ")
    if kopf.startswith(("+", "00")) or "+" in text[max(0, start - 3):start]:
        return False
    # M2 (pruef-14 beleg14c U1-U10, Empfang 16:19): a dose scheme has digit groups of at most 5 digits, each
    # separator holds a dash or a slash ("400-600-800", "500 - 1000", "400 / 600"); a group of 6+ digits or a bare
    # space / dot separator is a phone number ("0170 1234567 mg", "030 12345678 mg", "0170/1234567 g").
    if any(len(g) > 5 for g in re.findall(r"\d+", kopf)):
        return False
    if any(not re.search(rf"[/{_STRICH}]", s) for s in re.findall(r"(?<=\d)\D+(?=\d)", kopf)):
        return False
    return not _TEL_KENNWORT.search(_geb_falte(text[max(0, start - 30):start]))


def _zaehlt(m: dict, rein: str = "", roh: str = "") -> bool:
    if m["art"] == "kennzeichen":
        if re.search(r"\d", m["text"]):
            return True
        # the keyword alone ("Rechnung Nummer", "Fallnummer"): the id stands behind it ("... 4711-0815-22").
        # >= 3 digits in the 20 characters after the keyword count, doses and clock times there do not.
        for t in re.finditer(re.escape(m["text"]), rein):
            nach = _MASS_ZEIT.sub(" ", rein[t.end():])[:20]
            if len(re.findall(r"\d", nach)) >= 3:
                return True
        return False
    if m["art"] == "telefon":                  # M: a dose scheme at every spot it stands is no phone number
        spots = list(re.finditer(re.escape(m["text"]), rein))
        return not spots or not all(_dosis(rein, t.start(), t.end()) for t in spots)
    if m["art"] == "geburtsdatum":
        # (a) behind a birth keyword always a date of birth, whatever the year (Empfang 14:03: "geb. 03.04.2095")
        if any(_hinter_geb((rein, roh), t.start()) for t in re.finditer(re.escape(m["text"]), rein)):
            return True
        # (b) else a date after today (to the day, pruef-7: "Termin am 03.12.2026") is a deadline, not a date of birth
        d, heute = datum_wert(m["text"]), date.today()
        return not (d and d[2] >= 1000 and (d[2], d[1], d[0]) > (heute.year, heute.month, heute.day))
    return True


# H2 (pruef-14, Empfang 16:06): the id may hold dots and any dash (U+2010-U+2015, U+2212) between its digits and may
# start with one letter, also followed by one such separator ("Patientennummer 881.234.56", "Kundennummer 881–234–56",
# "Versichertennummer A123.456.789", "Vertragsnr. B-77.123.450").
_NUMMER_WORT = re.compile(rf"(?i)\b(\w*)(?:nummer|number|nr)\b\.?\W{{0,3}}"
                          rf"((?:[a-z][ ./{_STRICH}]?)?\d[\d ./{_STRICH}]{{2,}}\d)")
# M2 (13:58): number words that name no person are no id in V7 (the qualifier before -nummer / -nr, written together,
# with a hyphen / dot, or as the word before "Nr."): drug, batch, room, article, order, page, version, billing codes.
# House, phone, patient, customer, insurance, case, file, invoice and contract numbers stay ids.
_KEINE_KENNUNG = {"pharmazentral", "pzn", "charge", "chargen", "zimmer", "raum", "artikel", "art", "bestell", "seite",
                  "seiten", "version", "versions", "icd", "ops", "goa", "ebm"}
_DIENSTRUF = {"116117", "112"}                      # medical on-call service and emergency number: nobody's number


# N2 (zweitblick-1, Empfang 16:28): a long run of digits, or of letters and digits, without spaces behind a CLOSED list
# of id keywords: IBAN, PESEL, Steuer-ID, Steuernummer, NHS (no. / number), member ID (pruef-16), TC Kimlik, Versicherten-
# nummer / Versicherten-ID ("PESEL 84051401234", "Steuer-ID 47036892816", "NHS no. 9434765919"). Long = 8 to 34
# letters / digits (dots, slashes, dashes between them allowed), at least 7 of them digits. Article, PZN and batch
# numbers have no such keyword and stay free. An IBAN also counts without a keyword: country code + 2 check digits +
# 11 to 30 letters / digits, upper case, written together or in groups of four ("DE89370400440532013000").
_ID_WORT = re.compile(rf"(?i)(?<![^\W\d_])(?:iban|pesel|steuer[\s{_STRICH}]?id|steuer[{_STRICH}]?(?:nummer|nr\b\.?)"
                      rf"|nhs|member\s?id|t\.?\s?c\.?\s?kimlik|tckn|versicherten[\s{_STRICH}]?(?:id|nummer|nr\b\.?))"
                      r"(?:\s*(?:no|nr|number|nummer|numarasi|numarası)\b\.?)?\W{0,3}"
                      rf"([a-z\d]+(?:[./{_STRICH}][a-z\d]+)*)(?![^\W_])")
_IBAN = re.compile(r"(?<![^\W_])[A-Z]{2}\d{2}(?:[A-Z\d]{11,30}|(?: [A-Z\d]{4}){2,7}(?: [A-Z\d]{1,3})?)(?![^\W_])")


def _id_lang(m: re.Match) -> bool:
    folge = re.sub(r"[^a-z\d]", "", m.group(1), flags=re.I)
    return 8 <= len(folge) <= 34 and sum(c.isdigit() for c in folge) >= 7


def _kennung(rein: str, m: re.Match) -> bool:
    """V7 match: is it a person's id (not a qualifier of _KEINE_KENNUNG, not a service number)?"""
    if re.sub(r"\D", "", m.group(2)) in _DIENSTRUF:
        return False
    wort = m.group(1)                              # "Zimmernummer"; else the word before: "ICD-10-Nummer", "Art.-Nr."
    if not wort:
        v = re.search(r"([\w.-]+?)[ .-]*$", rein[:m.start()])     # only spaces, dots, hyphens in between
        wort = v.group(1) if v else ""
    q = re.sub(r"[\d.\-]", "", unicodedata.normalize("NFKD", wort).encode("ascii", "ignore").decode().casefold())
    return q not in _KEINE_KENNUNG


def _ein_trenner(c: str) -> str:
    """ZT-Po-TEL (pruef-9): a non-letter non-digit whose NFKC form has several characters and no letter or digit is
    ONE separator. A repeated character or a spaced accent becomes its first character (U+2057 four primes -> one
    prime, U+2026 -> ".", U+203C -> "!", U+2A0C -> one integral, U+00A8 -> " "); a mixed form becomes a middle dot
    (U+2A74 "::=", U+2049 "!?"), so no ratio or clock-time guard reads a colon the text never had (bau-7 R1 Fund 4).
    The net counts separators after NFKC; without this one character in the input counted as up to four."""
    if c.isascii() or unicodedata.category(c)[0] in "LNMC":
        return c
    n = unicodedata.normalize("NFKC", c)
    if len(n) < 2 or any(x.isalnum() for x in n):
        return c
    return n[0] if n[0] == " " or len(set(n)) == 1 else "\u00b7"


def _wortzeichen(c: str) -> bool:
    """Letter or digit as written (L*, N*) or after NFKC (U+339E "mg", U+2103 "°C", U+20A8 "Rs", U+00BD "1⁄2")."""
    return c.isalnum() or any(x.isalnum() for x in unicodedata.normalize("NFKC", c))


def _luecken_zeichen(c: str) -> str:
    """One separator character as the number rules' guards should read it: ASCII as written, else _ein_trenner's
    form, else its one-character NFKC form (full-width "：" -> ":"), else the character itself."""
    if c.isascii():
        return c
    e = _ein_trenner(c)
    if e == c:
        n = unicodedata.normalize("NFKC", c)
        e = n if len(n) == 1 else c
    return "\u00b7" if e.isalnum() or e == "_" or len(e) != 1 else e


def _tel_text(s: str) -> str:
    """Empfang 15:36 (bau-7 R1 Fund 1, 4, 5): for the phone / digit-run rule a GAP between two digit groups is a run
    of at most 8 code points of which none is a letter or digit, neither as written (L*, Nd) nor after NFKC.
    A gap of 4 to 8 code points between two digits is written as ONE separator (a line break if it holds one, else
    a middle dot): a multi-code-point emoji (U+2764 U+FE0F, U+1F44D U+1F3FD, "#" U+FE0F U+20E3) is one gap, as the
    rule's three-separator limit was meant for what the reader sees. Shorter gaps keep their characters
    (_luecken_zeichen), longer ones stay too long. Letters and digits are NFKC-folded one by one, so a character
    that NFKC makes a letter (U+339E "mg", U+2103 "°C", U+20A8 "Rs") breaks the digit run like a letter: the dose
    series "100㎎, 200㎎, 400㎎" goes out, and so does "0170₨1234567" (known limit, schranke3 ZT-Sc/So-TEL)."""
    out, i = [], 0
    while i < len(s):
        if _wortzeichen(s[i]):
            out.append(s[i] if s[i].isascii() else unicodedata.normalize("NFKC", s[i]))
            i += 1
            continue
        j = i
        while j < len(s) and not _wortzeichen(s[j]):
            j += 1
        luecke = s[i:j]
        zwischen = (out and out[-1][-1:].isdecimal() and j < len(s)
                    and unicodedata.normalize("NFKC", s[j])[:1].isdecimal())
        if zwischen and 3 < len(luecke) <= 8:
            out.append("\n" if any(x in "\n\r" for x in luecke) else "\u00b7")
        else:
            out.extend(map(_luecken_zeichen, luecke))
        i = j
    return "".join(out)


def netz(hinaus: str) -> list[str]:
    """The regex bar over the outgoing text. Returns reasons (art only, never the value)."""
    from .detect import _NAME_TITEL, _TELEFON_GRUPPEN, _TELEFON_NETZ, RegexDetector
    roh = "".join(map(_ein_trenner, MARKE_LOCKER.sub(" x ", hinaus)))
    roh = keycap_falte(unicodedata.normalize("NFKC", roh))     # same length as rein (1:1 table)
    rein = roh.translate(_HOMOGLYPHEN)
    treffer = RegexDetector().check(rein).merkmale
    # an id needs a digit here ("in diesem Fall wurde" is not an id); the regex bar itself stays unchanged
    arten = sorted({m["art"] for m in treffer if _zaehlt(m, rein, roh)})
    if _NAME_TITEL.search(roh):                     # pruef-16: Cyrillic title and name ("пан Шевченко"); folding breaks it
        arten = sorted(set(arten) | {"name"})
    tel = _tel_text(keycap_falte(MARKE_LOCKER.sub(" x ", hinaus))).translate(_HOMOGLYPHEN)
    if any(not _dosis(tel, t.start(), t.end())                        # separators as written; M: dose scheme free
           for rx in (_TELEFON_NETZ, _TELEFON_GRUPPEN) for t in rx.finditer(tel)):
        arten = sorted(set(arten) | {"telefon"})
    if any(_geb_treffer(_geb_falte(t)) for t in (rein, roh)):              # DOB 01/02/1950
        arten = sorted(set(arten) | {"geburtsdatum"})
    if _monatsdatum((rein, roh)):                                     # H-C: born April 3, 1950; ur. 3 kwietnia 1950
        arten = sorted(set(arten) | {"geburtsdatum"})
    if any(_kennung(rein, m) for m in _NUMMER_WORT.finditer(rein)):   # V7: Kundennummer 88123456 (M2: not PZN)
        arten = sorted(set(arten) | {"kennzeichen"})
    if any(map(_id_lang, _ID_WORT.finditer(rein))) or _IBAN.search(rein):   # N2: PESEL 84051401234, IBAN DE89...
        arten = sorted(set(arten) | {"kennzeichen"})
    return [f"safety net: the regex bar found a {a} the model did not report: kept inside" for a in arten]
