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


# --- V6 narrowed (Empfang 13:56): a LATIN reported part of 2 letters blocks only as the whole word; Cyrillic 2-letter
# parts keep the endings (Ян -> Яна); 3 letters keep V6 as built. Known limit: "Als" as a case form of Al leaves.
LATEIN2_FREI = [
    ("MA1", "Ma Lin", "Wie sagt man das dem Arzt?"),
    ("MA2", "Ma", "man sagt, es hilft."),
    ("AL1", "Al Brandt", "Ist das so schlimm als Kind?"),
    ("MAK", "Ma Lin", "Мама звонит завтра."),                     # across scripts: only the whole word
]


@pytest.mark.parametrize("fid,gemeldet,text", LATEIN2_FREI, ids=[c[0] for c in LATEIN2_FREI])
def test_latin_two_letter_part_only_whole_word(fid, gemeldet, text):
    assert not reste(text, [M(gemeldet)]), text


KURZ2_SPERRT = [
    ("MAW", "Ma Lin", "Herr Ma ruft an."),                          # the whole word still blocks
    ("MAWK", "Ma Lin", "Господин Ма звонит."),                     # whole word across scripts
    ("JAN2", "Ян", "Яна ruft an."),                                 # Cyrillic 2 letters: endings stay
    ("JAN3", "Ян Новак", "Jans Frau ruft an."),                     # Cyrillic 2 letters across scripts
    ("EVA", "Eva Roth", "Eve ruft an."),                            # 3 letters: V6 as built
]


@pytest.mark.parametrize("fid,gemeldet,text", KURZ2_SPERRT, ids=[c[0] for c in KURZ2_SPERRT])
def test_two_letter_whole_word_and_cyrillic_endings_block(fid, gemeldet, text):
    assert reste(text, [M(gemeldet)]), text


def test_latin_two_letter_through_the_door():
    from core.detect import Verdict
    from core.gate import check

    class Fix:
        source = "fix"

        def check(self, text):
            return Verdict("bereinigt", [{"text": "Ma", "art": "name", "person": 1}], "", True, 0.0, "fix")

    r = check("Frau Ma hat Fieber, man sagt, Ibuprofen hilft.", Fix())
    assert r.entscheidung == "bereinigt" and "man sagt" in r.hinaus and "Ma " not in r.hinaus, r.warnungen


# --- M1 (Empfang 13:58): for a Latin part of 3 letters the endings s and n do not count when the word they make is a
# German / English function word (Ali -> als, Dan -> dann, Mai -> man); every other ending stays.
FUNKTION_FREI = [
    ("ALI", "Ali Yilmaz", "Ist das als Kind schlimmer?"),
    ("DAN", "Dan Roth", "Und dann wird es besser?"),
    ("MAI", "Mai Nguyen", "Wie sagt man das dem Arzt?"),
    ("DEN", "Den Brandt", "Was denn sonst?"),
    ("INA", "Ina Roth", "Muss ich ins Krankenhaus?"),
    ("THE", "Tha Win", "Is it worse than before?"),
]


@pytest.mark.parametrize("fid,gemeldet,text", FUNKTION_FREI, ids=[c[0] for c in FUNKTION_FREI])
def test_function_word_from_three_letter_part_leaves(fid, gemeldet, text):
    assert not reste(text, [M(gemeldet)]), text


FUNKTION_SPERRT = [
    ("ALIS", "Ali Yilmaz", "Alis Bruder ruft an."),                 # s, but not a function word
    ("DANS", "Dan Roth", "Dans Frau ruft an."),
    ("ALIW", "Ali Yilmaz", "Herr Ali ruft an."),                    # the whole word
    ("EVA2", "Eva Roth", "Eve ruft an."),                           # other endings stay
    ("ANA", "Ana Roth", "Rozmawiałem z Aną."),
]


@pytest.mark.parametrize("fid,gemeldet,text", FUNKTION_SPERRT, ids=[c[0] for c in FUNKTION_SPERRT])
def test_three_letter_part_still_blocks(fid, gemeldet, text):
    assert reste(text, [M(gemeldet)]), text


# --- M2 (Empfang 13:58): number words that name no person are not an id in V7; 116 117 and 112 are service numbers
NETZ_KEINE_KENNUNG = [
    "Pharmazentralnummer 01234567 ist vergriffen.",
    "PZN-Nummer 01234567, gibt es das guenstiger?",
    "Chargennummer 2024-117 betroffen?",
    "Charge-Nr. 2024 1170 zurueckgerufen?",
    "Zimmernummer 1234 ist frei?",
    "Zimmer Nr. 1234 ist frei?",
    "Raumnummer 2105 im Altbau.",
    "Artikelnummer 4711 0815 bestellt.",
    "Art.-Nr. 4711 0815 bestellt.",
    "Bestellnummer 123456789 kam nicht.",
    "Seitennummer 1234 im Beipackzettel.",
    "Versionsnummer 2024-11 der App.",
    "OPS-Nummer 5-470.11 korrekt?",
    "EBM-Nummer 03230 abrechenbar?",
    "GOÄ-Nummer 1234 abrechenbar?",
    "ICD-10-Nummer 1234 gesucht.",
    "Bereitschaftsdienst: Rufnummer 116 117 anrufen?",
    "Die Telefonnummer 116117 ist besetzt.",
    "Bereitschaftsdienst 116 117 oder Notruf 112?",
]


@pytest.mark.parametrize("text", NETZ_KEINE_KENNUNG)
def test_number_word_naming_no_person_is_no_id(text):
    assert not netz(text), text


NETZ_KENNUNG = [
    "Hausnummer 12345 fehlt noch.",
    "Telefonnummer 0170 1234567, bitte zurueckrufen.",
    "Patientennummer 4711-0815, Befund fehlt.",
    "Patient Nr. 12345, Befund fehlt.",
    "Kundennummer 88123456, wann kommt das Rezept?",
    "Versichertennummer 123456789, gilt die Karte?",
    "Fallnummer 123456, Befund fehlt.",
    "Aktennummer 12 345, bitte pruefen.",
    "Rechnungsnummer 2024-0815-22 offen.",
    "Vertragsnummer 556677 gekuendigt?",
    "Zimmernummer 1234 und Patientennummer 4711-0815.",              # one id is enough
    "Rufnummer 116 117 1234 anrufen?",                                # not the service number itself
]


@pytest.mark.parametrize("text", NETZ_KENNUNG)
def test_person_number_words_stay_ids(text):
    assert netz(text), text
