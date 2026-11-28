# PRUEFLING: core/endpruefung.py (netz)
"""Safety net, phone / digit-run rule only (Empfang 15:17): a separator is every character that in the ORIGINAL text
(before NFKC) is neither a letter (L*) nor a decimal digit (Nd), whatever NFKC makes of it. U+20A8 (NFKC "Rs"),
U+2100 ("a/c"), U+339F ("mm2") and relatives turned into letters or digits after NFKC, so the phone rules saw no
separator there and "0170₨1234567" went out (pruef-9 schranke3 ZT-Sc-TEL, ZT-So-TEL). Nothing else changes:
№, ℃, ™ in running text stay free. The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


LECK = [
    "Tel 0170₨1234567, Rueckruf bitte?",          # Sc: rupee sign, NFKC "Rs"
    "Tel 0170℀1234567, Rueckruf bitte?",          # So: account of, NFKC "a/c"
    "Tel 0170㎟1234567, Rueckruf bitte?",          # So: square mm, NFKC "mm2"
    "Tel 0170№1234567, Rueckruf bitte?",          # So: numero sign, NFKC "No"
    "Tel. 600™123™456, prosze oddzwonic.",   # digit run in three groups, trade mark sign "TM"
]


@pytest.mark.parametrize("text", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_trenner_vor_nfkc(text):
    assert any("telefon" in g for g in netz(text)), netz(text)
    r = check(text, Nichts())
    assert r.entscheidung == "bleibt" and r.hinaus == "", (r.entscheidung, r.warnungen)


FREI = [
    "Zimmer № 12, Temperatur 38,5 ℃, Kontrolle morgen.",
    "Raum №3 bei 21℃, Geraet XY™ seit 2019.",
    "Salbe™ 2 x taeglich, Fieber 39 ℃ am Abend.",
    "Dosis 1½ Tabletten, Kontrolle in 2 Wochen.",
]


@pytest.mark.parametrize("text", FREI, ids=[f"F{i}" for i in range(len(FREI))])
def test_trenner_vor_nfkc_kostet_nichts(text):
    assert netz(text) == []
    assert check(text, Nichts()).entscheidung == "frei"
