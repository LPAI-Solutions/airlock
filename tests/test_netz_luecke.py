# PRUEFLING: core/endpruefung.py (netz: _tel_text, _ein_trenner)
"""Gap rule (Empfang 15:36, bau-7 Gauntlet R1 Fund 1, 4, 6): in the phone / digit-run rule a gap between two digit
groups is a run of at most 8 code points of which none is a letter or digit, as written or after NFKC. A
multi-code-point emoji (U+FE0F presentation selector, skin tone U+1F3FB-1F3FF, ZWJ sequence, "#" U+FE0F U+20E3) is
one gap; U+2A74 (NFKC "::=") is one separator that no ratio / clock guard reads as a colon. Plus the two cases that
kill mutant MB (the fold _ein_trenner removed from the main path of netz()). The model (stand-in) reports nothing.
Invented data only. Same cases as tests/rot_test_netz_luecke.sh."""
import pytest

from core.detect import Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


BLEIBT = [
    ("Tel 0170 ❤️ 1234567, Rueckruf?", "telefon"),
    ("Tel 0170 ☎️ 1234567, Rueckruf?", "telefon"),
    ("Tel 0170 ▪️ 1234567, Rueckruf?", "telefon"),
    ("Tel 0170 ✔️ 1234567", "telefon"),
    ("Tel 0170 ➡️ 1234567", "telefon"),
    ("Tel 0170 👍🏽 1234567", "telefon"),
    ("Tel 0170 #️⃣ 1234567", "telefon"),
    ("Tel 0170❤️❤️1234567", "telefon"),
    ("Tel. 600 ❤️ 123 ❤️ 456, prosze.", "telefon"),
    ("Tel 0170 👨‍👩‍👧 1234567", "telefon"),
    ("Tel. 600⩴123⩴456, prosze.", "telefon"),
    ("Tel (0⩴30) 1234567", "telefon"),
    ("Tel 030⩴12⩴05⩴67 bitte", "telefon"),
    ("Kundennummer 881¨234¨56, bitte pruefen.", "kennzeichen"),     # mutant MB goes free
]


@pytest.mark.parametrize("text,art", BLEIBT, ids=[f"B{i}" for i in range(len(BLEIBT))])
def test_luecke_bleibt(text, art):
    assert any(art in g for g in netz(text)), netz(text)
    r = check(text, Nichts())
    assert r.entscheidung == "bleibt" and r.hinaus == "", (r.entscheidung, r.warnungen)


HINAUS = [
    "Termin 03…12…2027 bitte",                  # mutant MB holds it (deadline only seen after the fold)
    "Danke ❤️ bis 2 Wochen, Zimmer 3.",
    "Termin 14:30 👍🏽 passt, 2 Tabletten.",
    "Tel 0170 ❤️❤️❤️❤️ 1234567",                # gap of 10 code points: longer than 8, no number
]


@pytest.mark.parametrize("text", HINAUS, ids=[f"H{i}" for i in range(len(HINAUS))])
def test_luecke_kostet_nichts(text):
    assert netz(text) == [], netz(text)
    assert check(text, Nichts()).entscheidung == "frei"
