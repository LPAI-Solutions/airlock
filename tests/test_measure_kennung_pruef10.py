# PRUEFLING: measure.py
"""pruef-10 zu Fund 46: kennung() fiel bei HTTP 500, leerer Modellliste, Nicht-JSON und totem Server still auf die
nackte URL zurueck - die Zeile sah dann aus wie gemessen, ohne Modellkennung. Neu: "<url> (no model id: <reason>)"
plus WARNING auf stderr; mehrere ids werden alle genannt und als "loaded model not named" gekennzeichnet.
Dazu --provenance weights=<sha256> (64 hex) als eigenes Feld der Herkunftszeile in result.json und result.md.
Seit Empfang 15:16 (mlx_lm.server nennt unter /v1/models seinen Cache, nicht das geladene Modell) ist die
Zeilenidentitaet der weights-sha256, die /v1/models-Antwort steht nur noch in server_reported_ids (mit Grund in
server_reported_error, wenn keine id kam); ohne weights= "<url> (UNVERIFIED: no weights sha256)" plus WARNING.
Attrappe von /v1/models nur auf 127.0.0.1 (Zufallsport). Invented data only."""
import http.server
import json
import threading

import pytest

import measure
from core.detect import ModelDetector

ANTWORT = {}


class _H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        code, body = ANTWORT["x"]
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


@pytest.mark.parametrize("name,antwort,grund", [
    ("500", (500, "kaputt"), "HTTP 500"),
    ("leer", (200, json.dumps({"data": []})), "empty model list"),
    ("kein-json", (200, "<html>"), "answer is not JSON"),
    ("kein-data", (200, json.dumps({"object": "list"})), "empty model list"),
])
def test_no_model_id_is_named_with_reason(server, capsys, name, antwort, grund):
    ANTWORT["x"] = antwort
    k = measure.kennung("tuned", ModelDetector(server))
    assert k == {"model": f"{server} (UNVERIFIED: no weights sha256)", "server_reported_ids": [],
                 "server_reported_error": grund}, k
    err = capsys.readouterr().err
    assert "WARNING" in err and "tuned" in err and grund in err and "UNVERIFIED" in err, err
    assert measure.kennung("tuned", ModelDetector(server), SHA)["model"] == f"weights sha256:{SHA}"


def test_dead_server_is_named(capsys):
    k = measure.kennung("tuned", ModelDetector("http://127.0.0.1:9"))
    assert k["model"] == "http://127.0.0.1:9 (UNVERIFIED: no weights sha256)", k
    assert k["server_reported_ids"] == [] and k["server_reported_error"].startswith("server not reachable"), k
    assert "WARNING" in capsys.readouterr().err


def test_several_ids_all_listed_apart_from_identity(server, capsys):
    ANTWORT["x"] = (200, json.dumps({"data": [{"id": "/Users/x/models/Qwen3-1.7B-airlock-v2"},
                                              {"id": "mlx-community/Qwen3-0.6B-bf16"}]}))
    k = measure.kennung("tuned", ModelDetector(server), SHA)
    assert k == {"model": f"weights sha256:{SHA}",
                 "server_reported_ids": ["Qwen3-1.7B-airlock-v2", "mlx-community/Qwen3-0.6B-bf16"]}, k
    assert "/Users/x" not in json.dumps(k)
    assert "WARNING" not in capsys.readouterr().err


def test_one_id_is_no_identity(server, capsys):
    ANTWORT["x"] = (200, json.dumps({"data": [{"id": "mlx-community/Qwen3-0.6B-bf16"}]}))
    k = measure.kennung("tuned", ModelDetector(server))       # one id is still only what the server says
    assert k == {"model": f"{server} (UNVERIFIED: no weights sha256)",
                 "server_reported_ids": ["mlx-community/Qwen3-0.6B-bf16"]}, k
    assert "UNVERIFIED" in capsys.readouterr().err


SHA = "19e0af24948714412f52d6190486f99bab814a8b7cddf4a73fb241f4684f448f"     # no placeholder (bau-7 R1 Fund 2)
CASES = [{"id": "Z1", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [],
          "falle": "-"}]


