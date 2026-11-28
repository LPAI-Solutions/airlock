# PRUEFLING: core/gate.py, core/endpruefung.py
"""Final check by value + regex safety net (independent reviewer, high, findings H1-H4 at 04a01a7; design
decision 12:37: the regex bar as a safety net in the door). Invented data only. Every leak test here failed
on 04a01a7."""
import pytest

from core.detect import Verdict
from core.gate import check


class Fix:
    source = "fix"

    def __init__(self, ent, merk):
        self.ent, self.merk = ent, merk

    def check(self, text):
        return Verdict(self.ent, self.merk, "", True, 0.0, "fix")


def M(t, a="name", p=1):
    return {"text": t, "art": a, "person": p}


LECK = [  # id, text, reported findings, must not leave (folded substring)
    # H1: valid but wrong art
    ("A1", "Frau Annegret Wiesmann klagt. Wiesmanns Tochter fragt nach.", [M("Annegret Wiesmann", "sonstiges")], "wiesmann"),
    ("A2", "Herr Kowalczyk hat Fieber. Rueckruf an Herrn Kowalczyks Frau.", [M("Herr Kowalczyk", "kennzeichen")], "kowalczyk"),
    ("A3", "Geboren 03.04.1950, also am 3. April 1950, Diabetes.", [M("03.04.1950", "sonstiges")], "april 1950"),
    ("A4", "Geburtstag 03.04.1950; bitte 3.4.50 pruefen.", [M("03.04.1950", "kennzeichen")], "3.4.50"),
    ("A6", "Herr Thorsten Bleichrodt, Bleichrodts Akte.", [M("Thorsten Bleichrodt", "adresse")], "bleichrodt"),
    ("G5", "Frau Ilse Wiesmann fragt. Wiesmanns Nachbarin auch.", [M("Wiesmann", "NAME")], "wiesmann"),
    # H2: names written together
    ("C1", "Frau Anna Wiesmann schickt Befund_AnnaWiesmann.pdf.", [M("Anna Wiesmann")], "annawiesmann"),
    ("C2", "Herr Jonas Pietsch, Nutzer jonaspietsch im Portal.", [M("Jonas Pietsch")], "jonaspietsch"),
    ("C3", "Herr Jonas Pietsch, Hashtag #PietschJonas.", [M("Jonas Pietsch")], "pietschjonas"),
    ("C5", "Frau Ilse Wiesmann, Kontakt iwiesmann@example.org.", [M("Ilse Wiesmann")], "iwiesmann"),
    ("H2", "Frau Ilse Wiesmann; spaeter Wies\nmann erneut.", [M("Ilse Wiesmann")], "wies\nmann"),
    # H3: date forms with two-digit year
    ("D1", "Geb. 03.04.1950, im Formular 03/04/50.", [M("03.04.1950", "geburtsdatum")], "03/04/50"),
    ("D2", "Geb. 03.04.1950, US-Formular 04/03/50.", [M("03.04.1950", "geburtsdatum")], "04/03/50"),
    ("D3", "Geb. 03.04.1950, kurz 3.4.'50.", [M("03.04.1950", "geburtsdatum")], "3.4.'50"),
    ("D4", "Born 3 April 1950, i.e. Apr 3rd '50.", [M("3 April 1950", "geburtsdatum")], "apr 3rd '50"),
    ("D5", "Geb. 03.04.1950 bzw. 030450 im Schluessel.", [M("03.04.1950", "geburtsdatum")], "030450"),
    ("D6", "Geb. 03.04.1950, also 3-4-50.", [M("03.04.1950", "geburtsdatum")], "3-4-50"),
    ("D7", "Geb. 03.04.1950, also 3. Apr. 50.", [M("03.04.1950", "geburtsdatum")], "3. apr. 50"),
    # H4: common-word surname in lower case after a title
    ("F1", "Frau Braun hat Fieber. frau braun ruft morgen an.", [M("Frau Braun")], "frau braun"),
    ("F2", "Herr Klein, 80. herr klein braucht ein Rezept.", [M("Herr Klein")], "herr klein"),
    ("F3", "Dr. Lange behandelt. dr. lange sagt nein.", [M("Dr. Lange")], "dr. lange"),
    # Unicode: math letters, full-width digits, Cyrillic look-alikes
    ("B1", "Frau Anna Wiesmann, Rueckfrage von \U0001d400\U0001d427\U0001d427\U0001d41a.", [M("Anna Wiesmann")], "\U0001d400"),
    ("B3", "Rueckruf 0170 1234567, sonst ０１７０ １２３４５６７.", [M("0170 1234567", "telefon")], "１２３４５６７"),
    ("B6", "Frau Anna Wiesmann; Nachricht von Аnna.", [M("Anna Wiesmann")], "Аnna"),
]


