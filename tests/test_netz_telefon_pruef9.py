# PRUEFLING: core/detect.py
"""Safety net: phone numbers (pruef-9 H-A, Empfang 14:43). The regex bar wanted a national 0 and only space, "/"
and "-" between the digit groups: "0170–1234567", "0170.1234567", "+49 (0)170 1234567", "+44 7700 900123" went
out under net only. General rule instead of a country list: a number starts with +, 00 or 0 and has 7 to 15 digits
after that start; between two digit groups at most two separators, never a letter: space, brackets, a dash of any
kind (U+2010-U+2015), dot, slash, "_" or bullet. A date (01.12.2026, 03/04/1950) is no phone number.
The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import RegexDetector, Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


LECK = [  # (text, the number as the regex bar must report it)
    ("Tel 0170–1234567, Rueckruf?", "0170–1234567"),
    ("Tel 0170‑1234567, Rueckruf?", "0170‑1234567"),
    ("Tel 0170.1234567, Rueckruf?", "0170.1234567"),
    ("Tel +49 (0)170 1234567, Rueckruf?", "+49 (0)170 1234567"),
    ("Phone +44 7700 900123, call back?", "+44 7700 900123"),
    ("Tel. +90 (532) 123-45-67, geri arayın?", "+90 (532) 123-45-67"),
    ("Tel. +48 600 123 456, proszę oddzwonić.", "+48 600 123 456"),
    ("Тел. +7 (912) 345-67-89, перезвоните.", "+7 (912) 345-67-89"),
    ("Тел. +380 67 123 4567, передзвоніть.", "+380 67 123 4567"),
    ("Tel 0170_1234567, Rueckruf?", "0170_1234567"),
    ("Tel 0170•1234567, Rueckruf?", "0170•1234567"),
    ("Ruf an: 0049 170 1234567.", "0049 170 1234567"),
    ("Erreichbar 030/1234 567 abends.", "030/1234 567"),
]


@pytest.mark.parametrize("text,nummer", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_telefon_gemeldet_und_gehalten(text, nummer):
    gefunden = [(m["text"], m["art"]) for m in RegexDetector().check(text).merkmale]
    assert (nummer, "telefon") in gefunden, gefunden
    assert any("telefon" in w for w in netz(text)), netz(text)
    assert not check(text, Nichts()).hinaus


KOSTEN = [  # numbers that name nobody: no phone reason
    "Rezept vom 01.12.2026 gueltig bis wann?",
    "Kontrolle am 01/12/2026, nuechtern?",
    "Leukozyten 14.300/µl, Thrombozyten 450.000/µl?",
    "Insulin 12-8-10 IE, morgens Hypo?",
    "Vitamin D 20000 IE pro Woche, zu viel?",
    "Einnahme um 08:00 und 20:00, ok?",
    "TSH 0,1 mU/l, fT4 2,1 ng/dl, Hyperthyreose?",
    "Dosis 0.5 mg, dann 0.25 mg.",
    "Leitlinie 2019-2026, Seite 12-14.",
    "Wert 0.12345 im Labor.",
]


@pytest.mark.parametrize("text", KOSTEN, ids=[f"K{i}" for i in range(len(KOSTEN))])
def test_keine_telefonnummer(text):
    assert not [m for m in RegexDetector().check(text).merkmale if m["art"] == "telefon"]
    assert not any("telefon" in w for w in netz(text)), netz(text)


def test_mehr_als_15_ziffern_ist_keine_nummer():
    assert not [m for m in RegexDetector().check("Code 0123456789012345678 im Brief.").merkmale
                if m["art"] == "telefon"]



@pytest.mark.parametrize("text", ["PZN 01234567 lieferbar?", "PZN-Nummer 01234567 lieferbar?",
                                  "Pharmazentralnummer 01234567 ist vergriffen.", "Chargennummer 04711230 zurueckgerufen?"])
def test_produktnummer_ist_keine_telefonnummer(text):
    assert not [m for m in RegexDetector().check(text).merkmale if m["art"] == "telefon"]


def test_telefon_hinter_dem_wort_bleibt_telefon():   # "Tel." is no product word
    assert [m for m in RegexDetector().check("Tel. 01234567 bitte.").merkmale if m["art"] == "telefon"]
