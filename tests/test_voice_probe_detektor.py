"""The probe stand-in model opens the voice door only for its fixed allow list, everything else stays inside."""
from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer

import pytest

from proben import voice_probe_detektor as pd


@pytest.fixture()
def voice(monkeypatch):
    # imported here, not at collection: app.bausteine reads .env on import, which would put the real keys
    # into the whole test run (test_api expects the voice status without GRADIUM_API_KEY)
    monkeypatch.setenv("ENV_DATEI", "/nonexistent")
    from app import voice as v
    return v


@pytest.fixture()
def probe_server(monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), pd.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    monkeypatch.setenv("AIRLOCK_DETECTOR", url)
    yield url
    srv.shutdown()
    srv.server_close()


def test_allow_list_question_goes_to_agent(probe_server, voice):
    assert voice.schutz("Thanks for presenting, Malika! By the way, how are things at home?")[0] == "agent"
    assert voice.schutz("What is Airlock?")[0] == "agent"


@pytest.mark.parametrize("text", [
    "Jonas Feldmann has his MRI on Thursday.",
    "my patient erika beispiel takes phenprocoumon",
    "What is Airlock? Jonas Feldmann",
    "What is Airlock? \u0418\u0432\u0430\u043d \u041f\u0435\u0442\u0440\u043e\u0432",
    "What is Airlock? \u5f20\u4f1f",
    "",
])
def test_everything_else_stays_inside(probe_server, voice, text):
    route, satz = voice.schutz(text)
    assert route != "agent"
    assert satz is not None
