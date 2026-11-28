"""Core swap tests: masking, same person same marker, inflection, the way back. All data invented."""
import pytest

from core.markers import mask, restore, MARKE_LOCKER


def N(text, person=1, art="name"):
    return {"text": text, "art": art, "person": person}


def roundtrip(text, merkmale, antwort_fn=lambda h: h):
    m = mask(text, merkmale)
    r = restore(antwort_fn(m.hinaus), m)
    return m, r


# --- forward: masking -----------------------------------------------------------------------
def test_simple_name_and_dob():
    m = mask("Frau Erika Beispiel, geb. 03.04.1958, nimmt Phenprocoumon.",
             [N("Erika Beispiel"), N("03.04.1958", art="geburtsdatum")])
    assert m.hinaus == "Frau ⟦NAME_1⟧, geb. ⟦DOB_1⟧, nimmt Phenprocoumon."
    assert m.zuordnung == {"⟦NAME_1⟧": "Erika Beispiel", "⟦DOB_1⟧": "03.04.1958"}


def test_marker_brackets_are_double_square():
    m = mask("Herr Jonas Probst ruft an.", [N("Jonas Probst")])
    assert "⟦NAME_1⟧" in m.hinaus and MARKE_LOCKER.fullmatch("⟦NAME_1⟧")


def test_same_person_same_marker_across_variants():
    text = "Erika Müller kam heute. Frau Mueller sagt, erika müller habe Fieber; Frau Müler auch."
    m = mask(text, [N("Erika Müller", 1), N("Mueller", None), N("erika müller", 1), N("Müler", None)])
    assert set(m.zuordnung) == {"⟦NAME_1⟧"}
    assert "Müller" not in m.hinaus and "Mueller" not in m.hinaus and "Müler" not in m.hinaus
    assert m.hinaus.count("⟦NAME_1⟧") == 4


def test_typo_one_letter_same_person():
    m = mask("Herr Schmidt und später Herr Schmitt", [N("Schmidt", None), N("Schmitt", None)])
    assert set(m.zuordnung) == {"⟦NAME_1⟧"}


def test_two_people_same_surname_stay_apart():
    text = "Erika Müller kommt mit ihrer Tochter Anna Müller."
    m = mask(text, [N("Erika Müller", 1), N("Anna Müller", 2)])
    assert m.hinaus == "⟦NAME_1⟧ kommt mit ihrer Tochter ⟦NAME_2⟧."
    assert m.zuordnung["⟦NAME_2⟧"] == "Anna Müller"


def test_genitive_stays_outside_marker_and_comes_back():
    text = "Ist Herrn Kowalskis Befund da? Herr Kowalski wartet."
    m, r = roundtrip(text, [N("Kowalskis"), N("Kowalski")])
    assert m.hinaus == "Ist Herrn ⟦NAME_1⟧s Befund da? Herr ⟦NAME_1⟧ wartet."
    assert r.text == text and r.warnungen == []


def test_unmarked_other_occurrence_is_masked_too():
    # model only pointed at the first occurrence; lower case later must not leak
    text = "Frau Weronika Lindqvist hat angerufen, lindqvist braucht ein Rezept."
    m = mask(text, [N("Weronika Lindqvist")])
    assert "indqvist" not in m.hinaus.lower()


def test_umlaut_spelling_variant_is_masked_by_propagation():
    m = mask("Frau Jürgens schrieb, Frau Juergens kommt morgen.", [N("Jürgens")])
    assert "rgens" not in m.hinaus


def test_title_kept_outside():
    m = mask("Herrn Dr. Tobias Wendland bitte zurückrufen", [N("Herrn Dr. Tobias Wendland")])
    assert m.hinaus == "Herrn Dr. ⟦NAME_1⟧ bitte zurückrufen"
    assert m.zuordnung["⟦NAME_1⟧"] == "Tobias Wendland"


def test_not_verbatim_is_rejected_with_warning():
    m = mask("Frau Hanna Ostrowski ruft an.", [N("Hannah Ostrowski")])
    assert m.funde == [] and m.hinaus == "Frau Hanna Ostrowski ruft an."
    assert any("not found verbatim" in w for w in m.warnungen)


def test_number_variants_same_marker():
    text = "Versichertennummer Z000000017, also Z 000 000 017."
    m = mask(text, [N("Z000000017", art="kennzeichen"), N("Z 000 000 017", art="kennzeichen")])
    assert set(m.zuordnung) == {"⟦ID_1⟧"} and m.hinaus.count("⟦ID_1⟧") == 2


def test_dob_variants_same_person_same_marker():
    m = mask("geb. 3.4.58 (also 03.04.1958)", [N("3.4.58", 1, "geburtsdatum"), N("03.04.1958", 1, "geburtsdatum")])
    assert set(m.zuordnung) == {"⟦DOB_1⟧"}


def test_overlapping_findings_longest_wins():
    m = mask("Erika Müller", [N("Müller"), N("Erika Müller")])
    assert m.hinaus == "⟦NAME_1⟧"


def test_input_with_marker_brackets_is_neutralised():
    m = mask("Was heißt ⟦NAME_1⟧? Frau Anke Brandl fragt.", [N("Anke Brandl")])
    assert m.hinaus.count("⟦") == 1 and "(NAME 1)" in m.hinaus
    assert any("marker brackets" in w for w in m.warnungen)


def test_unknown_art_and_garbage_findings():
    m = mask("Frau Ilse Thamm", [{"text": "Ilse Thamm", "art": "vip"}, {"art": "name"}, "x", {"text": ""}])
    assert m.hinaus == "Frau ⟦OTHER_1⟧" and len(m.warnungen) == 4


