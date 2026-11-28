# PRUEFLING: core/markers.py, measure.py
"""Regression tests for gauntlet round 3 findings (gauntlet3/bbh-airlock-bau-2-runde3.md in the team notes).
Invented data only. Every test here failed on deb529f."""
import pytest

import measure
from core.detect import Verdict
from core.gate import check
from core.markers import Masked, mask


def N(text, person=1, art="name"):
    return {"text": text, "art": art, "person": person}


class Fix:
    source = "fix"

    def __init__(self, ent, merk):
        self.ent, self.merk = ent, merk

    def check(self, text):
        return Verdict(self.ent, self.merk, "", True, 0.0, "fix")


def leaves(text, merk):
    """What actually leaves the building through the door."""
    return check(text, Fix("bereinigt", merk)).hinaus


# Fund 1: a surname that is also a particle is carried forward
@pytest.mark.parametrize("text,f,rest", [
    ("Herr Minh Le kam. Le hat Fieber. Später rief Herr Le an.", "Minh Le", "Le "),
    ("Frau Wei Du kam gestern. Du hat Fieber.", "Wei Du", "Du hat"),
    ("Herr Omar Al kam. Al hat Fieber.", "Omar Al", "Al hat"),
    ("Frau Anna Di kam. Frau Di hat Fieber.", "Anna Di", "Di hat"),
])
def test_r3_f1_particle_surname_carried(text, f, rest):
    m = mask(text, [N(f)])
    assert rest not in m.hinaus and not m.zweifel


# Fund 2: a label copied into the finding (Tel., AZ, RE-) never lets the bare number leave
@pytest.mark.parametrize("text,f,art,nr", [
    ("Tel. +49 171 1234567, Rückruf bitte an 0171 1234567", "Tel. +49 171 1234567", "telefon", "1234567"),
    ("AZ 0000/2026/246, Rückfrage zu 0000/2026/246", "AZ 0000/2026/246", "kennzeichen", "246"),
    ("RE-0000-5906; Rechnung 0000-5906", "RE-0000-5906", "kennzeichen", "5906"),
    ("Az 12-AB-345, also 12AB345", "Az 12-AB-345", "kennzeichen", "345"),
])
def test_r3_f2_label_in_finding_no_leak(text, f, art, nr):
    assert nr not in leaves(text, [N(f, art=art)])


# Fund 3: other forms of address, date, foreign phone number and e-mail never leave
@pytest.mark.parametrize("text,f,art,rest", [
    ("Amselstieg 7, 00789 Kleinwiesenau. Post an Amselstieg 7.", "Amselstieg 7, 00789 Kleinwiesenau", "adresse", "Amselstieg"),
    ("Am Deich 7. Ja Deich 7.", "Am Deich 7", "adresse", "Deich"),
    ("Hauptstraße 5 bzw. Hauptstr 5", "Hauptstraße 5", "adresse", "Haupt"),
    ("geb. 03.04.1950, also 03/04/1950", "03.04.1950", "geburtsdatum", "1950"),
    ("geb. 03.04.1950, also 3. Apr. 1950", "03.04.1950", "geburtsdatum", "1950"),
    ("geb. 03.04.1950, also April 3, 1950", "03.04.1950", "geburtsdatum", "1950"),
    ("geb. 03.04.1950, also 3.IV.1950", "03.04.1950", "geburtsdatum", "1950"),
    ("Tel +43 660 1234567 oder 0660 1234567", "+43 660 1234567", "telefon", "1234567"),
    ("Mail anna.berg@web.de bzw anna.berg(at)web.de", "anna.berg@web.de", "email", "anna"),
])
def test_r3_f3_other_forms_never_leave(text, f, art, rest):
    assert rest not in leaves(text, [N(f, art=art)])


# Fund 4: soft hyphen / zero width inside a name is masked and measured
@pytest.mark.parametrize("zeichen", ["­", "​", "⁠"])
def test_r3_f4_format_chars_in_name(zeichen):
    text = f"Frau Ilse Grabowski kam. Grabow{zeichen}ski hat Fieber."
    assert "Grabow" not in mask(text, [N("Ilse Grabowski")]).hinaus
    assert measure.leaks(f"Frau ⟦NAME_1⟧ kam. Grabow{zeichen}ski hat Fieber.", {"merkmale": ["Ilse Grabowski"]}) \
        == ["Ilse Grabowski"]


