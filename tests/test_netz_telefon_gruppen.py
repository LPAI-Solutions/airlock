# PRUEFLING: core/detect.py
"""Safety net: phone numbers, second general rule (Empfang 14:53). The 0-rule of 7c6fcf4 left open
"0170 – 1234567" (three separators in one gap), "600-123-456" (PL, no 0), "8 (912) 345-67-89" (RU trunk 8) and
exotic separators ("0170‒1234567", "0170;1234567"). Now: the 0-rule takes up to three separators per gap, any
character that is neither letter nor digit; and any digit run of 9 to 15 digits in at least three groups, at most
three such characters between two groups, is a phone number. Lab values, doses, date and year series, clock times
and blood pressure pairs are no phone number. The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import RegexDetector, Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


def telefon(text):
    return [m["text"] for m in RegexDetector().check(text).merkmale if m["art"] == "telefon"]


LECK = [  # (text, the number as the regex bar must report it)
    ("Tel 0170 – 1234567, Rueckruf?", "0170 – 1234567"),
    ("Tel. 600-123-456, proszę oddzwonić.", "600-123-456"),
    ("Тел. 8 (912) 345-67-89, перезвоните.", "8 (912) 345-67-89"),
    ("Tel 0170‒1234567, Rueckruf?", "0170‒1234567"),
    ("Tel 0170〜1234567, Rueckruf?", "0170〜1234567"),
    ("Tel 0170;1234567, Rueckruf?", "0170;1234567"),
    ("Tel 0170'1234567, Rueckruf?", "0170'1234567"),
    ("Tel 0170*1234567, Rueckruf?", "0170*1234567"),
    ("Ruf 912 345 67 89 an.", "912 345 67 89"),
]


@pytest.mark.parametrize("text,nummer", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_telefon_gemeldet_und_gehalten(text, nummer):
    assert nummer in telefon(text), RegexDetector().check(text).merkmale
    assert any("telefon" in w for w in netz(text)), netz(text)
    assert not check(text, Nichts()).hinaus


KOSTEN = [
    "Blutdruck 140/90, 135/85, 150/95 diese Woche.",
    "Metformin 1000-0-1000, ok?",
    "Schema 1-0-1, dann 500-0-500.",
    "Impfungen 2019, 2021, 2023, Auffrischung?",
    "Termine 01.12.2026, 15.12.2026 und 22.12.",
    "Zeitraum 1.12.26 - 15.12.26, Kontrolle?",
    "Einnahme 08:00, 12:00, 20:00 Uhr.",
    "Werte 0,5, 1,0, 1,5 und 2,0 mg.",
    "Leukozyten 14.300, Thrombozyten 450.000, Hb 12,5.",
    "Leitlinie 2019-2026, Seite 12-14.",
    "Kreatinin 1,4 / eGFR 48 / Kalium 5,9.",
    "Kontrolle 01/12/2026 bis 15/01/2027.",
    "Ratio 1:1000:5000 verduennt.",
    "Tansiyon 140/90, 2024'ten beri ilaç?",
]


@pytest.mark.parametrize("text", KOSTEN, ids=[f"K{i}" for i in range(len(KOSTEN))])
def test_keine_telefonnummer(text):
    assert not telefon(text), telefon(text)
    assert not any("telefon" in w for w in netz(text)), netz(text)


def test_zwei_gruppen_ohne_null_sind_keine_nummer():
    assert not telefon("Charge 4711 123456 geprueft.")


def test_mehr_als_15_ziffern_sind_keine_nummer():
    assert not telefon("Code 1234 5678 9012 3456 im Brief.")
