# PRUEFLING: core/endpruefung.py
"""Safety net, reviewer finding B3-F3 (gauntlet-high/angriffe/familien.py R1-R4): the regex bar finds only the
keyword ("Rechnung Nummer", "Fallnummer"), _zaehlt dropped it for lack of a digit, the id behind it went out.
Now >= 3 digits in the 20 characters after the keyword keep the text inside; doses and clock times there do not.
The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    source = "fix"

    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


BLEIBT = [  # R1-R4-like, invented: the keyword alone matches, the digits stand behind it
    "Rechnung Nummer 5812-0399-17, wird das erstattet?",
    "Fallnummer 2031-0442: gilt die Ueberweisung noch?",
    "Akte Nummer 66193 bitte pruefen, Befund fehlt.",
    "Case number 77310-XY, please check the lab values.",
    "Rechnung Nummer lautet 4 4 1 9, bitte pruefen.",
]


@pytest.mark.parametrize("text", BLEIBT)
def test_kennung_hinter_schluesselwort_bleibt(text):
    r = check(text, Nichts())
    assert not r.hinaus, r.hinaus
    assert any("kennzeichen" in w for w in netz(text))


FREI = [  # counter-check: free today, free after the fix
    "In diesem Fall wurde das Rezept abgelehnt. Was tun?",
    "Rechnung Nummer folgt per Post, wie lange dauert das?",
    "Case number unknown, please advise.",
    "In diesem Fall erhielt sie 500 mg Metformin, reicht das?",
    "Fall erhielt 2,5 mg/kg und 1000 mg, ist das zu viel?",
    "Akte kommt morgen um 14:30 Uhr, passt das?",
    "Der Fall wurde um 9 Uhr und 17 Uhr besprochen.",
]


@pytest.mark.parametrize("text", FREI)
def test_ohne_ziffern_nach_dem_wort_bleibt_frei(text):
    assert not any("kennzeichen" in w for w in netz(text)), netz(text)
    r = check(text, Nichts())
    assert r.hinaus, r.warnungen
