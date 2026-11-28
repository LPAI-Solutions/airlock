# PRUEFLING: core/detect.py
"""Safety net: e-mail blocks in English practice sentences (pruef-9 MF, Empfang 14:53: fix only what opens no
leak). A spaced " at " counts behind a mail-like local part; a number with an optional unit ("2.5mg", "3.1") or
the minutes of a clock time ("8:00") are no local part. "NG28", "COVID-19", "HbA1c" look like "olga97" and stay
blocked (known limit). The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import RegexDetector
from core.endpruefung import netz

FREI = [
    "I found 2.5mg at drugs.com, is that the right dose?",
    "Dosage table 3.1 at medscape.com is unclear.",
    "Appointment at 8:00 at labcorp.com, fasting needed?",
    "Take 500 mg at bedtime.It helps?",
    "Dose 0,5 ml at nhs.uk listed?",
]


@pytest.mark.parametrize("text", FREI, ids=[f"F{i}" for i in range(len(FREI))])
def test_zahl_vor_at_ist_keine_mail(text):
    assert not any(m["art"] == "email" for m in RegexDetector().check(text).merkmale)
    assert not any("email" in w for w in netz(text)), netz(text)


GEHALTEN = [
    "Mail olga97 at yandex.ru bitte.",
    "Mail anna-19 at gmx.de bitte.",
    "Mail a.berg2 at web.de bitte.",
    "Mail 2.5anna at gmx.de bitte.",
    "Mail 12:anna.berg at gmx.de bitte.",
]


@pytest.mark.parametrize("text", GEHALTEN, ids=[f"G{i}" for i in range(len(GEHALTEN))])
def test_mailartige_lokalteile_bleiben_gehalten(text):
    assert any("email" in w for w in netz(text)), netz(text)