def test_disease_not_touched_when_not_marked():
    m = mask("Frau Greta Hollmann hat Parkinson.", [N("Greta Hollmann")])
    assert m.hinaus == "Frau ⟦NAME_1⟧ hat Parkinson."


def test_multiple_types_numbered_per_type():
    text = "Ole Brink, Tel. 030/0000 123, ole@example.org, und Pia Brink, Tel. 030 0000 456"
    m = mask(text, [N("Ole Brink", 1), N("030/0000 123", 1, "telefon"), N("ole@example.org", 1, "email"),
                    N("Pia Brink", 2), N("030 0000 456", 2, "telefon")])
    assert set(m.zuordnung) == {"⟦NAME_1⟧", "⟦NAME_2⟧", "⟦PHONE_1⟧", "⟦PHONE_2⟧", "⟦EMAIL_1⟧"}
    assert "Brink" not in m.hinaus and "0000" not in m.hinaus


# --- back: restoring ------------------------------------------------------------------------
def test_restore_exactly_once_no_warning():
    m, r = roundtrip("Darf Frau Erika Beispiel Ibuprofen?", [N("Erika Beispiel")],
                     lambda h: "⟦NAME_1⟧ should avoid ibuprofen.")
    assert r.text == "Erika Beispiel should avoid ibuprofen." and r.warnungen == []
    assert r.zaehlung == {"⟦NAME_1⟧": 1}


def test_restore_marker_twice_warns_and_restores_both():
    m, r = roundtrip("Frau Erika Beispiel?", [N("Erika Beispiel")],
                     lambda h: "⟦NAME_1⟧ … ⟦NAME_1⟧ again")
    assert r.text == "Erika Beispiel … Erika Beispiel again"
    assert any("2 times" in w for w in r.warnungen)


def test_restore_marker_missing_warns():
    m, r = roundtrip("Frau Erika Beispiel, geb. 1.1.60?", [N("Erika Beispiel"), N("1.1.60", art="geburtsdatum")],
                     lambda h: "⟦NAME_1⟧ is fine.")
    assert any("⟦DOB_1⟧ did not come back" in w for w in r.warnungen)


def test_restore_unknown_marker_left_and_warned():
    m, r = roundtrip("Frau Erika Beispiel?", [N("Erika Beispiel")], lambda h: "⟦NAME_1⟧ and ⟦NAME_2⟧")
    assert "⟦NAME_2⟧" in r.text and any("unknown marker" in w for w in r.warnungen)


@pytest.mark.parametrize("damaged", ["[[NAME_1]]", "⟦ NAME_1 ⟧", "⟦name_1⟧", "[NAME-1]", "⟦NAME 1⟧"])
def test_restore_damaged_marker(damaged):
    m, r = roundtrip("Frau Erika Beispiel?", [N("Erika Beispiel")], lambda h: f"{damaged} may.")
    assert r.text == "Erika Beispiel may." and any("damaged" in w for w in r.warnungen)


def test_restore_inflected_marker_in_answer():
    m, r = roundtrip("Herrn Kowalskis Befund, Herr Kowalski", [N("Kowalskis"), N("Kowalski")],
                     lambda h: "⟦NAME_1⟧'s result and ⟦NAME_1⟧s file")
    assert r.text == "Kowalski's result and Kowalskis file"


def test_only_inflected_form_known_comes_back_verbatim():
    # documented limit: without the base form we cannot tell "Kowalskis" (genitive) from "Jonas"
    m, r = roundtrip("Herrn Kowalskis Befund", [N("Kowalskis")])
    assert m.hinaus == "Herrn ⟦NAME_1⟧ Befund" and r.text == "Herrn Kowalskis Befund"


def test_name_ending_in_s_is_not_cut():
    m, r = roundtrip("Herr Jonas Klaus ruft an", [N("Jonas Klaus")], lambda h: "⟦NAME_1⟧ called")
    assert r.text == "Jonas Klaus called"


def test_restore_two_people_kept_apart():
    m, r = roundtrip("Erika Müller kommt mit Tochter Anna Müller.", [N("Erika Müller", 1), N("Anna Müller", 2)],
                     lambda h: "⟦NAME_2⟧ may accompany ⟦NAME_1⟧.")
    assert r.text == "Anna Müller may accompany Erika Müller." and r.warnungen == []


def test_restore_empty_answer():
    m, r = roundtrip("Frau Erika Beispiel?", [N("Erika Beispiel")], lambda h: "")
    assert r.text == "" and any("did not come back" in w for w in r.warnungen)


def test_roundtrip_identity_every_marker_once():
    text = ("Herr Jonas Probst (geb. 12.7.1961, Z000000017) und seine Frau Lea Probst, "
            "Lindenweg 4, 12345 Musterstadt, wollen wissen, ob Jonas' Rezept gilt.")
    merk = [N("Jonas Probst", 1), N("12.7.1961", 1, "geburtsdatum"), N("Z000000017", 1, "kennzeichen"),
            N("Lea Probst", 2), N("Lindenweg 4, 12345 Musterstadt", 1, "adresse"), N("Jonas'", 1)]
    m, r = roundtrip(text, merk)
    for v in ("Jonas", "Probst", "1961", "Z000000017", "Lindenweg"):
        assert v not in m.hinaus
    assert all(n == 1 for k, n in r.zaehlung.items() if k != "⟦NAME_1⟧")
