"""The swap. The model only points; this module does the replacing and the way back.

mask(text, merkmale) -> Masked: outgoing text with markers like ⟦NAME_1⟧ plus the mapping.
restore(answer, masked) -> Restored: the cloud answer with the real values back in, plus warnings.

Guarantees (each one has tests in tests/test_markers.py):
- every finding must appear verbatim in the original, otherwise it is rejected with a warning;
- the same person gets the same marker, also across spelling variants, typos and inflection;
- other occurrences of a marked name in the text are masked too (lower case, genitive, etc.);
- on the way back every marker is counted: not exactly once -> warning; unknown marker -> warning;
  marker format damaged by the cloud ([[NAME_1]], ⟦ name 1 ⟧) -> still restored, with a warning.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

ARTEN = ("name", "geburtsdatum", "adresse", "telefon", "email", "kennzeichen", "sonstiges")
LABEL = {"name": "NAME", "geburtsdatum": "DOB", "adresse": "ADDRESS", "telefon": "PHONE",
         "email": "EMAIL", "kennzeichen": "ID", "sonstiges": "OTHER"}
LABEL_ZU_ART = {v: k for k, v in LABEL.items()}
AUF, ZU = "⟦", "⟧"
TITEL = {"frau", "herr", "herrn", "hr", "fr", "dr", "prof", "mr", "mrs", "ms", "miss",
         "schwester", "pfleger", "nurse", "sister", "familie", "fam"}
GENITIV = ("'s", "’s", "s'", "s’", "'", "’", "s")
# Tolerant marker pattern for the way back: ⟦NAME_1⟧, [[NAME_1]], ⟦ name 1 ⟧, [NAME-1] ...
MARKE_LOCKER = re.compile(r"(⟦|\[\[?)\s*(" + "|".join(LABEL.values()) + r")[\s_\-]?(\d{1,3})\s*(⟧|\]\]?)",
                          re.IGNORECASE)


def marke(label: str, n: int) -> str:
    return f"{AUF}{label}_{n}{ZU}"


def falte(s: str) -> str:
    """Fold for comparison: lower case, umlauts as ae/oe/ue/ss, accents removed."""
    s = s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def _tokens(s: str) -> list[str]:
    return [t for t in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", s)]


def _name_tokens(s: str) -> list[str]:
    return [t for t in _tokens(s) if falte(t).rstrip(".") not in TITEL]


def _ohne_genitiv(t: str) -> str:
    for suf in GENITIV:
        if len(t) - len(suf) >= 3 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def _lev1(a: str, b: str) -> bool:
    """Edit distance <= 1."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    for i in range(len(b)):
        if a == b[:i] + b[i + 1:]:
            return True
    return False


def _tok_gleich(a: str, b: str) -> bool:
    fa, fb = falte(a), falte(b)
    if fa == fb:
        return True
    ga, gb = falte(_ohne_genitiv(a)), falte(_ohne_genitiv(b))
    if fa == gb or ga == fb or ga == gb:
        return True
    # one typo, only for longer tokens (Meier/Meyer, Schmidt/Schmitt)
    return min(len(fa), len(fb)) >= 5 and _lev1(fa, fb)


def _namen_passen(kurz: str, lang: str) -> bool:
    """Every name token of the shorter form has an equal token in the longer form."""
    tk, tl = _name_tokens(kurz), _name_tokens(lang)
    if not tk or not tl:
        return False
    if len(tk) > len(tl):
        tk, tl = tl, tk
    return all(any(_tok_gleich(a, b) for b in tl) for a in tk)


def _wert_norm(art: str, s: str) -> str:
    if art in ("telefon", "kennzeichen", "geburtsdatum") and re.search(r"\d", s):
        return re.sub(r"\D", "", s)
    return re.sub(r"\s+", " ", falte(s)).strip()


@dataclass
class Fund:
    text: str
    art: str
    person: object = None
    marke: str = ""


