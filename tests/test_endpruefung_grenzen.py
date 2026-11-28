# PRUEFLING: core/endpruefung.py
"""Final check: a reported name part counts inside a longer word only at a boundary, with an inflection ending,
or when the whole word is built from reported parts. A plain substring in the middle of another word no longer
blocks (Annahme, Jonasson, Hahnemann). Invented names only; reste() is called directly on outgoing text."""
import pytest

from core.endpruefung import reste


def M(t, a="name"):
    return {"text": t, "art": a, "person": 1}


FREI = [  # ordinary words that blocked before: a reported part only as a substring inside another word
    ("annahme", "Annahme der Ueberweisung, wie lange?", "Anna Wiesner"),
    ("jonasson", "Leberwerte bei Jonasson-Syndrom?", "Jonas Weber"),
    ("hahnemann", "Ist Hahnemann-Globuli sinnvoll?", "Ole Hahn"),
    ("prioritaet", "Hat das Priorität vor dem Rezept?", "Rita Wiesner"),
    ("disziplinar", "Droht ein Disziplinarverfahren?", "Lina Ebert"),
]


@pytest.mark.parametrize("fid,text,name", FREI, ids=[c[0] for c in FREI])
def test_substring_inside_another_word_goes_out(fid, text, name):
    assert reste(text, [M(name)]) == []


SPERRT = [  # the name is still there: at a boundary, inflected, written together, or stretched
    # (a) boundary on both sides
    ("camel", "Datei AnnaMueller.pdf liegt bei.", "Anna Kowalski"),
    ("camel2", "Hashtag #PietschJonas im Netz.", "Jonas Pietsch"),
    ("unterstrich", "Nutzer anna_mueller im Portal.", "Anna Kowalski"),
    ("punkt_at", "Mail an anna.m@x.de bitte.", "Anna Kowalski"),
    ("at", "Kontakt jonas@example.org bitte.", "Jonas Weber"),
    ("raute", "Gepostet unter #jonas heute.", "Jonas Weber"),
    ("ziffer", "Login Jonas2 gesperrt.", "Jonas Weber"),
    ("bindestrich", "Gruss an Anna-Lena.", "Anna Kowalski"),
    ("punkte", "Ordner x.kowalski.alt anlegen.", "Anna Kowalski"),
    # (b) word start plus inflection ending
    ("annas", "Annas Befund ist da.", "Anna Kowalski"),
    ("jonas_apos", "Jonas’ Befund ist da.", "Jonas Weber"),
    ("anna_apos_s", "Anna's Befund ist da.", "Anna Kowalski"),
    ("webers", "Webers Akte fehlt.", "Jonas Weber"),
    ("wiesmannsche", "Die Wiesmannsche Praxis ruft an.", "Ilse Wiesmann"),
    ("wiesmannschen", "In der Wiesmannschen Praxis.", "Ilse Wiesmann"),
    # (c) whole word built from reported parts (initial of a reported first name counts)
    ("jonaspietsch", "Nutzer jonaspietsch im Portal.", "Jonas Pietsch"),
    ("iwiesmann", "Kontakt iwiesmann bitte.", "Ilse Wiesmann"),
    ("annamueller", "Login annamueller gesperrt.", "Anna Müller"),
    # stretched and split spellings across spaces, punctuation and line breaks (parts >= 5 letters)
    ("gestreckt", "Bitte J o n a s anrufen.", "Jonas Weber"),
    ("gestreckt2", "Bitte W.i.e.s.m.a.n.n anrufen.", "Ilse Wiesmann"),
    ("umbruch", "Spaeter Wies-\nmann erneut.", "Ilse Wiesmann"),
    ("umbruch2", "Spaeter Wies\nmann erneut.", "Ilse Wiesmann"),
    # tighter than the brief: a title written together, an unreported initial before a part >= 5 letters
    ("titel", "Termin frauwiesmann bestaetigt.", "Ilse Wiesmann"),
    ("initial", "Kontakt mwiesmann bitte.", "Ilse Wiesmann"),
]


@pytest.mark.parametrize("fid,text,name", SPERRT, ids=[c[0] for c in SPERRT])
def test_name_part_at_a_boundary_still_blocks(fid, text, name):
    assert reste(text, [M(name)]), fid


def test_parts_of_two_findings_written_together_block():
    assert reste("Nutzer jonaspietsch im Portal.", [M("Jonas"), M("Pietsch")])
