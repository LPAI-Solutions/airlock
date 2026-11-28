# PRUEFLING: core/endpruefung.py (netz, norm)
"""Keycap digits (pruef-9 Gauntlet R1 Fund 1 HOCH, Empfang): a digit followed by U+FE0F and U+20E3 ("0️⃣1️⃣7️⃣0️⃣",
emoji, allowed by the script bar) is folded to the plain digit BEFORE every number rule, in the safety net and in the
final check. Also the keycap without U+FE0F ("0⃣") and U+FE0F alone after a digit. Without the fold every keycap
digit is a group of its own: the separators in a gap grow by two (0170 / 1234567: five, the rule takes three),
groups of one digit look like a dose scheme, a date is no date, and \\w breaks inside an e-mail or an id. The model
(stand-in) reports nothing, or the plain value. Invented data only."""
import pytest

from core.detect import Verdict
from core.endpruefung import netz, reste
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


def kc(s, art="fv"):
    nach = {"fv": "️⃣", "k": "⃣", "v": "️"}[art]
    return "".join(c + nach if c.isdigit() else c for c in s)


LECK = [  # (plain text, the art the net must find); every case is held in its plain form already
    ("Tel 0170 / 1234567, Rueckruf bitte?", "telefon"),
    ("Тел. 8 (912) 345-67-89, перезвоните.", "telefon"),
    ("Kundennummer 88123456, bitte pruefen.", "kennzeichen"),
    ("Mail an anna.berg97@beispiel.de geht raus.", "email"),
    ("born 1950-04-03, seen today.", "geburtsdatum"),
]
ARTEN = ("fv", "k", "v")


@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("text,was", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_keycap_netz_findet_wie_klartext(text, was, art):
    assert any(was in g for g in netz(text)), netz(text)
    assert any(was in g for g in netz(kc(text, art))), netz(kc(text, art))


@pytest.mark.parametrize("text,was", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_keycap_tuer_haelt(text, was):
    r = check(kc(text), Nichts())
    assert r.entscheidung == "bleibt" and r.hinaus == "", (r.entscheidung, r.warnungen)


FREI = [  # no number of a person: the plain form leaves, the keycap form too
    "Termin am 03.12.2027, bitte vormerken.",
    "Schema 1-0-1 weiter, Kontrolle in 2 Wochen.",
    "Zimmer 3, Etage 2.",
]


@pytest.mark.parametrize("text", FREI, ids=[f"F{i}" for i in range(len(FREI))])
def test_keycap_kostet_nichts(text):
    assert netz(text) == []
    r = check(kc(text), Nichts())
    assert r.entscheidung == "frei" and r.hinaus == kc(text), r.warnungen


def test_keycap_endpruefung_datum_andere_reihenfolge():
    """Final check: the reported date in another order, written as keycaps, is still the date."""
    g = reste(f"Kontrolle {kc('1950-04-03')} ok", [{"text": "03.04.1950", "art": "geburtsdatum"}])
    assert any("date" in x for x in g), g


def test_keycap_endpruefung_klartext_unveraendert():
    assert reste("Kontrolle 1950-04-03 ok", [{"text": "03.04.1950", "art": "geburtsdatum"}])
    assert reste("Kontrolle morgen ok", [{"text": "03.04.1950", "art": "geburtsdatum"}]) == []
