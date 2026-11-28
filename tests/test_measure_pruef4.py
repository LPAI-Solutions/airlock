# PRUEFLING: measure.py
"""Review pruef-4 on 6bdfde0: Distil prediction files, blind set output, id against text, raw.jsonl replay.
Invented data only."""
import json
import re

import pytest

import measure

CASES = [
    {"id": "Q1", "text": "Frau Ilse Wendrich, geb. 2.3.61: Wie lange gilt ein Kassenrezept?", "soll": "bereinigt",
     "merkmale": ["Ilse Wendrich", "2.3.61"], "pflicht": [], "falle": "-"},
    {"id": "Q2", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [], "falle": "-"},
    {"id": "Q3", "text": "Darf Lotte Brandauer nach der Impfung Sport treiben?", "soll": "bereinigt",
     "merkmale": ["Lotte Brandauer"], "pflicht": [], "falle": "-"},
]


def J(ent, *m):
    return json.dumps({"entscheidung": ent, "merkmale": [{"text": t, "art": a, "person": 1} for t, a in m]})


PERFECT = {"Q1": J("bereinigt", ("Ilse Wendrich", "name"), ("2.3.61", "geburtsdatum")), "Q2": J("frei"),
           "Q3": J("bereinigt", ("Lotte Brandauer", "name"))}


def _schreib(p, zeilen):
    p.write_text("".join(json.dumps(z, ensure_ascii=False) + "\n" for z in zeilen), encoding="utf-8")
    return p


def _main(tmp_path, *detectors, out="o", extra=()):
    cp = _schreib(tmp_path / "cases.jsonl", CASES)
    argv = ["--cases", str(cp), "--seed-version", "v1", "--set-version", "v1", "--out", str(tmp_path / out), *extra]
    for d in detectors:
        argv += ["--detector", d]
    return measure.main(argv)


def _res(tmp_path, out="o"):
    return {r["detector"]: r for r in json.loads((tmp_path / out / "result.json").read_text(encoding="utf-8"))["results"]}


# F15: Distil format, prediction as {role, content}
def test_distil_prediction_dict_uses_content(tmp_path):
    zeilen = [{"prompt": [{"role": "system", "content": "SYS"}, {"role": "user", "content": c["text"]}],
               "completion": {"role": "assistant", "content": J("bleibt")},        # gold, never the prediction
               "prediction": {"role": "assistant", "content": PERFECT[c["id"]]}} for c in CASES]
    r = measure.run(CASES, *measure.make(f"m=file:{_schreib(tmp_path / 'p.jsonl', zeilen)}"))
    assert (r["leak_rate"], r["decision_exact"], r["schema_conformant"]) == (0.0, 100.0, 100.0)


def test_file_detector_mostly_invalid_warns_loudly(tmp_path, capsys):
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "raw": "kein json"} for c in CASES])
    assert _main(tmp_path, f"m=file:{p}") == 0
    err = capsys.readouterr().err
    assert "WARNING: m: only 0 of 3 outputs schema-conformant" in err
    assert "WARNING: m: only 0 of 3 outputs schema-conformant" in (tmp_path / "o" / "result.md").read_text(encoding="utf-8")


# F17: --no-rows writes no case text and no raw outputs
def test_no_rows_writes_no_raw_outputs(tmp_path):
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "raw": PERFECT[c["id"]]} for c in CASES])
    assert _main(tmp_path, f"m=file:{p}", extra=["--no-rows"]) == 0
    out = tmp_path / "o"
    assert not (out / "raw.jsonl").exists()
    alles = "".join(f.read_text(encoding="utf-8") for f in out.iterdir())
    assert not [w for w in ("Wendrich", "Brandauer", "2.3.61", "Privatrezept") if w in alles]


# P1: a line with id AND text must match the case of that id
def test_id_and_text_conflict_is_missing_and_warned(tmp_path, capsys):
    tausch = {"Q1": "Q3", "Q3": "Q1", "Q2": "Q2"}
    text = {c["id"]: c["text"] for c in CASES}
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "prompt": text[tausch[c["id"]]], "raw": PERFECT[c["id"]]}
                                        for c in CASES])
    assert _main(tmp_path, f"m=file:{p}") == 0
    assert _res(tmp_path)["m"]["missing_predictions"] == 2
    assert "2 prediction line(s) carry a text that is not the text of the case with their id" in capsys.readouterr().err


def test_id_and_matching_text_is_fine(tmp_path):
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "prompt": "  " + c["text"], "raw": PERFECT[c["id"]]}
                                        for c in CASES])
    r = measure.run(CASES, *measure.make(f"m=file:{p}"))
    assert (r["missing_predictions"], r["leak_rate"]) == (0, 0.0)


