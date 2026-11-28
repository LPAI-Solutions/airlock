# PRUEFLING: core/endpruefung.py (netz)
"""Safety net: a separator that NFKC spells as several characters (pruef-9 schranke3 ZT-Po-TEL, Soll dicht).
The net compares after NFKC; U+2057 QUADRUPLE PRIME becomes four primes, U+2A0C four integrals, U+203C two "!",
so one separator in the input counted as up to four and a phone number with it went out ("0170⁗1234567"), while
the same number with one prime is held. Now a non-letter non-digit whose NFKC form has several characters and no
letter or digit counts as ONE separator (its first character). Separators that NFKC turns into letters (U+20A8 "Rs",
U+2100 "a/c") are no part of this rule. The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


LECK = [  # every case is held when the separator is the single first character of its NFKC form
    "Tel 0170⁗1234567, Rueckruf bitte?",          # Po: quadruple prime
    "Tel 0170⨌1234567, Rueckruf bitte?",          # Sm: quadruple integral
    "Tel 0170 ‼ 1234567, Rueckruf bitte?",        # Po: double exclamation between spaces
    "Tel 0170 … 1234567, Rueckruf bitte?",        # Po: ellipsis between spaces
    "Tel. 600⁗123⁗456, prosze oddzwonic.",   # digit run in three groups
]


@pytest.mark.parametrize("text", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_trenner_nfkc_ein_zeichen(text):
    assert any("telefon" in g for g in netz(text)), netz(text)
    r = check(text, Nichts())
    assert r.entscheidung == "bleibt" and r.hinaus == "", (r.entscheidung, r.warnungen)


FREI = [
    "Na ja… 3 Tabletten am Tag, dann sehen wir weiter.",
    "Bitte‼ Kontrolle in 2 Wochen.",
    "Gelenk 20″ gebeugt, Kontrolle 2026.",
]


@pytest.mark.parametrize("text", FREI, ids=[f"F{i}" for i in range(len(FREI))])
def test_trenner_nfkc_kostet_nichts(text):
    assert netz(text) == []
    assert check(text, Nichts()).entscheidung == "frei"
