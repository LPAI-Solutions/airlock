# PRUEFLING: app/airlock_api.py, core/cloud.py, static/airlock.html, static/kit/kit.js
"""Rot-Test: Schluessel gesetzt, Cloud-Aufruf scheitert (Netzfehler, HTTP-Fehler, Zeitueberschreitung,
leere Antwort). Alt meldete /api/release dann gesendet:true (gesendet = a.configured), die Seite zeigte
"Released" und wartete auf eine Antwort, die nie kam. Soll: gesendet ist nie true ohne Antwort, ein
eigener Zustand "fehler" mit Grund (ohne Schluessel, ohne Falltext) und ehrlicher Angabe, ob der maskierte
Text die Box verlassen hat (nein / ja / vielleicht). Der Cloud-Aufruf ist eine Attrappe: urlopen in
core.cloud wird ersetzt, es geht nichts ins Netz."""
from __future__ import annotations

import io
import json
import re
import socket
import urllib.error
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from core import cloud as cloudmod
from tests.test_detect_gate import _Fake, fake  # noqa: F401  (fixture)

TEXT = "Frau Erika Beispiel, geb. 03.04.1958, nimmt Phenprocoumon. Darf sie Ibuprofen?"
MODEL = json.dumps({"entscheidung": "bereinigt", "merkmale": [
    {"text": "Erika Beispiel", "art": "name", "person": 1}, {"text": "03.04.1958", "art": "geburtsdatum", "person": 1}]})
KEY = "k-attrappe-geheim"
WURZEL = Path(__file__).resolve().parent.parent


class _Antwort(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_503(*a, **k):
    raise urllib.error.HTTPError("https://attrappe", 503, "Unavailable", {},
                                 io.BytesIO(json.dumps({"error": {"message": f"overloaded {KEY}"}}).encode()))


def _verweigert(*a, **k):
    raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))


def _dns(*a, **k):
    raise urllib.error.URLError(socket.gaierror(-2, "Name or service not known"))


def _zeit_url(*a, **k):
    raise urllib.error.URLError(TimeoutError("timed out"))


def _zeit_roh(*a, **k):
    raise TimeoutError("timed out")


def _leer(*a, **k):
    return _Antwort(json.dumps({"candidates": [{"content": {"parts": []}}]}).encode())


def _kaputt(*a, **k):
    return _Antwort(b"<html>gateway</html>")


@pytest.fixture()
def client(monkeypatch, fake):  # noqa: F811
    monkeypatch.setenv("AIRLOCK_DETECTOR", fake)
    monkeypatch.setenv("ENV_DATEI", "/nonexistent")
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    monkeypatch.setenv("GEMINI_URL", "https://attrappe.invalid/v1beta/models/m:generateContent")
    from app.main import app
    return TestClient(app)


def _release(client, monkeypatch, attrappe):
    _Fake.antwort = MODEL
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    monkeypatch.setattr(cloudmod.urllib.request, "urlopen", attrappe)
    return client.post("/api/release", json={"id": fid})


@pytest.mark.parametrize("attrappe,verlassen", [
    (_http_503, "ja"), (_verweigert, "nein"), (_dns, "nein"), (_zeit_url, "vielleicht"),
    (_zeit_roh, "vielleicht"), (_leer, "ja"), (_kaputt, "ja")])
def test_gescheiterter_cloud_aufruf_meldet_nicht_gesendet(client, monkeypatch, attrappe, verlassen):
    r = _release(client, monkeypatch, attrappe)
    a = r.json()
    assert a["gesendet"] is not True, a
    assert a["gesendet"] == "fehler" and a["verlassen"] == verlassen, a
    assert a["fehler"] and a["antwortCloud"] == "" and a["antwortHaus"] == ""
    assert KEY not in r.text and "Erika" not in r.text
    assert "nothing came back" in a["meldung"] or "no answer" in a["meldung"]
    if verlassen == "vielleicht":
        assert "may have been sent" in a["meldung"]
    if verlassen == "nein":
        assert "nothing left the building" in a["meldung"].lower()


def test_gescheiterter_aufruf_sperrt_keinen_neuen_versuch(client, monkeypatch):
    _Fake.antwort = MODEL
    fid = client.post("/api/check", json={"text": TEXT}).json()["id"]
    monkeypatch.setattr(cloudmod.urllib.request, "urlopen", _verweigert)
    client.post("/api/release", json={"id": fid})
    monkeypatch.setattr(cloudmod.urllib.request, "urlopen", lambda *a, **k: _Antwort(
        json.dumps({"candidates": [{"content": {"parts": [{"text": "⟦NAME_1⟧ ok ⟦DOB_1⟧"}]}}]}).encode()))
    a = client.post("/api/release", json={"id": fid}).json()
    assert a["gesendet"] is True and a["antwortHaus"] == "Erika Beispiel ok 03.04.1958"


def _freigabe_block() -> str:
    seite = (WURZEL / "static" / "airlock.html").read_text(encoding="utf-8")
    m = re.search(r'addEventListener\("airlock:freigabe".*?\n\}\);', seite, re.S)
    assert m, "Freigabe-Handler nicht gefunden"
    return m.group(0)


def test_seite_wartet_nicht_bei_fehler():
    block = _freigabe_block()
    # "fehler" ist ein String und damit wahr: die Stimme darf nur bei gesendet === true "released" sagen
    assert 'a.gesendet ? "Answer released."' not in block
    assert 'a.gesendet === "fehler"' in block and "a.meldung" in block
    kit = (WURZEL / "static" / "kit" / "kit.js").read_text(encoding="utf-8")
    assert "d.fehler" in kit and "nothing came back" in kit
