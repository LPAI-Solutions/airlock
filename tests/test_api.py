"""HTTP API: nothing leaves before release; release sends only the door's text; no key -> visible fallback."""
import json

import pytest
from fastapi.testclient import TestClient

from tests.test_detect_gate import _Fake, fake  # noqa: F401  (fixture)

TEXT = "Frau Erika Beispiel, geb. 03.04.1958, nimmt Phenprocoumon. Darf sie Ibuprofen?"
MODEL = json.dumps({"entscheidung": "bereinigt", "merkmale": [
    {"text": "Erika Beispiel", "art": "name", "person": 1}, {"text": "03.04.1958", "art": "geburtsdatum", "person": 1}]})


class Seen:
    calls = []


@pytest.fixture()
def client(monkeypatch, fake):  # noqa: F811
    monkeypatch.setenv("AIRLOCK_DETECTOR", fake)
    monkeypatch.setenv("ENV_DATEI", "/nonexistent")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from app.main import app
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_check_sends_nothing_and_masks(client, fake, monkeypatch):  # noqa: F811
    _Fake.antwort = MODEL
    d = client.post("/api/check", json={"text": TEXT}).json()
    assert d["entscheidung"] == "bereinigt" and "Erika" not in d["hinaus"] and d["id"]
    assert _Fake.letzte["path"] == "/v1/chat/completions"     # only the local model was called


def test_release_without_key_is_visible_fallback(client):
    _Fake.antwort = MODEL
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    a = client.post("/api/release", json={"id": fid}).json()
    assert a["gesendet"] is False and a["antwortCloud"] == "" and "cloud not configured" in a["warnungen"]
    assert client.get("/api/status").json()["cloud_note"] == "cloud not configured"


def test_release_sends_only_door_text_and_restores(client, fake, monkeypatch):  # noqa: F811
    _Fake.antwort = MODEL
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    monkeypatch.setenv("GEMINI_API_KEY", "k-geheim")
    monkeypatch.setenv("GEMINI_URL", fake + "/v1beta/interactions")
    _Fake.antwort = {"outputs": [{"text": "⟦NAME_1⟧ should not combine them."}]}
    a = client.post("/api/release", json={"id": fid}).json()
    sent = _Fake.letzte["body"]["input"]
    assert "Erika" not in sent and "1958" not in sent and "⟦NAME_1⟧" in sent
    assert a["antwortHaus"] == "Erika Beispiel should not combine them."
    assert any("⟦DOB_1⟧ did not come back" in w for w in a["warnungen"])
    st = client.get("/api/status").text
    assert "k-geheim" not in st


def test_release_stays_sends_nothing(client):
    _Fake.antwort = json.dumps({"entscheidung": "bleibt", "merkmale": [{"text": "Erika Beispiel", "art": "name", "person": 1}]})
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    _Fake.letzte = {}
    a = client.post("/api/release", json={"id": fid}).json()
    assert a["gesendet"] is False and _Fake.letzte == {}


def test_release_unknown_id(client):
    assert client.post("/api/release", json={"id": "nope"}).status_code == 404


def test_page_wires_release_event(client):
    html = client.get("/").text
    assert "airlock:freigabe" in html and "/api/release" in html
    # the release call must sit inside the release event handler only
    assert html.count("/api/release") == 1
    assert html.index('addEventListener("airlock:freigabe"') < html.index("/api/release")


def test_voice_without_key_is_visible_and_has_no_names(client):
    _Fake.antwort = MODEL
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    r = client.post("/api/voice", json={"id": fid, "released": True})
    assert r.status_code == 503 and r.json()["warnung"] == "voice not configured"
    assert "Erika" not in r.json()["text"] and "1958" not in r.json()["text"]
    assert r.json()["text"] == "2 items held back, cleaned question ready. Answer released."


def test_voice_guard_drops_sentence_containing_a_finding():
    from app.airlock_api import voice_text

    class R:
        entscheidung = "bereinigt"
        merkmale = [{"text": "held"}]
    assert voice_text(R(), True) == "Status ready."


def test_voice_with_key_sends_status_only(client, monkeypatch):
    _Fake.antwort = MODEL
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    gesendet = {}
    import app.bausteine.gradium as g
    monkeypatch.setattr(g, "sprich", lambda t, **k: gesendet.setdefault("t", t) and b"RIFF....WAVE")
    monkeypatch.setenv("GRADIUM_API_KEY", "k")
    r = client.post("/api/voice", json={"id": fid})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    assert gesendet["t"] == "2 items held back, cleaned question ready."


def test_r1_f16_release_only_once(client, fake, monkeypatch):  # noqa: F811
    _Fake.antwort = MODEL
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_URL", fake + "/x:generateContent")
    _Fake.antwort = {"candidates": [{"content": {"parts": [{"text": "⟦NAME_1⟧ ok ⟦DOB_1⟧"}]}}]}
    client.post("/api/release", json={"id": fid})
    _Fake.letzte = {}
    a = client.post("/api/release", json={"id": fid}).json()
    assert _Fake.letzte == {} and any("already released" in w for w in a["warnungen"])


def test_r1_f9_regex_mode_never_releases(client, monkeypatch):
    monkeypatch.setenv("AIRLOCK_DETECTOR", "regex")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    d = client.post("/api/check", json={"text": "anna müller hat Fieber, was hilft?"}).json()
    _Fake.letzte = {}
    a = client.post("/api/release", json={"id": d["id"]}).json()
    assert a["gesendet"] is False and _Fake.letzte == {} and "baseline" in a["warnungen"][0]
