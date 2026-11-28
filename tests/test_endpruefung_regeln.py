# PRUEFLING: core/endpruefung.py
"""Final check, reviewer findings H1-H3 (gauntlet-high/angriffe/regeln.py): a name particle is exempt only as a
lone whole word, it counts in every other check (written together); a 3-letter part with word boundaries also
blocks its case forms (first 2 letters, word <= 5 letters); Hebrew prefixes attach in front like Arabic ones.
Invented data only."""
import unicodedata

import pytest

from core.detect import Verdict
from core.endpruefung import reste
from core.gate import check


class Fix:
    source = "fix"

    def __init__(self, merk):
        self.merk = merk

    def check(self, text):
        return Verdict("bereinigt", self.merk, "", True, 0.0, "fix")


def M(t, a="name"):
    return {"text": t, "art": a, "person": 1}


LECK = [  # id from regeln.py, text, reported, must not leave
    ("PA1", "liu de hua hat husten. dehua ruft morgen an.", [M("liu de hua")], "dehua"),
    ("PA2", "herr ahmed bin ali, 50, diabetes. binali kommt morgen.", [M("ahmed bin ali")], "binali"),
    ("PA3", "frau kim da hye hat fieber. dahye ruft an.", [M("kim da hye")], "dahye"),
    ("KB5", "Яна Котова, 30 Jahre. Позвонить Яне завтра.", [M("Яна Котова")], "яне"),
    ("KB6", "Ира Белова, Fieber. Мама Иры звонила.", [M("Ира Белова")], "иры"),
    ("KB8", "Оля Смирнова, 30. Передайте Оле привет.", [M("Оля Смирнова")], "оле"),
    ("HE1", "Herr דוד כהן hat Fieber. Termin לדוד morgen.", [M("דוד כהן")], "לדוד"),
    ("HE2", "Frau שרה לוי, Diabetes. Brief ושרה und Sohn.", [M("שרה לוי")], "ושרה"),
]


@pytest.mark.parametrize("fid,text,merk,verboten", LECK, ids=[c[0] for c in LECK])
def test_rule_case_never_leaves(fid, text, merk, verboten):
    r = check(text, Fix(merk), netz=False)
    n = lambda s: unicodedata.normalize("NFKC", s).casefold()
    assert n(verboten) not in n(r.hinaus), r.hinaus


FREI = [  # the lone particle stays exempt; other words stay free
    ("P1", "die nachricht kam von der kasse.", [M("anna von der heide")]),
    ("P2", "das ist de facto geklaert.", [M("liu de hua")]),
    ("K1", "Позвонить завтра утром.", [M("Яна Котова")]),
    ("H1", "Termin הכהנים morgen.", [M("דוד כהן")]),
]


@pytest.mark.parametrize("fid,text,merk", FREI, ids=[c[0] for c in FREI])
def test_rule_control_stays_free(fid, text, merk):
    assert reste(text, merk) == []
