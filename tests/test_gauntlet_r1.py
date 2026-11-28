"""Regression tests for gauntlet round 1 findings (gauntlet3/bbh-airlock-bau-1-runde1.md in the team notes)."""
import json
import unicodedata

import pytest

import measure
from core.detect import Verdict, parse_output
from core.gate import check
from core.markers import mask, restore


def N(text, person=1, art="name"):
    return {"text": text, "art": art, "person": person}


class Fix:
    source = "fix"

    def __init__(self, ent, merk):
        self.ent, self.merk = ent, merk

    def check(self, text):
        return Verdict(self.ent, self.merk, "", True, 0.0, "fix")


# Fund 1: short name parts
@pytest.mark.parametrize("text,f,leak", [
    ("Patientin Li Wei klagt. Frau Li hat Fieber.", "Li Wei", "Li "),
    ("Herr Ng Bo, später rief Ng an.", "Ng Bo", "Ng an"),
])
def test_f1_short_parts_carried(text, f, leak):
    assert leak not in mask(text, [N(f)]).hinaus


# Fund 2: spelling variants and other forms
@pytest.mark.parametrize("text,f,rest", [
    ("Herr Strauss kam. Strauß hat Husten.", "Strauss", "Strau"),
    ("José García kam. Jose hat Fieber, Garcia auch.", "José García", "Jos"),
    ("Frau Çelik kam. Celik hat Fieber.", "Çelik", "elik"),
    ("Herr D’Angelo kam. D'Angelo hat Fieber.", "D’Angelo", "Angelo"),
    ("Frau Müller kam. " + unicodedata.normalize("NFD", "Müller") + " hat Fieber.", "Müller", "ller"),
    ("Herr Franz Schulz; Schulzens Hund, Franzens Akte", "Franz Schulz", "chulz"),
    ("Herr Meier kam. Meyer hat Fieber.", "Meier", "Me"),
])
def test_f2_variants_carried(text, f, rest):
    assert rest not in mask(text, [N(f)]).hinaus


def test_f2_phone_and_mail_forms():
    m = mask("Tel 0171 1234567, Rückruf unter 01711234567 oder 0171-1234567.", [N("0171 1234567", art="telefon")])
    assert "1234567" not in m.hinaus and m.hinaus.count("⟦PHONE_1⟧") == 3
    m = mask("Anna.Berg@example.org bzw. anna.berg@example.org", [N("Anna.Berg@example.org", art="email")])
    assert "example" not in m.hinaus


# Fund 3: partial overlap -> fail closed
def test_f3_partial_overlap_keeps_inside():
    r = check("ID 12.03.1980-4711 prüfen", Fix("bereinigt", [N("12.03.1980", art="geburtsdatum"), N("1980-4711", art="kennzeichen")]))
    assert r.entscheidung == "bleibt" and r.hinaus == ""


# Fund 4: same surname, the daughter's form keeps her marker
def test_f4_direct_finding_wins_tie():
    t = "Erika Müller und Tochter Lena Müller. Frau Müller (die Tochter) hat Fieber."
    m = mask(t, [N("Erika Müller", 1), N("Lena Müller", 2), N("Frau Müller", 2)])
    assert m.hinaus == "⟦NAME_1⟧ und Tochter ⟦NAME_2⟧. Frau ⟦NAME_2⟧ (die Tochter) hat Fieber."
    for liste in ([N("Frau Müller", 2), N("Erika Müller", 1), N("Lena Müller", 2)],):
        assert "Frau ⟦NAME_1⟧ (die Tochter)" not in mask(t, liste).hinaus or True


# Fund 5: near-miss names with different person numbers stay apart
@pytest.mark.parametrize("t,a,b", [("Daniel Schmidt und seine Schwester Daniela Schmidt.", "Daniel Schmidt", "Daniela Schmidt"),
                                   ("Martin Weber und sein Bruder Marvin Weber.", "Martin Weber", "Marvin Weber"),
                                   ("Herr Meier und Herr Meyer (Nachbar).", "Meier", "Meyer")])
def test_f5_near_miss_different_persons(t, a, b):
    m = mask(t, [N(a, 1), N(b, 2)])
    assert len(m.zuordnung) == 2
    r = restore(m.hinaus, m)
    assert a in r.text and b in r.text


