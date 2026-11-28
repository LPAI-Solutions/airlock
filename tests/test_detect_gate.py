"""Detectors, gate rules and the cloud door, against a local fake server (no network, no key)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from core import cloud as cloudmod
from core.detect import ModelDetector, PlaceholderDetector, RegexDetector, parse_output
from core.gate import check


class _Fake(BaseHTTPRequestHandler):
    antwort = ""
    letzte = {}

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        _Fake.letzte = {"body": json.loads(self.rfile.read(n)), "headers": dict(self.headers), "path": self.path}
        out = json.dumps(_Fake.antwort if isinstance(_Fake.antwort, dict) else
                         {"choices": [{"message": {"content": _Fake.antwort}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture()
def fake():
    srv = HTTPServer(("127.0.0.1", 0), _Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


TEXT = "Frau Erika Beispiel, geb. 03.04.1958, nimmt Phenprocoumon. Darf sie Ibuprofen?"
GUT = json.dumps({"entscheidung": "bereinigt", "merkmale": [
    {"text": "Erika Beispiel", "art": "name", "person": 1},
    {"text": "03.04.1958", "art": "geburtsdatum", "person": 1}]})


def test_model_request_shape(fake):
    _Fake.antwort = GUT
    v = ModelDetector(fake).check(TEXT)
    b = _Fake.letzte["body"]
    assert _Fake.letzte["path"] == "/v1/chat/completions"
    assert b["model"] == "default_model" and b["chat_template_kwargs"] == {"enable_thinking": False}
    assert b["messages"][0]["role"] == "system" and b["messages"][1]["content"] == TEXT
    assert v.valid and v.entscheidung == "bereinigt" and len(v.merkmale) == 2


def test_gate_bereinigt_masks(fake):
    _Fake.antwort = GUT
    r = check(TEXT, ModelDetector(fake))
    assert r.entscheidung == "bereinigt"
    assert r.hinaus == "Frau ⟦NAME_1⟧, geb. ⟦DOB_1⟧, nimmt Phenprocoumon. Darf sie Ibuprofen?"


@pytest.mark.parametrize("roh", ["kaputt", '{"entscheidung":"vielleicht","merkmale":[]}',
                                 '{"entscheidung":"frei","merkmale":"x"}', "", "[1,2]"])
def test_invalid_output_fails_closed(fake, roh):
    _Fake.antwort = roh
    r = check(TEXT, ModelDetector(fake))
    assert r.entscheidung == "bleibt" and r.hinaus == "" and not r.verdict.valid


def test_think_and_fences_are_tolerated():
    obj, err = parse_output("<think>hm</think>```json\n" + GUT + "\n```")
    assert err == "" and obj["entscheidung"] == "bereinigt"


def test_unreachable_model_fails_closed():
    r = check(TEXT, ModelDetector("http://127.0.0.1:9", timeout=1))
    assert r.entscheidung == "bleibt" and r.hinaus == "" and any("not reachable" in w for w in r.warnungen)


def test_frei_with_findings_is_upgraded(fake):
    _Fake.antwort = json.dumps({"entscheidung": "frei", "merkmale": [{"text": "Erika Beispiel", "art": "name", "person": 1}]})
    r = check(TEXT, ModelDetector(fake), netz=False)           # model alone: masked, upgraded
    assert r.entscheidung == "bereinigt" and "Erika" not in r.hinaus
    r = check(TEXT, ModelDetector(fake))                       # with the net: the unreported date of birth shuts it
    assert r.entscheidung == "bleibt" and r.hinaus == "" and any("safety net" in w for w in r.warnungen)


def test_bereinigt_without_verbatim_finding_stays(fake):
    _Fake.antwort = json.dumps({"entscheidung": "bereinigt", "merkmale": [{"text": "Erica Beispiel", "art": "name", "person": 1}]})
    r = check(TEXT, ModelDetector(fake))
    assert r.entscheidung == "bleibt" and r.hinaus == ""


def test_frei_sends_original(fake):
    _Fake.antwort = '{"entscheidung":"frei","merkmale":[]}'
    t = "Bis wann muss eine Überweisung im neuen Quartal eingelöst werden?"
    assert check(t, ModelDetector(fake)).hinaus == t


def test_placeholder_is_labelled_and_closed():
    r = check(TEXT, PlaceholderDetector())
    assert r.entscheidung == "bleibt" and r.hinaus == "" and "no model" in r.verdict.source
    assert any("PLACEHOLDER" in w for w in r.warnungen)


def test_regex_bar_never_bleibt_and_finds_basics():
    r = check("Herr Jonas Probst, Tel. 030/0000 123, jonas@example.org, Z000000017, geb. 3.4.58", RegexDetector())
    assert r.entscheidung == "bereinigt"
    for v in ("Probst", "0000 123", "example.org", "Z000000017", "3.4.58"):
        assert v not in r.hinaus
    assert check("Wie lange gilt ein Rezept?", RegexDetector()).entscheidung == "frei"


# --- cloud door ------------------------------------------------------------------------------
def test_cloud_not_configured_is_visible():
    a = cloudmod.GeminiCloud(key="").ask("hello")
    assert not a.configured and not a.ok and a.text == "" and a.error == cloudmod.NICHT_KONFIGURIERT


def test_cloud_sends_only_released_text_and_key_in_header(fake):
    _Fake.antwort = {"outputs": [{"type": "text", "text": "⟦NAME_1⟧ should not."}]}
    a = cloudmod.GeminiCloud(key="k-test", url=fake + "/v1beta/interactions").ask("Darf ⟦NAME_1⟧ Ibuprofen?")
    assert a.ok and a.text == "⟦NAME_1⟧ should not."
    assert "Darf ⟦NAME_1⟧ Ibuprofen?" in _Fake.letzte["body"]["input"]
    assert {k.lower(): v for k, v in _Fake.letzte["headers"].items()}.get("x-goog-api-key") == "k-test"
    assert "k-test" not in json.dumps(_Fake.letzte["body"])


def test_cloud_generatecontent_shape(fake):
    _Fake.antwort = {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}
    assert cloudmod.GeminiCloud(key="k", url=fake + "/v1beta/models/m:generateContent").ask("Darf ⟦NAME_1⟧?").text == "ok"
    body = _Fake.letzte["body"]
    assert body["contents"][0]["parts"][0]["text"] == "Darf ⟦NAME_1⟧?" and "systemInstruction" in body


def test_cloud_default_url_is_generatecontent():
    assert cloudmod.GeminiCloud(key="k", model="gemini-flash-latest").url.endswith("/models/gemini-flash-latest:generateContent")


def test_cloud_refuses_empty_release():
    assert not cloudmod.GeminiCloud(key="k", url="http://127.0.0.1:9").ask("  ").ok
