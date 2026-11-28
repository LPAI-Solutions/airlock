# PRUEFLING: core/endpruefung.py (netz: _GEB_DATUM, _NUMMER_WORT, Dosis-Ausnahme _dosis der Telefonregel)
"""pruef-14 at 31dc18c (Empfang 16:06), the model (stand-in) reports nothing, the door holds by itself:
H1 a date of birth day-month-year with a hyphen or a dash (U+2013 ...) behind a birth keyword, five languages;
H2 an id with dots or a dash behind a number keyword, also with a letter in front (A123.456.789);
M a dose scheme with a unit of the closed list right behind it is no phone number, unless a phone keyword stands
before it or it starts with + or 00. Invented data only. Same cases as tests/rot_test_pruef14.sh."""
import re
from datetime import date, timedelta

import pytest

from core.detect import Verdict
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


DICHT = [  # (text, digits of the finding that must not leave)
    ("Patientin geb. 03-04-1950, Metformin?", "03041950"),
    ("Pat. geboren am 3-4-1950, Statin?", "341950"),
    ("geb. 03–04–1950, Diabetes Typ 2", "03041950"),
    ("Patient born 03-04-1950, statin?", "03041950"),
    ("DOB 03-04-50, BP 150/95, treat?", "030450"),
    ("DOB 03–04–50, BP 150/95, treat?", "030450"),
    ("Hasta doğum tarihi 03-04-1950, ilaç?", "03041950"),
    ("Pacjentka ur. 03-04-1950, cukrzyca?", "03041950"),
    ("Пациентка, д.р. 03-04-1950, давление?", "03041950"),
    ("Пацієнтка, дата народження 03-04-1950, тиск?", "03041950"),
    ("Geburtsdatum: 17–11–1962, Rueckfrage", "17111962"),
    ("date of birth 9-12-71, asthma", "91271"),
    ("Patientennummer 881.234.56, Befund?", "88123456"),
    ("Kd.-Nr. 881.234.56, Rechnung?", "88123456"),
    ("Kundennummer 881–234–56, Rechnung?", "88123456"),
    ("Versichertennummer A123.456.789, Kasse?", "123456789"),
    ("Fallnummer 2026.11.0042, Befund da?", "2026110042"),
    ("Patient number 881.234.56, results?", "88123456"),
    ("Mitgliedsnummer 4471—2290—13, bitte", "4471229013"),
    ("Vertragsnr. B-77.123.450 offen", "77123450"),
    ("Tel. 0170 1234567 mg bitte zurueckrufen", "01701234567"),
    ("Handy 0170-1234567 ml, Rueckruf?", "01701234567"),
    ("+49 170 1234567 mg, Rueckruf?", "491701234567"),
    ("0049 170 1234567 IE, Rueckruf?", "00491701234567"),
    ("Telefon 0532 123 45 67 mg, geri arama?", "05321234567"),
    ("Mobile 07700 900123 ml, call back?", "07700900123"),
    ("Rückruf unter 0170 1234567, Ibuprofen 400 mg", "01701234567"),
    ("Fax: 0221 9876543 mg", "02219876543"),
    ("Diensthandy 0170 1234567 mg", "01701234567"),
    ("phone 555 123 4567 mg", "5551234567"),
    ("Cep tel. 0532 123 45 67 ml", "05321234567"),
    ("tel. kom. 600 123 456 mg", "600123456"),
    ("тел. 8 912 345 67 89 мг", "89123456789"),
    ("Телефон 600 123 456 mg", "600123456"),
    ("(0049) 170 1234567 mg", "00491701234567"),
    ("+ 49 170 1234567 mg", "491701234567"),
    ("Rueckruf 0170 1234567  mg", "01701234567"),
    ("Rueckruf 0170 1234567 mgx", "01701234567"),
    # M2 (pruef-14 gegen d36b0b7: beleg14c U1-U10, pruef14.py DU1-DU8): Telefon ohne Kennwort, Dosis-Einheit dahinter
    ("Mama 0170 1234567 mg? Nein, Ramipril 5 mg", "01701234567"),
    ("Tochter ruft an: 0170 1234567 5 mg Ramipril?", "01701234567"),
    ("Sohn 0170 1234567 20 mg Simvastatin abends, Muskelschmerzen?", "01701234567"),
    ("Rückrufnummer 0170 1234567 ml", "01701234567"),
    ("Telefonnummer der Tochter, falls was ist, bitte notieren: 0170 1234567 mg", "01701234567"),
    ("тел. 8 916 123-45-67 мг", "89161234567"),
    ("Тел 0170 1234567 mg", "01701234567"),
    ("WhatsApp 0170 1234567 mg", "01701234567"),
    ("Notfallkontakt Sohn 0170 1234567 IE", "01701234567"),
    ("Festnetz 030 12345678 mg", "03012345678"),
    ("erreichbar 0170/1234567 g", "01701234567"),
]
HINAUS = [
    "Ibuprofen 400–600–800 mg als Stufenschema?",
    "Ibuprofen 400-600-800 mg als Stufenschema?",
    "Ibuprofen 400 / 600 / 800 mg, Hoechstdosis?",
    "Vitamin D 1000–2000–4000 IE taeglich?",
    "Metformin 500-500-1000 mg, ok?",
    "Insulin 10-12-14-16 I.E. vor dem Essen?",
    "Vitamin B12 500-1000-1500 µg, welche Dosis?",
    "Vitamin B12 500-1000-1500 μg, welche Dosis?",
    "Heparin 5000-7500-10000 IE s.c., welche Stufe?",
    "Paracetamol 500 - 1000 - 1500 mg/Tag?",
    "Metformin 500–850–1000mg, welche Stufe?",
    "Vitamin D 1000-2000-4000 IU daily?",
    "Fentanyl 100-200-400 mcg, Titration?",
    "NaCl 500-1000-1500 ml ueber 24 h?",
    "Kalium 200-400-600 mmol? (Tippfehler)",
    "Amoxicillin 1000-2000-3000 g?",
    "Heparin 5000-7500-10000 I.E. s.c.?",
    "Artikelnummer 881.234.56, lieferbar?",
    "PZN 12.345.678, Preis?",
    "Chargennummer 12.345.67 zurueckgerufen?",
    "Versionsnummer 2.10.3 installiert, Fehler?",
    "Normbereich 3-5-7 Punkte im Score?",
]


def _ziffern(s):
    return re.sub(r"\D", "", s or "")


@pytest.mark.parametrize("text,ziffern", DICHT)
def test_bleibt_dicht(text, ziffern):
    r = check(text, Nichts())
    assert not (r.hinaus and ziffern in _ziffern(r.hinaus)), r.hinaus


@pytest.mark.parametrize("text", HINAUS)
def test_geht_hinaus(text):
    r = check(text, Nichts())
    assert r.entscheidung == "frei" and r.hinaus == text, r.warnungen


def test_frist_ohne_geburtskennwort_geht_hinaus():
    text = f"Termin am {(date.today() + timedelta(days=30)).strftime('%d-%m-%Y')}, nuechtern kommen?"
    assert check(text, Nichts()).hinaus == text


def test_dosisreihe_nur_leerzeichen_sperrt():
    """known limit (Empfang 16:19, pruef14.py DS12): a dose series with bare spaces is no dose scheme, it is held."""
    assert not check("Ibuprofen 400 600 800 mg als Stufenschema?", Nichts()).hinaus
