# PRUEFLING: core/endpruefung.py (netz, _tel_text)
"""Safety net, phone / digit-run rule only (Empfang 15:36, replaces the 15:17 rule of b09e7ce): a GAP between two digit
groups is a run of at most 8 code points of which none is a letter or digit, neither as written (L*, Nd) nor after
NFKC. A character that NFKC turns into letters (U+20A8 "Rs", U+2100 "a/c", U+339F "mm2", U+2116 "No", U+2122 "TM",
U+339E "mg", U+2103 "°C") counts like a letter and breaks the digit run. Consequence, documented as known limit
"2 of 30" (pruef-9 schranke3 ZT-Sc-TEL, ZT-So-TEL): "0170₨1234567" goes out; in return a dose series written with
unit characters ("100㎎, 200㎎, 400㎎") goes out like its spelled form "100mg, 200mg, 400mg" (bau-7 R1 Fund 5).
The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


GRENZE = [  # known limit "2 of 30": goes out, as the rule says
    "Tel 0170₨1234567, Rueckruf bitte?",          # Sc: rupee sign, NFKC "Rs"
    "Tel 0170℀1234567, Rueckruf bitte?",          # So: account of, NFKC "a/c"
    "Tel 0170㎟1234567, Rueckruf bitte?",          # So: square mm, NFKC "mm2"
    "Tel 0170№1234567, Rueckruf bitte?",          # So: numero sign, NFKC "No"
    "Tel. 600™123™456, prosze oddzwonic.",        # digit run in three groups, trade mark sign "TM"
]


@pytest.mark.parametrize("text", GRENZE, ids=[f"G{i}" for i in range(len(GRENZE))])
def test_nfkc_buchstabe_bricht_die_ziffernfolge_known_limit(text):
    assert netz(text) == [], netz(text)
    assert check(text, Nichts()).entscheidung == "frei"


FREI = [
    "Zimmer № 12, Temperatur 38,5 ℃, Kontrolle morgen.",
    "Raum №3 bei 21℃, Geraet XY™ seit 2019.",
    "Salbe™ 2 x taeglich, Fieber 39 ℃ am Abend.",
    "Dosis 1½ Tabletten, Kontrolle in 2 Wochen.",
    "Tabletten 100㎎, 200㎎, 400㎎ im Wechsel, Kontrolle in 2 Wochen.",
    "Tabletten 100mg, 200mg, 400mg im Wechsel, Kontrolle in 2 Wochen.",
    "Tabletten 100 ㎎, 200 ㎎, 400 ㎎ im Wechsel.",
    "Dosis 500㎎ 250㎎ 125㎎ ausschleichen.",
    "Saft 100㎖, 200㎖, 400㎖ taeglich.",
    "Gewicht 120㎏, 118㎏, 117㎏ seit Mai.",
    "Wohnflaeche 120㎡ 135㎡ 150㎡ im Angebot.",
    "Lagerung 125℃ 130℃ 135℃ getestet.",
    "Modelle 300™ 400™ 500™ im Lager",
    "Messung 120½ 118½ 117½ cm.",
]


@pytest.mark.parametrize("text", FREI, ids=[f"F{i}" for i in range(len(FREI))])
def test_trenner_vor_nfkc_kostet_nichts(text):
    assert netz(text) == []
    assert check(text, Nichts()).entscheidung == "frei"


LECK = [  # separators that stay separators after NFKC: still held
    "Tel 0170·1234567, Rueckruf bitte?",
    "Tel 0170 – 1234567, Rueckruf bitte?",
    "Tel 0170⁗1234567, Rueckruf bitte?",          # one quadruple prime = one separator (ZT-Po-TEL)
    "Tel. 600‼123‼456, prosze oddzwonic.",
    "Gewicht 120… 118… 117… sinkt.",             # "…" is no letter: a digit run in three groups (documented hold)
]


@pytest.mark.parametrize("text", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_trenner_ohne_buchstabe_haelt(text):
    assert any("telefon" in g for g in netz(text)), netz(text)
    r = check(text, Nichts())
    assert r.entscheidung == "bleibt" and r.hinaus == "", (r.entscheidung, r.warnungen)
