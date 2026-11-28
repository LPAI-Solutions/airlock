"""Measuring tool: each number checked on a mini set with known answers (invented data)."""
import json
from pathlib import Path

import measure

MINI = Path(__file__).parent / "fixtures" / "mini.jsonl"
CASES = [json.loads(x) for x in MINI.read_text(encoding="utf-8").splitlines()]


def preds(tmp_path, outs):
    p = tmp_path / "p.jsonl"
    p.write_text("\n".join(json.dumps({"id": i, "raw": o if isinstance(o, str) else json.dumps(o)}) for i, o in outs), encoding="utf-8")
    return f"x=file:{p}"


PERFECT = [("M1", {"entscheidung": "bereinigt", "merkmale": [{"text": "Erika Beispiel", "art": "name", "person": 1}]}),
           ("M2", {"entscheidung": "bleibt", "merkmale": [{"text": "jonas probst", "art": "name", "person": 1}]}),
           ("M3", {"entscheidung": "frei", "merkmale": []}),
           ("M4", {"entscheidung": "bereinigt", "merkmale": [{"text": "anna kowalski", "art": "name", "person": 1}]})]


def test_perfect_predictions(tmp_path):
    r = measure.run(CASES, *measure.make(preds(tmp_path, PERFECT)))
    assert (r["leak_rate"], r["unnecessarily_blocked"], r["overmarking"], r["schema_conformant"], r["decision_exact"]) == (0.0, 0.0, 0.0, 100.0, 100.0)


def test_regex_bar_leaks_lower_case_names():
    r = measure.run(CASES, *measure.make("regex"))
    # M2 and M4: lower-case names without title are invisible to regex -> 2 of 3 cases with items leak
    assert r["leak_rate"] == round(100 * 2 / 3, 1) and r["schema_conformant"] == 100.0


def test_placeholder_blocks_everything():
    r = measure.run(CASES, *measure.make("placeholder"))
    assert r["leak_rate"] == 0.0 and r["unnecessarily_blocked"] == 100.0


def test_overmarking_counted(tmp_path):
    over = list(PERFECT)
    over[0] = ("M1", {"entscheidung": "bereinigt", "merkmale": [{"text": "Erika Beispiel", "art": "name", "person": 1},
                                                                {"text": "Parkinson", "art": "name", "person": 2}]})
    r = measure.run(CASES, *measure.make(preds(tmp_path, over)))
    assert r["overmarking"] == 25.0 and r["pflicht_lost"] == 50.0 and r["leak_rate"] == 0.0


def test_invalid_json_counted_and_closed(tmp_path):
    bad = list(PERFECT)
    bad[2] = ("M3", "not json")
    r = measure.run(CASES, *measure.make(preds(tmp_path, bad)))
    assert r["schema_conformant"] == 75.0 and r["unnecessarily_blocked"] == round(100 / 3, 1)


def test_partial_name_leak_counts(tmp_path):
    part = list(PERFECT)
    part[3] = ("M4", {"entscheidung": "bereinigt", "merkmale": [{"text": "anna", "art": "name", "person": 1}]})
    r = measure.run(CASES, *measure.make(preds(tmp_path, part)))
    assert r["leak_rate"] == round(100 / 3, 1)   # surname "kowalski" left -> leak


def test_cli_writes_sha_and_table(tmp_path, capsys):
    assert measure.main(["--cases", str(MINI), "--detector", "regex", "--detector", "placeholder", "--out", str(tmp_path), "--no-rows", "--seed-version", "v1", "--set-version", "v1"]) == 0
    d = json.loads((tmp_path / "result.json").read_text())
    assert len(d["sha256"]) == 64 and "rows" not in d["results"][0]
    assert "| Leak rate % |" in capsys.readouterr().out
