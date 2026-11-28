# PRUEFLING: measure.py
"""Every result.json says where it came from (commit, seed and set version, model id, time) and keeps the raw
model output per case in raw.jsonl next to it; result.md shows each percentage as "n of N". Invented data only."""
import json
import re

import pytest

import measure
from core.detect import ModelDetector

CASES = [
    {"id": "H1", "text": "Frau Ilse Wendrich, geb. 2.3.61: Wie lange gilt ein Kassenrezept?", "soll": "bereinigt",
     "merkmale": ["Ilse Wendrich", "2.3.61"], "pflicht": ["Kassenrezept"], "falle": "-"},
    {"id": "H2", "text": "Darf Lotte Brandauer nach der Impfung Sport treiben?", "soll": "bereinigt",
     "merkmale": ["Lotte Brandauer"], "pflicht": ["Impfung"], "falle": "-"},
    {"id": "H3", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [], "falle": "-"},
]
RAW = {"H1": json.dumps({"entscheidung": "bereinigt", "merkmale": [{"text": "Ilse Wendrich", "art": "name", "person": 1},
                                                                  {"text": "2.3.61", "art": "geburtsdatum", "person": 1}]}),
       "H2": json.dumps({"entscheidung": "frei", "merkmale": []}),          # leaks
       "H3": "kaputt"}


def _setup(tmp_path):
    c = tmp_path / "cases.jsonl"
    c.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in CASES) + "\n", encoding="utf-8")
    p = tmp_path / "p.jsonl"
    p.write_text("\n".join(json.dumps({"id": i, "raw": r}) for i, r in RAW.items()) + "\n", encoding="utf-8")
    return str(c), f"m=file:{p}"


def _argv(tmp_path, *extra):
    c, spec = _setup(tmp_path)
    return ["--cases", c, "--detector", spec, "--detector", "regex", "--out", str(tmp_path / "o"), *extra]


def test_seed_and_set_version_are_required(tmp_path):
    with pytest.raises(SystemExit) as e:
        measure.main(_argv(tmp_path))
    assert e.value.code != 0


def test_result_json_carries_provenance(tmp_path):
    assert measure.main(_argv(tmp_path, "--seed-version", "v3", "--set-version", "v1")) == 0
    d = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))
    assert re.fullmatch(r"[0-9a-f]{7,40}(-dirty)?", d["commit"]), d["commit"]
    assert (d["seed_version"], d["set_version"]) == ("v3", "v1")
    assert re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", d["created"])
    ids = {r["detector"]: r["model"] for r in d["results"]}
    assert ids["m"].startswith("file:") and ids["regex"] == "regex" and ids["m+net"] == ids["m"]


def test_raw_outputs_next_to_result(tmp_path):
    assert measure.main(_argv(tmp_path, "--seed-version", "v1", "--set-version", "v1")) == 0
    rows = [json.loads(x) for x in (tmp_path / "o" / "raw.jsonl").read_text(encoding="utf-8").splitlines()]
    mine = {r["id"]: r["raw"] for r in rows if r["detector"] == "m"}
    assert mine == RAW
    assert {r["detector"] for r in rows} == {"m", "regex"}           # the +net rows reuse these outputs
    assert all(set(r) == {"id", "detector", "raw", "latency_ms"} for r in rows)


def test_result_md_shows_n_of_N(tmp_path):
    assert measure.main(_argv(tmp_path, "--seed-version", "v1", "--set-version", "v1")) == 0
    md = (tmp_path / "o" / "result.md").read_text(encoding="utf-8")
    m_col = next(line for line in md.splitlines() if line.startswith("| Leak rate % |"))
    assert "50.0 (1 of 2)" in m_col, m_col                              # H2 leaks, H1 not; H3 has no item
    assert "66.7 (2 of 3)" in md                                        # schema-conformant for m: H3 broken


def test_model_id_falls_back_to_url_when_server_is_down():
    k = measure.kennung("base", ModelDetector("http://127.0.0.1:9", label="base"))
    assert k["model"] == "http://127.0.0.1:9 (UNVERIFIED: no weights sha256)"      # pruef-10 F46: never silent
    assert k["server_reported_error"].startswith("server not reachable")