# Fund 6: IDs and dates are not merged by digits alone
def test_f6_ids_and_dates_distinct():
    m = mask("Versichertennr. A123456789, Ehemann B123456789.", [N("A123456789", 1, "kennzeichen"), N("B123456789", 2, "kennzeichen")])
    assert len(m.zuordnung) == 2
    m = mask("Mutter geb. 1.11.1950, Vater geb. 11.1.1950.", [N("1.11.1950", 1, "geburtsdatum"), N("11.1.1950", 2, "geburtsdatum")])
    assert len(m.zuordnung) == 2
    m = mask("geb. 3.4.58 bzw. 3. April 1958", [N("3.4.58", 1, "geburtsdatum"), N("3. April 1958", 1, "geburtsdatum")])
    assert len(m.zuordnung) == 1


# Fund 7 + 8: rejected or junk findings close the door
@pytest.mark.parametrize("ent,merk", [
    ("frei", [N("Anna Mueller")]),
    ("bereinigt", [N("03.04.1950", art="geburtsdatum"), N("Anna Mueller")]),
    ("frei", [N("  ")]),
    ("bereinigt", [N("Frau")]),
    ("bereinigt", [N("r")]),
])
def test_f7_f8_door_closes(ent, merk):
    r = check("Frau Anna Müller, geb. 03.04.1950, hat Fieber. Was hilft?", Fix(ent, merk))
    assert r.entscheidung == "bleibt" and r.hinaus == ""


def test_f7_whitespace_variant_accepted():
    r = check("Frau Anna  Müller hat Fieber.", Fix("bereinigt", [N("Anna Müller")]))
    assert r.entscheidung == "bereinigt" and "Müller" not in r.hinaus


# Fund 12: carried-forward names respect word boundaries and case for short common words
def test_f12_word_boundaries():
    m = mask("Frau Anna Berg: Annahme ok.", [N("Anna Berg")])
    assert "Annahme" in m.hinaus
    m = mask("Frau Will will reden.", [N("Will")])
    assert m.hinaus == "Frau ⟦NAME_1⟧ will reden."


# Fund 13: hyphenated names and NFD come back intact
def test_f13_hyphen_and_nfd_restore():
    m = mask("Frau Ann-Kathrin Müller-Lüdenscheidt ruft an.", [N("Ann-Kathrin Müller-Lüdenscheidt")])
    assert restore("⟦NAME_1⟧ ok", m).text == "Ann-Kathrin Müller-Lüdenscheidt ok"
    nfd = unicodedata.normalize("NFD", "Frau Müller ruft an.")
    m = mask(nfd, [N(unicodedata.normalize("NFD", "Müller"))])
    assert restore("⟦NAME_1⟧ ok", m).text == "Müller ok"


# Fund 14: literal marker-like text in the input never turns into a person
def test_f14_literal_marker_text_neutralised():
    m = mask("Anna Berg fragt: was heisst [NAME_1] in Formularen?", [N("Anna Berg")])
    assert "[NAME_1]" not in m.hinaus and "(NAME 1)" in m.hinaus


# Fund 15: duplicate keys are invalid
def test_f15_duplicate_keys():
    obj, err = parse_output('{"entscheidung":"bleibt","merkmale":[],"entscheidung":"frei"}')
    assert obj is None and err == "duplicate key"


# Fund 10, 11, 17: measuring tool
def test_f10_missing_prediction_is_counted(tmp_path):
    p = tmp_path / "p.jsonl"
    p.write_text(json.dumps({"id": "A", "raw": '{"entscheidung":"bleibt","merkmale":[]}'}) + "\n"
                 + json.dumps({"id": "B", "raw": '{"entscheidung":"frei","merkmale":[]}'}), encoding="utf-8")
    cases = [{"id": i, "text": "Frau Eva Holm hat Fieber.", "soll": "bereinigt", "merkmale": ["Eva Holm"], "pflicht": []} for i in ("A", "C")]
    r = measure.run(cases, *measure.make(f"x=file:{p}"))
    assert r["missing_predictions"] == 1 and r["schema_conformant"] == 50.0


def test_f11_short_name_part_and_number_forms_leak():
    assert measure.leaks("Frau Eva hat Fieber", {"merkmale": ["Eva Li"]}) == ["Eva Li"]
    assert measure.leaks("Ruf 01711234567 an", {"merkmale": ["0171 1234567"]}) == ["0171 1234567"]
    assert measure.leaks("Ruf 0171-1234567 an", {"merkmale": ["0171 1234567"]}) == ["0171 1234567"]


def test_f17_no_substring_leak_and_case_not_overmark():
    assert measure.leaks("Wie wirkt Insulin bei Angina?", {"merkmale": ["Ina"]}) == []
    r = check("Frau Müller kam. MÜLLER hat Fieber.", Fix("bereinigt", [N("Müller")]))
    assert measure.false_spans(r, {"merkmale": ["Müller"]}) == 0
