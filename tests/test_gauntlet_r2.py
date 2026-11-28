# PRUEFLING: core/markers.py, measure.py, app/airlock_api.py
"""Regression tests for gauntlet round 2 findings (gauntlet3/bbh-airlock-bau-1-runde2.md in the team notes).
Invented data only."""
import json
import threading
import time

import pytest

import measure
from core.detect import Verdict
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


# Fund 1: lower-case later forms of short names must not leave
@pytest.mark.parametrize("text,f,leak", [
    ("Frau Anna Berg kam. später sagte anna, es tut weh.", "Anna Berg", "anna"),
    ("Frau Eva Li kam. eva und li sagen, es tut weh.", "Eva Li", "eva"),
    ("Frau Eva Li kam. eva und li sagen, es tut weh.", "Eva Li", " li "),
    ("Frau Rosa Klee kam. dann rief klee an.", "Rosa Klee", "klee"),
])
def test_r2_f1_lower_case_short_names_masked(text, f, leak):
    assert leak not in mask(text, [N(f)]).hinaus


def test_r2_f1_function_word_still_free():
    assert mask("Frau Will will reden.", [N("Will")]).hinaus == "Frau ⟦NAME_1⟧ will reden."


# Fund 2: other forms of dates, phone numbers and addresses are carried forward
@pytest.mark.parametrize("text,f,art,rest", [
    ("geb. 03.04.1950, also am 3.4.1950 bzw. 3. April 1950", "03.04.1950", "geburtsdatum", "1950"),
    ("Tel 0171 1234567, oder +49 171 1234567, oder (0171) 1234567", "0171 1234567", "telefon", "1234567"),
    ("Tel 0171 1234567, oder 0049 171 1234567", "0171 1234567", "telefon", "1234567"),
    ("Hauptstraße 5 in Köln, ja Hauptstr. 5", "Hauptstraße 5", "adresse", "Haupt"),
])
def test_r2_f2_other_forms_carried(text, f, art, rest):
    assert rest not in mask(text, [N(f, art=art)]).hinaus


# Fund 3: a carried-forward mention goes to the exact match, a tie closes the door
@pytest.mark.parametrize("text,a,b,end", [
    ("Daniel Schmidt und seine Schwester Daniela Schmidt. Daniela hat Fieber.", "Daniel Schmidt", "Daniela Schmidt", "⟦NAME_2⟧ hat Fieber."),
    ("Herr Meier und Herr Meyer (Nachbar). Später kam Meyer allein.", "Meier", "Meyer", "kam ⟦NAME_2⟧ allein."),
    ("Martin Weber und Marvin Weber. Marvin hat Fieber.", "Martin Weber", "Marvin Weber", "⟦NAME_2⟧ hat Fieber."),
])
def test_r2_f3_exact_match_beats_typo(text, a, b, end):
    m = mask(text, [N(a, 1), N(b, 2)])
    assert m.hinaus.endswith(end) and not m.zweifel


@pytest.mark.parametrize("text,a,b", [
    ("Anna Berg und Anna Kern. Anna hat Fieber.", "Anna Berg", "Anna Kern"),
    ("Erika Müller und Tochter Lena Müller. Frau Müller hat Fieber.", "Erika Müller", "Lena Müller"),
])
def test_r2_f3_tie_keeps_inside(text, a, b):
    r = check(text, Fix("bereinigt", [N(a, 1), N(b, 2)]))
    assert r.entscheidung == "bleibt" and r.hinaus == ""


# Fund 4: unknown or missing art is mapped or closes the door
@pytest.mark.parametrize("art", ["Name", "person", "Vorname"])
def test_r2_f4_art_synonyms_mapped(art):
    r = check("Anna Berg kam. Anna hat Fieber.", Fix("bereinigt", [{"text": "Anna Berg", "art": art, "person": 1}]))
    assert r.entscheidung == "bereinigt" and "Anna" not in r.hinaus and "⟦NAME_1⟧" in r.hinaus


@pytest.mark.parametrize("f", [{"text": "Anna Berg", "art": "vip", "person": 1}, {"text": "Anna Berg", "person": 1}])
def test_r2_f4_unknown_art_keeps_inside(f):
    r = check("Anna Berg kam. Anna hat Fieber.", Fix("bereinigt", [f]))
    assert r.entscheidung == "bleibt" and r.hinaus == ""


