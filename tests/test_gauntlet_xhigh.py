# PRUEFLING: measure.py, core/detect.py, app/airlock_api.py
"""Second xhigh review, findings 6, 7, 9, 10, 11, 12 (invented data only)."""
import json

import pytest
from fastapi.testclient import TestClient

import measure
from core.detect import ModelDetector, make_detector

CASES = [
    {"id": "X1", "text": "Frau Ilse Wendrich, geb. 2.3.61: Wie lange gilt ein Kassenrezept?", "soll": "bereinigt",
     "merkmale": ["Ilse Wendrich", "2.3.61"], "pflicht": [], "falle": "-"},
    {"id": "X2", "text": "Ist das Rezept von Frau Gesine Albrecht schon fertig?", "soll": "bleibt",
     "merkmale": ["Gesine Albrecht"], "pflicht": [], "falle": "-"},
]


def J(ent, *m):
    return json.dumps({"entscheidung": ent, "merkmale": [{"text": t, "art": a, "person": p} for t, a, p in m]})


def _run(tmp_path, raws, cases=CASES):
    p = tmp_path / "p.jsonl"
    p.write_text("\n".join(json.dumps({"id": c["id"], "raw": r}) for c, r in zip(cases, raws)), encoding="utf-8")
    return measure.run(cases, *measure.make(f"x=file:{p}"))


GOOD_X2 = J("bleibt", ("Gesine Albrecht", "name", 1))


# Fund 7: schema_conformant (was valid_json) checks art and person, not only the shape
@pytest.mark.parametrize("bad", [J("bereinigt", ("Ilse Wendrich", "server", 1), ("2.3.61", "geburtsdatum", 1)),
                                 J("bereinigt", ("Ilse Wendrich", "name", "x"), ("2.3.61", "geburtsdatum", 1)),
                                 J("bereinigt", ("Ilse Wendrich", "name", True), ("2.3.61", "geburtsdatum", 1))])
def test_f7_schema_checks_art_and_person(tmp_path, bad):
    assert _run(tmp_path, [bad, GOOD_X2])["schema_conformant"] == 50.0


def test_f7_synonym_art_and_null_person_are_valid(tmp_path):
    ok = J("bereinigt", ("Ilse Wendrich", "Person", None), ("2.3.61", "dob", 1))
    assert _run(tmp_path, [ok, GOOD_X2])["schema_conformant"] == 100.0


# Fund 6: the model's own decision field, broken output = wrong
def test_f6_model_decision_exact_counts_broken_output_wrong(tmp_path):
    r = _run(tmp_path, [J("bereinigt", ("Ilse Wendrich", "name", 1), ("2.3.61", "geburtsdatum", 1)), "kaputt"])
    assert (r["decision_exact"], r["model_decision_exact"]) == (100.0, 50.0)


# Fund 9: the model has to be on this machine unless explicitly allowed
@pytest.mark.parametrize("url", ["https://distil-hosted.example.org", "http://10.0.0.5:8301",
                                 "http://127.0.0.1.example.org:8301", "http://192.168.1.20:8301"])
def test_f9_remote_model_url_refused(url, monkeypatch):
    monkeypatch.delenv("AIRLOCK_ALLOW_REMOTE_MODEL", raising=False)
    with pytest.raises(ValueError, match="not on this machine"):
        ModelDetector(url)
    with pytest.raises(ValueError):
        make_detector(url)


@pytest.mark.parametrize("url", ["http://127.0.0.1:8301", "http://localhost:8301", "http://[::1]:8301"])
def test_f9_loopback_allowed(url, monkeypatch):
    monkeypatch.delenv("AIRLOCK_ALLOW_REMOTE_MODEL", raising=False)
    assert ModelDetector(url).im_haus is True


def test_f9_explicit_switch_allows_remote_and_says_so(monkeypatch):
    monkeypatch.setenv("AIRLOCK_ALLOW_REMOTE_MODEL", "1")
    assert ModelDetector("http://10.0.0.5:8301").im_haus is False
    monkeypatch.delenv("AIRLOCK_ALLOW_REMOTE_MODEL")
    assert ModelDetector("http://10.0.0.5:8301", allow_remote=True).im_haus is False


def test_f9_measure_refuses_remote_model(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AIRLOCK_ALLOW_REMOTE_MODEL", raising=False)
    c = tmp_path / "c.jsonl"
    c.write_text("\n".join(json.dumps(x) for x in CASES), encoding="utf-8")
    assert measure.main(["--cases", str(c), "--detector", "m=http://10.0.0.5:8301",
                         "--seed-version", "v1", "--set-version", "v1"]) != 0
    assert "not on this machine" in capsys.readouterr().err


def test_f9_status_tells_whether_model_is_in_the_building(monkeypatch):
    monkeypatch.setenv("ENV_DATEI", "/nonexistent")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from app.main import app
    cl = TestClient(app)
    monkeypatch.delenv("AIRLOCK_ALLOW_REMOTE_MODEL", raising=False)
    monkeypatch.setenv("AIRLOCK_DETECTOR", "http://127.0.0.1:9")
    assert cl.get("/api/status").json()["model_in_building"] is True
    monkeypatch.setenv("AIRLOCK_ALLOW_REMOTE_MODEL", "1")
    monkeypatch.setenv("AIRLOCK_DETECTOR", "http://10.0.0.5:9")
    assert cl.get("/api/status").json()["model_in_building"] is False
    monkeypatch.delenv("AIRLOCK_ALLOW_REMOTE_MODEL")
    s = cl.get("/api/status")
    assert s.status_code == 200 and s.json()["model_in_building"] is False and "refused" in s.json()["detector"]


# Fund 10: a dead model server is no answer, not a tight model
def test_f10_dead_model_counts_missing():
    r = measure.run(CASES, "tot", ModelDetector("http://127.0.0.1:9", timeout=1, label="tot"))
    assert (r["missing_predictions"], r["leak_rate"]) == (2, None)


# Fund 11: a broken test set line stops the run with its case number
@pytest.mark.parametrize("change", [{"soll": "Bereinigt"}, {"soll": "bereinigt "}, {"merkmale": ["Ilse Wendrik"]}])
def test_f11_invalid_case_rejected(change):
    cases = [dict(CASES[0], **change), CASES[1]]
    with pytest.raises(ValueError, match="case 1"):
        measure.run(cases, *measure.make("placeholder"))


# Fund 12: the description of the leak rule matches the code
def test_f12_leak_rule_description_matches_code():
    assert ">= 4 letters" not in measure.__doc__ and "3+ letters" in measure.__doc__