# Fund 5: lower-case common words that equal a name stay free
@pytest.mark.parametrize("text,f,frei", [
    ("Herr Alt, 80 Jahre alt, hat Fieber.", "Herr Alt", "80 Jahre alt"),
    ("Herr Weiß weiß nicht, ob die Zunge weiß ist.", "Weiß", "Zunge weiß ist"),
    ("Frau Schwarz hat Stuhl, der schwarz ist.", "Schwarz", "der schwarz ist"),
    ("Herr Stark hat Schmerzen, die stark sind.", "Stark", "die stark sind"),
    ("Frau Lange hat lange Husten", "Lange", "hat lange Husten"),
    ("Frau Rosa Klee hat rosa Ausschlag.", "Rosa Klee", "hat rosa Ausschlag"),
    ("Herr Klein: der Knoten ist klein", "Klein", "ist klein"),
    ("Mr. Young is a young man", "Young", "a young man"),
])
def test_r3_f5_common_words_free(text, f, frei):
    assert frei in mask(text, [N(f)]).hinaus


# Fund 6: the measuring tool counts partial addresses and foreign phone forms as leaks
@pytest.mark.parametrize("out,gold", [
    ("Wohnt Kranichweg 13, ⟦ADDRESS_1⟧.", "Kranichweg 13, 00789 Kleinwiesenau"),
    ("Wohnt ⟦ADDRESS_1⟧, 00789 Kleinwiesenau", "Kranichweg 13, 00789 Kleinwiesenau"),
    ("Wohnt Mühlenstr. 45", "Mühlenstraße 45, 00456 Beispielfelde"),
    ("Ruf 0660 1234567 an", "+43 660 1234567"),
])
def test_r3_f6_partial_address_is_leak(out, gold):
    assert measure.leaks(out, {"merkmale": [gold]}) == [gold]


# Fund 7: overmarking of lower-case homonyms and substrings is visible; free inflected adjectives are no leak
class _R:
    def __init__(self, original, spannen):
        self.masked = Masked(original, "x", [], {}, spannen)


@pytest.mark.parametrize("orig,wort,gold", [
    ("Herr Alt, 80 Jahre alt, hat Fieber.", "alt", "Herr Alt"),
    ("Frau Rosa Klee hat rosa Ausschlag.", "rosa", "Rosa Klee"),
    ("Angina bei Frau Ina.", "Angina", "Ina"),
])
def test_r3_f7_false_spans_sees_homonyms(orig, wort, gold):
    s = orig.index(wort, 6 if wort.islower() else 0)
    assert measure.false_spans(_R(orig, [(s, s + len(wort), "⟦NAME_1⟧")]), {"merkmale": [gold]}) == 1


@pytest.mark.parametrize("out,gold", [("Herr ⟦NAME_1⟧ hat einen kleinen Knoten.", "Klein"),
                                      ("Frau ⟦NAME_1⟧ hat langen Husten.", "Lange")])
def test_r3_f7_free_adjective_no_leak(out, gold):
    assert measure.leaks(out, {"merkmale": [gold]}) == []


# Fund 8: a birth date does not mask the same day a hundred years later
def test_r3_f8_century_apart_not_masked():
    m = mask("Herr Abel, geb. 03.04.1950; Termin am 03.04.2050", [N("Herr Abel"), N("03.04.1950", art="geburtsdatum")])
    assert m.hinaus.endswith("Termin am 03.04.2050")


# Fund 9: missing predictions are kept out of the per-trap table and the decision rate
def test_r3_f9_missing_out_of_per_trap(tmp_path):
    import json
    p = tmp_path / "p.jsonl"
    p.write_text(json.dumps({"id": "A", "raw": '{"entscheidung":"frei","merkmale":[]}'}), encoding="utf-8")
    cases = [{"id": i, "text": "Wie wirkt Ibuprofen?", "soll": "frei", "merkmale": [], "pflicht": [], "falle": "F9"}
             for i in ("A", "B", "C")]
    r = measure.run(cases, *measure.make(f"x=file:{p}"))
    t = r["per_trap"]["F9"]
    assert (t["n"], t["blocked"], t["exact"]) == (1, 0, 1)
    assert r["decision_exact"] == 100.0
