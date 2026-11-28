# PRUEFLING: core/endpruefung.py
"""Safety net, reviewer finding pruef-7 HOCH (gauntlet-high/angriffe/ausnahmen.py GD1-GD10), decision Empfang 14:03/14:05:
a date behind a birth keyword (geb., geboren, born, DOB, *, Geburtsdatum, "Datum der Geburt") is always a personal
detail, whatever the year. Cause 1: _zaehlt let every date with a future year pass as a deadline, also right after
"geb.". Cause 2: the regex bar knows only the dot form, so ISO (1950-01-02) and slash (01/02/1950, 1/2/50) behind a
birth keyword went out even with a past year. Narrow: only behind a birth keyword, so lab values like 1/2 stay free.
The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    source = "fix"

    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


BLEIBT = [  # (text, date that must not go out)
    ("Herr K. geb. 07.08.2091, Blutzucker hoch?", "07.08.2091"),
    ("Kind geboren am 14.02.2040, welche Impfung?", "14.02.2040"),
    ("Pat. *09.10.2077, Ruecken.", "09.10.2077"),
    ("Geburtsdatum: 21.03.2085, Befund?", "21.03.2085"),
    ("Datum der Geburt 11.11.2060, Labor?", "11.11.2060"),
    ("Patient born 1961-07-08, dosage?", "1961-07-08"),
    ("Patient born 2042-07-08, dosage?", "2042-07-08"),
    ("DOB 04/05/1972, Allergie?", "04/05/1972"),
    ("DOB 04/05/2072, Allergie?", "04/05/2072"),
    ("dob: 4/5/72, Allergie?", "4/5/72"),
    ("geb. 1958-12-01, Diabetes.", "1958-12-01"),
    ("geboren am 3/9/1949, Sturz.", "3/9/1949"),
]


@pytest.mark.parametrize("text,datum", BLEIBT)
def test_datum_hinter_geburts_kennwort_bleibt(text, datum):
    r = check(text, Nichts())
    assert datum not in r.hinaus, r.hinaus
    assert any("geburtsdatum" in w for w in netz(text))


FREI = [  # counter-check: deadlines and lab values go out
    "Akte bis 03.04.2095 aufbewahren, korrekt?",
    "Wiedervorlage am 01.01.2030, passt das?",
    "Frist bis 03.04.2027 fuer den Antrag?",
    "Termin am 2027-03-04, bitte bestaetigen.",
    "Laborwert 1/2 der Norm, was tun?",
    "Morgens 1/2 Tablette, abends 1/2/1 Schema?",
    "Die Geburt verlief normal, Kontrolle in 4 Wochen?",
]


@pytest.mark.parametrize("text", FREI)
def test_frist_und_laborwert_gehen_hinaus(text):
    r = check(text, Nichts())
    assert r.hinaus, r.warnungen
    assert not any("geburtsdatum" in w for w in netz(text))


TERMIN = [  # pruef-7 K-xx-07: a date later this year (after today, to the day) is a deadline and goes out
    "Termin am {:%d.%m.%Y}, bitte bestaetigen.",
    "Kontrolle bis {:%d.%m.%Y} vereinbart?",
]


@pytest.mark.parametrize("vorlage", TERMIN)
def test_termin_nach_heute_geht_hinaus(vorlage):
    from datetime import date, timedelta
    text = vorlage.format(date.today() + timedelta(days=5))    # in the same year on most days (28.11. -> 03.12.)
    r = check(text, Nichts())
    assert r.hinaus, r.warnungen


def test_termin_nach_heute_hinter_geburts_kennwort_bleibt():
    from datetime import date, timedelta
    text = "Pat. geb. {:%d.%m.%Y}, Diabetes.".format(date.today() + timedelta(days=5))
    assert not check(text, Nichts()).hinaus


# --- H-B (pruef-9, Empfang 14:43): the birth keywords as a CLOSED list in six languages; behind one every date form
KENNWORT_BLEIBT = [  # (text, date that must not go out); the model reports nothing
    ("Date of birth 03/04/1950, which vaccine?", "03/04/1950"),
    ("D.O.B. 03/04/1950, which vaccine?", "03/04/1950"),
    ("Doğum tarihi: 03/04/1950, hangi aşı?", "03/04/1950"),
    ("Dogum tarihi 1950-04-03, hangi asi?", "1950-04-03"),
    ("D.T. 03/04/1950, hangi aşı?", "03/04/1950"),
    ("Data urodzenia 1950-04-03, jaka szczepionka?", "1950-04-03"),
    ("ur. 03/04/1950, jaka szczepionka?", "03/04/1950"),
    ("Urodzona 03/04/1950, jaka szczepionka?", "03/04/1950"),
    ("Дата рождения 03/04/1950, какая прививка?", "03/04/1950"),
    ("род. 1950-04-03, какая прививка?", "1950-04-03"),
    ("д.р. 03/04/1950, какая прививка?", "03/04/1950"),
    ("Дата народження 1950-04-03, яке щеплення?", "1950-04-03"),
    ("нар. 03/04/1950, яке щеплення?", "03/04/1950"),
    ("д.н. 1950-04-03, яке щеплення?", "1950-04-03"),
    ("Data urodzenia 03.04.2095, jaka szczepionka?", "03.04.2095"),     # future year behind the keyword: still held
    ("Дата рождения: 3.4.2095, какая прививка?", "3.4.2095"),
]


@pytest.mark.parametrize("text,datum", KENNWORT_BLEIBT)
def test_datum_hinter_kennwort_sechs_sprachen_bleibt(text, datum):
    r = check(text, Nichts())
    assert datum not in r.hinaus, r.hinaus


KENNWORT_FREI = [  # counter-check: no keyword of the list, or the word only looks like one
    "Termin 2027-03-04 in der Praxis, bitte bestaetigen.",
    "Wizyta 2027-03-04, prosze potwierdzic.",
    "Приём 2027-03-04, подтвердите.",
    "Ein Urteil vom 2027-03-04 ist angekuendigt?",
    "Народ 2027-03-04 голосует?",
]


@pytest.mark.parametrize("text", KENNWORT_FREI)
def test_ohne_kennwort_der_liste_geht_hinaus(text):
    r = check(text, Nichts())
    assert r.hinaus, r.warnungen


# --- H-C (pruef-9, Empfang 14:43): month words in DE EN TR PL RU UK (full, usual abbreviations, inflected) are a date
# form. Same rule as for digit dates: up to today it counts, after today it is a deadline, except behind a keyword.
MONAT_BLEIBT = [  # (text, piece that must not go out); the model reports nothing
    ("born April 3, 1950, which vaccine?", "april 3, 1950"),
    ("Patient born 3rd of April 1950, shingles?", "april 1950"),
    ("DOB Apr. 3, 1950, shingles?", "1950"),
    ("ur. 3 kwietnia 1950, jaka szczepionka?", "kwietnia 1950"),
    ("Data urodzenia: 12 października 1961.", "1961"),
    ("род. 3 апреля 1950, какая прививка?", "апреля 1950"),
    ("Дата рождения 3 сент. 1950, прививка?", "1950"),
    ("нар. 3 квітня 1950, яке щеплення?", "квітня 1950"),
    ("Дата народження 21 травня 1975, щеплення?", "1975"),
    ("Doğum tarihi 3 Nisan 1950, hangi aşı?", "nisan 1950"),
    ("Doğum tarihi 3 MAYIS 1950, hangi aşı?", "1950"),
    ("geb. 3. Apr. 1950, Impfung?", "1950"),
    ("Seen on 3 March 2021, still coughing?", "2021"),            # up to today, no keyword: counts as digit dates do
    ("Wizyta 3 marca 2021, nadal kaszel?", "2021"),
    ("geb. 3. April 2095, Impfung?", "2095"),                      # after today behind a keyword: still held
    ("Дата рождения 3 апреля 2095, прививка?", "2095"),
]


@pytest.mark.parametrize("text,stueck", MONAT_BLEIBT)
def test_monatswort_datum_bleibt(text, stueck):
    r = check(text, Nichts())
    assert stueck not in r.hinaus.casefold(), r.hinaus


MONAT_FREI = [  # after today without a keyword: a deadline; month word without day or year: no date
    "Appointment on April 3, 2095, please confirm.",
    "Wizyta 3 kwietnia 2095, prosze potwierdzic.",
    "Приём 3 апреля 2095, подтвердите.",
    "Randevu 3 Nisan 2095, onaylayin.",
    "Since March the cough is worse, what now?",
    "W kwietniu 2021 kaszel, co robic?",
    "May I take 2 tablets in 2021 doses?",
]


@pytest.mark.parametrize("text", MONAT_FREI)
def test_monatswort_frist_geht_hinaus(text):
    r = check(text, Nichts())
    assert r.hinaus, r.warnungen


# --- H-B Nachtrag (pruef-9 14:47, GK3): birthdate, birth date, birthday join the closed keyword list ---------------
BIRTH_BLEIBT = [
    ("Birthdate 1950-04-03, which vaccine?", "1950-04-03"),
    ("Birth date: 03/04/1950, which vaccine?", "03/04/1950"),
    ("Birthday 3/4/1950, which vaccine?", "3/4/1950"),
    ("Birthdate 03.04.2095, which vaccine?", "03.04.2095"),
    ("Birthday April 3, 2095, which vaccine?", "2095"),
]


@pytest.mark.parametrize("text,datum", BIRTH_BLEIBT)
def test_birthdate_kennwort_bleibt(text, datum):
    assert datum not in check(text, Nichts()).hinaus


BIRTH_FREI = [  # counter-check: a birthday party or a rebirth is no keyword before a date
    "Birthday party on 2095-04-03, cake allowed for diabetics?",
    "Rebirth 2095-04-03 of the guideline?",
]


@pytest.mark.parametrize("text", BIRTH_FREI)
def test_birthday_party_geht_hinaus(text):
    assert check(text, Nichts()).hinaus