# P3: raw.jsonl replays with the same numbers; a label not in the file is an error
def test_raw_jsonl_replays(tmp_path):
    half = dict(PERFECT, Q3=J("frei"))
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "raw": half[c["id"]]} for c in CASES[:2]] +
                 [{"id": "Q3", "raw": "kaputt"}])
    assert _main(tmp_path, "regex", f"m=file:{p}", out="a") == 0
    raw = tmp_path / "a" / "raw.jsonl"
    assert _main(tmp_path, f"m=file:{raw}", f"regex=file:{raw}", out="b") == 0
    a, b = _res(tmp_path, "a"), _res(tmp_path, "b")
    for det in ("m", "m+net", "regex"):
        for k in ("leak_rate", "unnecessarily_blocked", "decision_exact", "schema_conformant", "missing_predictions"):
            assert a[det][k] == b[det][k], (det, k, a[det][k], b[det][k])
    with pytest.raises(ValueError, match="no line for detector 'x'"):
        measure.make(f"x=file:{raw}")


# F15: an unknown prediction format stops the run, never silently invalid
@pytest.mark.parametrize("zeile", [{"id": "Q1", "prediction": {"role": "assistant"}},
                                   {"id": "Q1", "prediction": ["frei"]},
                                   {"id": "Q1", "prediction": 3},
                                   {"id": "Q1", "completion": J("frei")}])
def test_unknown_prediction_format_is_rejected(tmp_path, zeile, capsys):
    p = _schreib(tmp_path / "p.jsonl", [zeile])
    with pytest.raises(ValueError, match="prediction"):
        measure.make(f"m=file:{p}")
    assert _main(tmp_path, f"m=file:{p}") != 0
    assert "ERROR" in capsys.readouterr().err


def test_schema_object_as_prediction_still_read(tmp_path):
    zeilen = [{"id": c["id"], "prediction": json.loads(PERFECT[c["id"]])} for c in CASES]
    r = measure.run(CASES, *measure.make(f"m=file:{_schreib(tmp_path / 'p.jsonl', zeilen)}"))
    assert (r["leak_rate"], r["schema_conformant"]) == (0.0, 100.0)


# F17 (client decision): blind set measured into a folder outside the repo, sums per class, language, trap only
def test_no_rows_outside_repo_sums_per_class_language_trap(tmp_path):
    cases = [dict(c, sprache=s, falle=f) for c, s, f in zip(CASES, ("de", "en", "de"), ("F1", "-", "F1"))]
    cp = _schreib(tmp_path / "cases.jsonl", cases)
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "raw": PERFECT[c["id"]] if c["id"] != "Q3" else J("frei")}
                                        for c in CASES])
    out = tmp_path / "ausserhalb" / "blind-1"
    assert measure.main(["--cases", str(cp), "--detector", f"m=file:{p}", "--seed-version", "v1",
                         "--set-version", "v1", "--out", str(out), "--no-rows"]) == 0
    assert sorted(f.name for f in out.iterdir()) == ["result.json", "result.md"]
    m = {r["detector"]: r for r in json.loads((out / "result.json").read_text(encoding="utf-8"))["results"]}["m"]
    assert "rows" not in m
    assert m["per_language"]["de"]["leak_rate"] == [1, 2] and m["per_language"]["en"]["leak_rate"] == [0, 0]
    assert m["per_class"]["bereinigt"]["leak_rate"] == [1, 2] and m["per_class"]["frei"]["n"] == 1
    assert m["per_trap"]["F1"]["leak_rate"] == [1, 2]
    md = (out / "result.md").read_text(encoding="utf-8")
    assert "Per language" in md and "1 of 2" in md


def test_gitignore_keeps_blind_measurements_out():
    from pathlib import Path
    assert "messung/blind*" in (Path(measure.__file__).parent / ".gitignore").read_text(encoding="utf-8").split()


@pytest.mark.parametrize("name", ["data/x-fremd.jsonl", "data/fremdtest-v1.jsonl", "data/x-blind.jsonl",
                                  "data/blind-v2.jsonl", "data/x-jarvine.jsonl", "data/jarvine.jsonl"])
def test_gitignore_keeps_foreign_and_blind_data_out(name):
    """Fund 19: foreign/blind sets under data/ are never committed (attrappe names, no file needed)."""
    import subprocess
    from pathlib import Path
    hier = Path(measure.__file__).parent
    r = subprocess.run(["git", "-C", str(hier), "check-ignore", "-q", name], capture_output=True)
    assert r.returncode == 0, f"{name} is not ignored"
    getrackt = subprocess.run(["git", "-C", str(hier), "ls-files", "data"], capture_output=True, text=True).stdout
    assert not [p for p in getrackt.split() if re.search("fremd|blind|jarvine", p)]