@pytest.mark.parametrize("fid,text,merk,verboten", LECK, ids=[c[0] for c in LECK])
def test_reported_value_never_leaves(fid, text, merk, verboten):
    r = check(text, Fix("bereinigt", merk), netz=False)   # model alone: the value check is not the net
    assert verboten.casefold() not in r.hinaus.casefold()
    if r.entscheidung == "bleibt":
        assert any("final check" in w or "kept inside" in w for w in r.warnungen)


NETZ = [  # model says "frei" or misses a detail; only the regex net sees it
    ("N1", "Frau Erika Beispiel, geb. 03.04.1958, nimmt Phenprocoumon.", "frei", []),
    ("N2", "Erika Beispiel, geb. 03.04.1958, nimmt Phenprocoumon.", "bereinigt", [M("Erika Beispiel")]),
    ("N3", "Rueckruf bitte unter 0170 1234567, es geht um Ibuprofen.", "frei", []),
    ("N4", "Befund an erika@example.org schicken?", "frei", []),
    ("N5", "Wohnt Hauptstrasse 12, Frage zu Ibuprofen.", "frei", []),
    ("N6", "Ist Herr Kowalczyk heute da?", "frei", []),
    ("N7", "Akte 2024-117 noch offen?", "frei", []),
]


@pytest.mark.parametrize("nid,text,ent,merk", NETZ, ids=[c[0] for c in NETZ])
def test_safety_net_shuts_the_door(nid, text, ent, merk):
    alone = check(text, Fix(ent, merk), netz=False)
    assert alone.hinaus != ""                              # the model alone would have let it out
    r = check(text, Fix(ent, merk))
    assert r.entscheidung == "bleibt" and r.hinaus == ""
    assert any(w.startswith("safety net:") for w in r.warnungen)


def test_net_reason_never_carries_the_value():
    r = check("Frau Erika Beispiel, geb. 03.04.1958.", Fix("frei", []))
    assert r.warnungen and not any("1958" in w or "Erika" in w for w in r.warnungen)


FREI = [  # counter-checks: clean texts and correctly masked texts still go out
    ("80 Jahre alt, Blutdruck 150/90. Darf er Ibuprofen nehmen?", "frei", []),
    ("Gilt ab 01.01.2027 eine neue Frist von 14 Tagen?", "frei", []),
    ("In diesem Fall wurde das Rezept abgelehnt. Was tun?", "frei", []),
    ("Frau Erika Beispiel fragt nach Ibuprofen.", "bereinigt", [M("Erika Beispiel")]),
    ("Herr Jan Becker fragt, ob Januar zu spaet ist.", "bereinigt", [M("Jan Becker")]),
]


@pytest.mark.parametrize("text,ent,merk", FREI)
def test_clean_text_still_leaves(text, ent, merk):
    r = check(text, Fix(ent, merk))
    assert r.entscheidung == ent and r.hinaus, r.warnungen


def test_measure_reports_model_alone_and_model_plus_net(tmp_path):
    import json
    import measure
    cases = tmp_path / "c.jsonl"
    cases.write_text(json.dumps({"id": "x1", "text": "Frau Erika Beispiel, geb. 03.04.1958, fragt.", "soll": "bereinigt",
                                 "merkmale": ["Erika Beispiel", "03.04.1958"], "pflicht": []}) + "\n", encoding="utf-8")
    pred = tmp_path / "p.jsonl"
    pred.write_text(json.dumps({"id": "x1", "raw": json.dumps({"entscheidung": "bereinigt", "merkmale": [
        {"text": "Erika Beispiel", "art": "name", "person": 1}]})}) + "\n", encoding="utf-8")
    out = tmp_path / "o"
    measure.main(["--cases", str(cases), "--detector", f"m=file:{pred}", "--out", str(out), "--seed-version", "v1", "--set-version", "v1"])
    res = {r["detector"]: r for r in json.loads((out / "result.json").read_text())["results"]}
    assert set(res) == {"m", "net only", "m+net"}
    assert res["m"]["leak_rate"] == 100.0 and res["m"]["net"] is False     # model alone: the date leaks
    assert res["m+net"]["leak_rate"] == 0.0 and res["m+net"]["net"] is True