def _argv(tmp_path, *extra):
    c = tmp_path / "cases.jsonl"
    c.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in CASES), encoding="utf-8")
    p = tmp_path / "p.jsonl"
    p.write_text(json.dumps({"id": "Z1", "raw": '{"entscheidung":"frei","merkmale":[]}'}) + "\n", encoding="utf-8")
    return ["--cases", str(c), "--out", str(tmp_path / "o"), "--seed-version", "v1", "--set-version", "v2",
            "--detector", "regex", "--detector", f"tuned=file:{p}", "--detector", f"base=file:{p}", *extra]


def test_weights_in_provenance_row(tmp_path):
    assert measure.main(_argv(tmp_path, "--provenance", f"tuned:seed=v1,runtime=mlx,quant=bf16,weights={SHA}")) == 0
    d = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))
    w = {r["detector"]: r["weights"] for r in d["results"]}
    assert w["tuned"] == w["tuned+net"] == SHA
    assert w["base"] is None and w["regex"] is None and w["net only"] is None
    md = (tmp_path / "o" / "result.md").read_text(encoding="utf-8").splitlines()
    assert SHA in next(x for x in md if x.startswith("| Weights sha256 |"))


@pytest.mark.parametrize("w", ["abc", "g" * 64, "AB" * 31, "ab" * 33, ""])
def test_bad_weights_exit_2(tmp_path, w):
    assert measure.main(_argv(tmp_path, "--provenance", f"tuned:weights={w}")) == 2


SHARDS = ("1c29cbb46fb4c388bb46d73b8aa6998569d22f1137ac6cecb282ca22340232a3",
          "bae7c617cd8811569b82f8e3047da06a4b74002e789b4d8cc7c041a71263bddb")


def test_weights_several_shards(tmp_path):
    """pruef-11: one sha256 per shard, '+'-joined in shard file name order; stored joined and lower case, the
    table cuts each to 12 hex and names the shard count; a single value stays as before."""
    w = SHARDS[0] + "+" + SHARDS[1].upper()
    assert measure.main(_argv(tmp_path, "--provenance", f"tuned:weights={w}")) == 0
    d = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))
    r = {x["detector"]: x for x in d["results"]}
    assert r["tuned"]["weights"] == r["tuned+net"]["weights"] == "+".join(SHARDS)
    md = (tmp_path / "o" / "result.md").read_text(encoding="utf-8").splitlines()
    zeile = next(x for x in md if x.startswith("| Weights sha256 |"))
    assert f"{SHARDS[0][:12]}…+{SHARDS[1][:12]}… (2 shards)" in zeile and SHARDS[1] not in zeile


@pytest.mark.parametrize("w", [SHARDS[0] + "+", "+" + SHARDS[0], SHARDS[0] + "++" + SHARDS[1],
                               SHARDS[0] + "+abc", SHARDS[0] + "+" + SHARDS[0], SHARDS[0] + "+" + SHARDS[0].upper()])
def test_bad_shard_weights_exit_2(tmp_path, w):
    assert measure.main(_argv(tmp_path, "--provenance", f"tuned:weights={w}")) == 2


@pytest.mark.parametrize("w", ["0" * 64, "f" * 64, "ab" * 32, "0123456789abcdef" * 4, SHARDS[0] + "+" + "0" * 64])
def test_placeholder_weights_exit_2(tmp_path, w, capsys):
    """bau-7 R1 Fund 2: an obvious placeholder is no model identity."""
    assert measure.main(_argv(tmp_path, "--provenance", f"tuned:weights={w}")) == 2
    assert "placeholder" in capsys.readouterr().err


def test_same_weights_two_rows_warns(tmp_path, capsys):
    """bau-7 R1 Fund 2: the same sha256 for two rows with different seeds is a WARNING, the run goes on."""
    assert measure.main(_argv(tmp_path, "--provenance", f"tuned:seed=v2,weights={SHA}",
                              "--provenance", f"base:seed=none,weights={SHA}")) == 0
    err = capsys.readouterr().err
    assert "WARNING" in err and "same weights" in err and "seed v2" in err and "seed none" in err


def test_different_weights_no_warning(tmp_path, capsys):
    assert measure.main(_argv(tmp_path, "--provenance", f"tuned:weights={SHARDS[0]}",
                              "--provenance", f"base:weights={SHARDS[1]}")) == 0
    assert "same weights" not in capsys.readouterr().err
