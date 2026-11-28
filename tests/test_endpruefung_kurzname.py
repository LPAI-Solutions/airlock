# PRUEFLING: core/endpruefung.py
"""Final check, reviewer pruef-6 gauntlet-high (regeln.py, umschrift.py, gegenprobe2.sh, gegenprobe3.sh):
V6 a reported part of 2-3 letters also blocks its case forms from a CLOSED list of endings (Jan -> Jana, Janem,
   Janowi; Ewa -> Ewy; Ян -> Яна), also across Cyrillic and Latin (Ян -> Jans, Jana); from 4 letters no list;
V3 the abbreviations of _AUSLASSEN (sen, jun, dent, nat, med ...) are skipped only when a dot follows in the
   reported text (Sen. vs. Sen as a name); titles always;
V7 net: a word ending in -nummer/-number/-nr with a digit chain right behind it is an id;
V8 Cyrillic <-> Latin stem = coarse form without final vowels (>= 4), the word at most 2 longer than the form.
Invented data only."""
import pytest

from core.endpruefung import netz, reste


def M(t, a="name"):
    return {"text": t, "art": a, "person": 1}


SPERRT = [  # id, reported, outgoing text
    ("KL1", "Jan Kowalski", "Żona Jana dzwoniła wczoraj."),
    ("KL2", "Ewa Nowak", "Mąż Ewy pyta o wyniki."),
    ("KL3", "Jan Kowalski", "Rozmawiałem z Janem wczoraj."),
    ("KL4", "Jan Kowalski", "Proszę przekazać Janowi wyniki."),
    ("KL5", "Ewa Nowak", "Powiedz Ewie, że dzwoniłem."),
    ("KB9", "Ян Новак", "Сестра Яна позвонит."),
    ("KB10", "Ян Новак", "Позвонить Яну завтра."),
    ("U5", "Ян Новак", "Jans Frau ruft an."),                       # V6 across scripts
    ("U6", "Ян Новак", "Żona Jana dzwoni."),
    ("U5b", "Jan Kowalski", "Сестра Яна позвонит."),
    ("AU1", "Amartya Sen", "Herr Sen ruft morgen an."),              # V3: no dot, Sen is the name
    ("AU2", "Jun Tanaka", "Jun kommt morgen."),
    ("AU3", "Arthur Dent", "Mr Dent fragt nach."),
    ("AU4", "Nat Cole", "Nat ruft spaeter an."),
]


@pytest.mark.parametrize("fid,gemeldet,text", SPERRT, ids=[c[0] for c in SPERRT])
def test_short_name_case_forms_block(fid, gemeldet, text):
    assert reste(text, [M(gemeldet)]), text


FREI = [  # the ending list is closed, 4+ letters keep no list, abbreviations with a dot stay skipped
    ("F1", "Jan Kowalski", "Im Januar ist es kalt, der Janus-Kopf."),
    ("F2", "Ewa Nowak", "Ewald und das Evangelium."),
    ("F3", "Jan Kowalski", "Die Janitscharen und der Jangtse."),
    ("F4", "Dr. med. Anna Wiesmann", "Die med. Abteilung schickt den Befund."),
    ("F5", "Hans Brandt sen.", "Der Befund kommt per Post, Sendung morgen."),
    ("F6", "Hans Brandt jun.", "Die Junior-Praxis ist zu."),
    ("F7", "Ян Новак", "Январь холодный."),
]


@pytest.mark.parametrize("fid,gemeldet,text", FREI, ids=[c[0] for c in FREI])
def test_controls_stay_free(fid, gemeldet, text):
    assert not reste(text, [M(gemeldet)]), text


NETZ_SPERRT = [  # V7, NZ3-NZ5 like
    "Patientennummer 4711-0815, Befund fehlt noch.",
    "Kundennummer 88123456, wann kommt das Rezept?",
    "Versichertennummer 123456789, gilt die Karte noch?",
    "Member number 5521 0099, please check.",
    "Mitgliedsnr. 77 31 24, stimmt das?",
]


@pytest.mark.parametrize("text", NETZ_SPERRT)
def test_number_word_with_digits_is_an_id(text):
    assert netz(text), text


NETZ_FREI = [
    "Die Hausnummer fehlt noch, bitte nachtragen.",
    "Zimmernummer 12, ist das Fruehstueck inklusive?",
    "Wie dosiert man 400 mg Ibuprofen?",
]


@pytest.mark.parametrize("text", NETZ_FREI)
def test_number_word_without_digit_chain_stays_free(text):
    assert not netz(text), text


UMSCHRIFT_FREI = [  # V8 (umschrift.py UB2-UB4, UB6 like): longer words with the same stem are not the name
    ("UBa", "Мария Котова", "Hilft Mariendistel der Leber?"),
    ("UB2", "Артём Орлов", "Ist die Arterie verengt?"),
    ("UB3", "Максим Орлов", "Was ist die maximale Dosis?"),
    ("UB4", "Вера Орлова", "Verapamil weiter nehmen?"),
    ("UB6", "Роман Орлов", "Romantik hilft nicht gegen Bluthochdruck."),
    ("UBb", "Ирина Белова", "Ist Irinotecan erlaubt?"),
    ("UBc", "Денис Орлов", "Ist Denisovaner ein Wort?"),
]


@pytest.mark.parametrize("fid,gemeldet,text", UMSCHRIFT_FREI, ids=[c[0] for c in UMSCHRIFT_FREI])
def test_cross_script_stem_needs_close_length(fid, gemeldet, text):
    assert not reste(text, [M(gemeldet)]), text


UMSCHRIFT_SPERRT = [
    ("V8a", "Мария Котова", "Frau Marija ruft an."),
    ("V8b", "Ирина Белова", "Irinas Sohn ruft an."),
    ("V8c", "Юлия Щукина", "Frau Shchukinoj geht es gut."),
]


@pytest.mark.parametrize("fid,gemeldet,text", UMSCHRIFT_SPERRT, ids=[c[0] for c in UMSCHRIFT_SPERRT])
def test_cross_script_stem_still_blocks(fid, gemeldet, text):
    assert reste(text, [M(gemeldet)]), text