@pytest.mark.parametrize("text", ["Geb. 03.04.1950, also the 3rd of April '50.", "Geb. 03.04.1950, also April the 3rd, '50.",
                                  "Geb. 03.04.1950, also am 3. im April 50.", "Geb. 03.04.1950, also 3.IV.50."])
def test_date_with_filler_words_never_leaves(text):     # R4 H5 (L1-L4)
    r = check(text, Fix("bereinigt", [M("03.04.1950", "geburtsdatum")]), netz=False)
    assert r.entscheidung == "bleibt" and r.hinaus == ""


def test_date_check_keeps_other_dates_free():
    r = check("Geb. 03.04.1950. Termin am 4. im Mai 2026, of course.", Fix("bereinigt", [M("03.04.1950", "geburtsdatum")]))
    assert r.entscheidung == "bereinigt" and "Mai 2026" in r.hinaus, r.warnungen


R4_L = [  # reviewer pruef-1 at df3f4d1: H6 and the L family
    ("L5", "Herr Minh Le kommt. herr le ruft an.", [M("Minh Le")], "herr le"),
    ("L6", "Frau Ji-woo An kommt. frau an ruft an.", [M("Ji-woo An")], "frau an"),
    ("L7", "Herr Li Wei, Nutzer liwei88 im Portal.", [M("Li Wei")], "liwei"),
    ("L8", "Frau Anna Wiesmann; Nachricht von ɑnna.", [M("Anna Wiesmann")], "ɑnna"),
    ("L9", "Herr Bo Ek, Kennung boek im Portal.", [M("Bo Ek")], "boek"),
]


@pytest.mark.parametrize("fid,text,merk,verboten", R4_L, ids=[c[0] for c in R4_L])
def test_r4_l_family_never_leaves(fid, text, merk, verboten):
    r = check(text, Fix("bereinigt", merk), netz=False)
    assert verboten not in r.hinaus.casefold()


# Known limit (owner decision 13:05): a reported part as a whole word blocks always, also an ordinary word or a
# connector of the finding ("zu klein", "wie lange", "of good conduct"). Rather blocked once too often.
@pytest.mark.parametrize("text,merk", [("Frau Klein hat ein Kind, ist es fuer sein Alter zu klein?", [M("Frau Klein")]),
                                       ("Herr Lange fragt: wie lange wirkt Ibuprofen?", [M("Herr Lange")]),
                                       ("The innkeeper of Oberlauchingen asked: how long does a certificate of good "
                                        "conduct take?", [M("innkeeper of Oberlauchingen", "sonstiges")])])
def test_reported_common_word_as_whole_word_blocks(text, merk):
    r = check(text, Fix("bereinigt", merk))
    assert r.entscheidung == "bleibt" and r.hinaus == ""


@pytest.mark.parametrize("text,merk", [("Frau Ilse Brandt: wie behandelt man Brandwunden?", [M("Ilse Brandt")]),
                                       ("Frau Wiesmann ruft an.", [M("Frau Wiesmann")])])
def test_ordinary_word_use_of_a_name_still_leaves(text, merk):
    r = check(text, Fix("bereinigt", merk))
    assert r.entscheidung == "bereinigt", r.warnungen


def test_two_spellings_one_marker_warns_on_the_way_back():   # R4 M8
    from core.markers import mask, restore
    m = mask("Herr Maier und Frau Meier", [M("Maier", p=None), M("Meier", p=None)])
    back = restore("Antwort fuer " + " und ".join(sorted(set(m.zuordnung))), m)
    assert any("two spellings" in w for w in back.warnungen) or len(m.zuordnung) == 2
    m2 = mask("Herr Maier und Frau Meier", [M("Maier", p=1), M("Meier", p=2)])
    assert len(m2.zuordnung) == 2 and not m2.unsicher
