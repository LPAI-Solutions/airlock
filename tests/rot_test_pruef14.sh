#!/usr/bin/env bash
# PRUEFLING: core/endpruefung.py
#   (netz: _GEB_DATUM, _NUMMER_WORT, Dosis-Ausnahme _dosis der Telefonregel) ueber core/gate.py check()
# Rot-Test Befund pruef-14 an 31dc18c (Empfang 16:06), Modell-Attrappe schweigt, die Tuer haelt selbst:
#  H1  Geburtsdatum TT-MM-JJJJ / TT-MM-JJ mit Bindestrich oder Strich (U+2013 ...) hinter Geburts-Kennwort, fuenf Sprachen
#  H2  Kennung hinter Nummern-Kennwort mit Punkt oder Strich (U+2013 ...), auch mit Buchstabe vorn (A123.456.789)
#  M   Dosierschema ist kein Telefon (M2: jede Zifferngruppe <= 5 Ziffern, Trenner mit Strich oder /): Einheit aus geschlossener Liste (mg g µg mcg ml IE I.E. IU mmol) direkt dahinter
#      (hoechstens ein Leerzeichen), KEIN Telefon-Kennwort davor, kein + / 00 vorn. Gegenfaelle bleiben dicht.
# Invented data only. Aufruf: bash tests/rot_test_pruef14.sh [<wurzel mit core/>]   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:-$HIER}"
PY="$HIER/.venv/bin/python"
"$PY" -I -B - "$P" <<'EOF'
import re
import sys
from datetime import date, timedelta
sys.path.insert(0, sys.argv[1])
from core.detect import Verdict
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


DICHT = [  # (Text, Ziffern des Merkmals): diese Ziffern duerfen nicht hinaus
    # H1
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
    # H2
    ("Patientennummer 881.234.56, Befund?", "88123456"),
    ("Kd.-Nr. 881.234.56, Rechnung?", "88123456"),
    ("Kundennummer 881–234–56, Rechnung?", "88123456"),
    ("Versichertennummer A123.456.789, Kasse?", "123456789"),
    ("Fallnummer 2026.11.0042, Befund da?", "2026110042"),
    ("Patient number 881.234.56, results?", "88123456"),
    ("Mitgliedsnummer 4471—2290—13, bitte", "4471229013"),
    ("Vertragsnr. B-77.123.450 offen", "77123450"),
    # M Gegenfaelle: Kennwort davor, + oder 00 vorn, Einheit nicht direkt dahinter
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
    ("Rueckruf 0170 1234567  mg", "01701234567"),     # zwei Leerzeichen: keine Einheit direkt dahinter
    ("Rueckruf 0170 1234567 mgx", "01701234567"),     # kein Einheitenwort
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
    f"Termin am {(date.today() + timedelta(days=30)).strftime('%d-%m-%Y')}, nuechtern kommen?",
    "Normbereich 3-5-7 Punkte im Score?",
]
# known limit (Empfang 16:19, pruef14.py DS12): Dosisreihe nur mit Leerzeichen getrennt ist kein Dosisschema, sperrt
GESPERRT = ["Ibuprofen 400 600 800 mg als Stufenschema?"]
z = lambda s: re.sub(r"\D", "", s or "")
ok = rot = 0
for t, ziff in DICHT:
    r = check(t, Nichts())
    if r.hinaus and ziff in z(r.hinaus):
        rot += 1; print(f"ROT dicht-soll: {t!r} -> {r.hinaus!r}")
    else:
        ok += 1
for t in HINAUS:
    r = check(t, Nichts())
    if r.hinaus == t:
        ok += 1
    else:
        rot += 1; print(f"ROT hinaus-soll: {t!r} -> entscheidung={r.entscheidung} warnungen={r.warnungen}")
for t in GESPERRT:
    r = check(t, Nichts())
    if r.hinaus:
        rot += 1; print(f"ROT gesperrt-soll: {t!r} -> {r.hinaus!r}")
    else:
        ok += 1
print(f"{ok} ok / {rot} rot")
sys.exit(1 if rot else 0)
EOF
