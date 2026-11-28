# PRUEFLING: core/endpruefung.py, core/gate.py
"""Door findings pruef-7 at 0056814 (gauntlet-high/angriffe/regeln2.py, schranke2.py; decisions Empfang 14:11/14:14),
one block per point: H2 apostrophe parts, H3 particle in the outgoing text, NFC and combining marks, allow list
(Co/Cn, µ in a Latin word, Ossetian), whole words across word boundaries. Invented data only."""
import unicodedata

import pytest

from core.detect import Verdict
from core.endpruefung import reste
from core.gate import check


class Fix:
    source = "fix"

    def __init__(self, merk, e="bereinigt"):
        self.merk, self.e = merk, e

    def check(self, text):
        return Verdict(self.e, self.merk, "", True, 0.0, "fix")


def M(t, a="name", p=1):
    return {"text": t, "art": a, "person": p}


def n(s):
    return unicodedata.normalize("NFKC", s).casefold()


# --- 1. H2: parts before and after an apostrophe (>= 3 letters) count as name parts, besides the whole --------------
APOSTROPH_LECK = [
    ("R2-26", "Herr Sean O'Neil, 40, Gicht. Neil ruft morgen an.", [M("Sean O'Neil")], "neil ruft"),
    ("AP1", "Herr Sean O’Neil, 40, Gicht. Neil ruft morgen an.", [M("Sean O’Neil")], "neil ruft"),
    ("AP2", "Frau Mia D'Arcy, Fieber. Rueckruf an Arcy bitte.", [M("Mia D'Arcy")], "arcy bitte"),
    ("AP3", "Herr Sean O'Neil, 40, Gicht. Neils Frau ruft an.", [M("Sean O'Neil")], "neils"),
    ("AP4", "Herr Gʻulom Karimov, Fieber. Gulom ruft an.", [M("Gʻulom Karimov")], "gulom"),
]


@pytest.mark.parametrize("fid,text,merk,verboten", APOSTROPH_LECK, ids=[c[0] for c in APOSTROPH_LECK])
def test_apostrophe_part_never_leaves(fid, text, merk, verboten):
    r = check(text, Fix(merk), netz=False)
    assert n(verboten) not in n(r.hinaus), r.hinaus


APOSTROPH_FREI = [  # the whole still counts, a 1-2 letter piece (O, D) does not block on its own
    ("AF1", "Herr [NAME_1] hat Gicht. O ja, das war gut.", [M("Sean O'Neil")]),
    ("AF2", "Der Befund ist da, d. h. alles gut.", [M("Mia D'Arcy")]),
]


@pytest.mark.parametrize("fid,text,merk", APOSTROPH_FREI, ids=[c[0] for c in APOSTROPH_FREI])
def test_apostrophe_short_piece_stays_free(fid, text, merk):
    assert reste(text, merk) == []


def test_apostrophe_whole_still_counts():
    assert reste("Rueckruf an ONeil morgen.", [M("Sean O'Neil")])