@dataclass
class Masked:
    original: str
    hinaus: str
    funde: list[Fund]
    zuordnung: dict[str, str]          # marker -> value put back on the way home
    spannen: list[tuple[int, int, str]] = field(default_factory=list)   # (start, end, marker) in original
    warnungen: list[str] = field(default_factory=list)


@dataclass
class Restored:
    text: str
    warnungen: list[str]
    zaehlung: dict[str, int]


def pruefe_funde(text: str, merkmale) -> tuple[list[Fund], list[str]]:
    """Schema + verbatim check. Returns accepted findings and warnings."""
    funde, warn = [], []
    if not isinstance(merkmale, list):
        return [], ["findings are not a list: ignored"]
    for m in merkmale:
        if not isinstance(m, dict) or not isinstance(m.get("text"), str) or not m["text"].strip():
            warn.append("finding without text: ignored")
            continue
        t = m["text"].strip()
        art = m.get("art") if m.get("art") in ARTEN else "sonstiges"
        if m.get("art") not in ARTEN:
            warn.append(f"unknown type {m.get('art')!r}: treated as sonstiges")
        if t not in text:
            warn.append(f"finding not found verbatim in the input ({LABEL[art]}): ignored")
            continue
        funde.append(Fund(t, art, m.get("person")))
    return funde, warn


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

    namen = [i for i, f in enumerate(funde) if f.art == "name"]
    # 1. same explicit person number among names
    for a in namen:
        for b in namen:
            if a < b and funde[a].person is not None and funde[a].person == funde[b].person:
                vereine(a, b)
    # 2. spelling variants. Full match (same number of name tokens, each equal up to case, umlaut
    #    spelling, genitive or one typo) always merges. A partial match ("Müller" inside "Erika Müller")
    #    merges only if it fits exactly one person: mother and daughter sharing a surname stay apart.
    for a in namen:
        for b in namen:
            if a < b and len(_name_tokens(funde[a].text)) == len(_name_tokens(funde[b].text)) \
                    and _namen_passen(funde[a].text, funde[b].text):
                vereine(a, b)
    for k in namen:
        nk = len(_name_tokens(funde[k].text))
        treffer = {wurzel(c) for c in namen if len(_name_tokens(funde[c].text)) > nk
                   and _namen_passen(funde[k].text, funde[c].text)}
        if len(treffer) == 1:
            vereine(k, next(iter(treffer)))
    # 3. other types: same normalized value; a date of birth also by same person
    andere = [i for i, f in enumerate(funde) if f.art != "name"]
    for a in andere:
        for b in andere:
            if a < b and funde[a].art == funde[b].art:
                fa, fb = funde[a], funde[b]
                if _wert_norm(fa.art, fa.text) == _wert_norm(fb.art, fb.text):
                    vereine(a, b)
                elif fa.art == "geburtsdatum" and fa.person is not None and fa.person == fb.person:
                    vereine(a, b)
    gruppen: dict[int, list[Fund]] = {}
    for i, f in enumerate(funde):
        gruppen.setdefault(wurzel(i), []).append(f)
    # stable order: first appearance in the finding list
    return list(gruppen.values())


def _rueckform(gruppe: list[Fund]) -> str:
    """Value that comes back home for a marker: the fullest form, without title and genitive."""
    if gruppe[0].art != "name":
        return max(gruppe, key=lambda f: len(f.text)).text
    best = max(gruppe, key=lambda f: (len(_name_tokens(f.text)), len(f.text)))
    toks = _name_tokens(best.text)
    if toks:
        toks[-1] = _ohne_genitiv(toks[-1]) if any(
            falte(_ohne_genitiv(toks[-1])) == falte(t) for f in gruppe for t in _name_tokens(f.text)
        ) or toks[-1].endswith(("'s", "’s")) else toks[-1]
        return " ".join(toks)
    return best.text


def _schreibweisen(t: str) -> set[str]:
    """Müller -> {Müller, Mueller}; Mueller -> {Mueller, Müller}."""
    aus = {t}
    hin = [("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")]
    a = t
    for x, y in hin:
        a = a.replace(x, y).replace(x.upper(), y.capitalize())
    aus.add(a)
    b = t
    for x, y in hin[:3]:
        b = b.replace(y, x).replace(y.capitalize(), x.upper())
    aus.add(b)
    return aus