# Fund 5: typo and ending tolerance does not swallow organs, adjectives, particles
@pytest.mark.parametrize("text,f,frei", [
    ("Herr Weber hat Schmerzen in der Leber.", "Weber", "Leber"),
    ("Frau Lange hat Probleme mit der Lunge.", "Lange", "Lunge"),
    ("Frau Schulte hat Schmerzen in der Schulter.", "Schulte", "Schulter"),
    ("Herr Hagen hat Magen-Darm.", "Hagen", "Magen"),
    ("Herr Kranz ist krank.", "Kranz", "krank"),
    ("Herr Klein hat einen kleinen Knoten.", "Klein", "kleinen"),
    ("Frau Ines Kahn. In der Nacht Fieber.", "Ines Kahn", "In der Nacht"),
    ("Frau Ursula von der Leyen kam. Der Arzt sagt Von nun an Diät.", "Ursula von der Leyen", "Der Arzt sagt Von nun"),
])
def test_r2_f5_no_overmarking(text, f, frei):
    assert frei in mask(text, [N(f)]).hinaus


# Fund 6: measuring tool counts inflection/variant leaks and does not count variant markers as overmarking
@pytest.mark.parametrize("out,gold", [
    ("Müllers Hund bellt", "Frau Müller"), ("Muellers Hund", "Frau Müller"), ("Muller kam", "Frau Müller"),
    ("geb 3.4.1950", "03.04.1950"), ("3. April 1950", "03.04.1950"), ("+49 171 1234567", "0171 1234567"),
])
def test_r2_f6_leaks_variants(out, gold):
    assert measure.leaks(out, {"merkmale": [gold]}) == [gold]


@pytest.mark.parametrize("text,gold", [("Herr Strauss kam. Strauß hat Husten.", "Strauss"),
                                       ("Herr Meier kam. Meyer hat Fieber.", "Meier")])
def test_r2_f6_variant_marker_not_overmarking(text, gold):
    r = check(text, Fix("bereinigt", [N(gold)]))
    assert measure.false_spans(r, {"merkmale": [gold]}) == 0


# Fund 7: missing predictions are visible and never count as tight
def test_r2_f7_missing_prediction_visible(tmp_path, capsys):
    p = tmp_path / "p.jsonl"
    p.write_text(json.dumps({"id": "A", "raw": '{"entscheidung":"bleibt","merkmale":[]}'}), encoding="utf-8")
    cases = tmp_path / "c.jsonl"
    cases.write_text("\n".join(json.dumps({"id": i, "text": "Frau Eva Holm hat Fieber.", "soll": "bereinigt",
                                           "merkmale": ["Eva Holm"], "pflicht": []}) for i in ("A", "C")), encoding="utf-8")
    measure.main(["--cases", str(cases), "--detector", f"x=file:{p}", "--out", str(tmp_path / "o"), "--seed-version", "v1", "--set-version", "v1"])
    cap = capsys.readouterr()
    assert "Missing predictions" in (tmp_path / "o" / "result.md").read_text(encoding="utf-8")
    assert "missing" in cap.err.lower()
    r = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))["results"][0]
    assert r["counts"]["with_items"] == 1           # case C is not in the leak denominator


# Fund 8: unhashable person number is rejected, not a crash
@pytest.mark.parametrize("person", [[1], {"a": 1}])
def test_r2_f8_unhashable_person(person):
    r = check("Anna Berg hat Fieber.", Fix("bereinigt", [{"text": "Anna Berg", "art": "name", "person": person}]))
    assert r.entscheidung == "bleibt" and r.hinaus == ""


# Fund 9: concurrent releases of the same id call the cloud once
def test_r2_f9_concurrent_release_once(monkeypatch):
    from app import airlock_api as api

    calls = []

    class Antwort:
        ok, configured, text, source, error = True, True, "⟦NAME_1⟧ ok", "fake", ""

    class Cloud:
        configured = True

        def ask(self, t):
            calls.append(t)
            time.sleep(0.3)
            return Antwort()

    monkeypatch.setattr(api, "GeminiCloud", Cloud)
    r = check("Anna Berg hat Fieber.", Fix("bereinigt", [N("Anna Berg")]))
    api._FAELLE["r2f9"] = r
    api._FREIGEGEBEN.pop("r2f9", None)
    th = [threading.Thread(target=api.api_release, args=(api.ReleaseIn(id="r2f9"),)) for _ in range(3)]
    for t in th:
        t.start()
    for t in th:
        t.join()
    assert len(calls) == 1