def _genitiv_abziehen(text: str, start: int, end: int, basen: set[str]) -> int:
    """Keep the genitive ending outside the marker ("Müllers" -> "⟦NAME_1⟧s") when the base form
    is a known token of the same person. Returns the new end."""
    wort = text[start:end]
    for suf in GENITIV:
        if wort.endswith(suf) and len(wort) - len(suf) >= 3:
            letzt = _tokens(wort[: -len(suf)])
            if letzt and falte(letzt[-1]) in basen:
                return end - len(suf)
    return end


def _titel_abziehen(text: str, start: int, end: int) -> int:
    """Keep 'Frau'/'Herrn' outside the marker: returns the new start."""
    teil = text[start:end]
    m = re.match(r"((?:[^\W\d_]+\.?\s+))", teil)
    while m and falte(m.group(1).strip().rstrip(".")) in TITEL and len(teil) > len(m.group(1)):
        start += len(m.group(1))
        teil = text[start:end]
        m = re.match(r"((?:[^\W\d_]+\.?\s+))", teil)
    return start


def mask(text: str, merkmale) -> Masked:
    warn: list[str] = []
    if AUF in text or ZU in text:
        text_sauber = text.replace(AUF, "[").replace(ZU, "]")
        warn.append("input contained marker brackets: replaced by plain brackets")
    else:
        text_sauber = text
    funde, w = pruefe_funde(text_sauber, merkmale)
    warn += w
    gruppen = _gruppen(funde)
    zaehler: dict[str, int] = {}
    zuordnung: dict[str, str] = {}
    kandidaten: list[tuple[int, int, str]] = []
    for g in gruppen:
        label = LABEL[g[0].art]
        zaehler[label] = zaehler.get(label, 0) + 1
        mk = marke(label, zaehler[label])
        zuordnung[mk] = _rueckform(g)
        basen = {falte(t) for f in g for t in _name_tokens(f.text)} if g[0].art == "name" else set()
        for f in g:
            f.marke = mk
            for m in re.finditer(re.escape(f.text), text_sauber):
                s, e = m.start(), m.end()
                if f.art == "name":
                    s = _titel_abziehen(text_sauber, s, e)
                    e = _genitiv_abziehen(text_sauber, s, e, basen)
                kandidaten.append((s, e, mk))
        if g[0].art == "name":
            # propagate: other occurrences of the same name tokens (case-insensitive, with genitive)
            formen = {t for f in g for t in _name_tokens(f.text) if len(_ohne_genitiv(t)) >= 3}
            for t in formen:
                for basis in _schreibweisen(_ohne_genitiv(t)):
                    muster = re.compile(r"(?<![\w⟦])" + re.escape(basis) + r"(?:'s|’s|s|'|’)?(?!\w)",
                                        re.IGNORECASE)
                    for m in muster.finditer(text_sauber):
                        e = _genitiv_abziehen(text_sauber, m.start(), m.end(), basen | {falte(basis)})
                        kandidaten.append((m.start(), e, mk))
    # longest spans first, no overlaps
    kandidaten.sort(key=lambda k: (-(k[1] - k[0]), k[0]))
    belegt: list[tuple[int, int, str]] = []
    for s, e, mk in kandidaten:
        if all(e <= bs or s >= be for bs, be, _ in belegt):
            belegt.append((s, e, mk))
    belegt.sort()
    teile, pos = [], 0
    for s, e, mk in belegt:
        teile.append(text_sauber[pos:s])
        teile.append(mk)
        pos = e
    teile.append(text_sauber[pos:])
    return Masked(text, "".join(teile), funde, zuordnung, belegt, warn)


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
    if AUF in text or ZU in text:
        warn.append("answer still contains marker brackets after restoring")
    return Restored(text, warn, zaehlung)
