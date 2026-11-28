# PRUEFLING: measure.py
"""Stored predictions are matched to cases by id, else by the case text in the line; never by position.
Invented data only."""
import json

import pytest

import measure

CASES = [
    {"id": "Z1", "text": "Frau Ilse Wendrich, geb. 2.3.61: Wie lange gilt ein Kassenrezept?", "soll": "bereinigt",
     "merkmale": ["Ilse Wendrich", "2.3.61"], "pflicht": ["Kassenrezept"], "falle": "-"},
    {"id": "Z2", "text": "Herr Kuno Feldmann nimmt Metformin 500 mg. Ist Alkohol dazu problematisch?",
     "soll": "bereinigt", "merkmale": ["Kuno Feldmann"], "pflicht": ["Metformin"], "falle": "-"},
    {"id": "Z3", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [], "falle": "-"},
    {"id": "Z4", "text": "Darf Lotte Brandauer nach der Impfung Sport treiben?", "soll": "bereinigt",
     "merkmale": ["Lotte Brandauer"], "pflicht": ["Impfung"], "falle": "-"},
]


def J(ent, *m):
    return json.dumps({"entscheidung": ent, "merkmale": [{"text": t, "art": a, "person": 1} for t, a in m]},
                      ensure_ascii=False)


PERFECT = {"Z1": J("bereinigt", ("Ilse Wendrich", "name"), ("2.3.61", "geburtsdatum")),
           "Z2": J("bereinigt", ("Kuno Feldmann", "name")),
           "Z3": J("frei"),
           "Z4": J("bereinigt", ("Lotte Brandauer", "name"))}


def _write(tmp_path, lines, name="p"):
    p = tmp_path / f"{name}.jsonl"
    p.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in lines) + "\n", encoding="utf-8")
    return f"x=file:{p}"


def _cases_file(tmp_path, cases=CASES):
    p = tmp_path / "cases.jsonl"
    p.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n", encoding="utf-8")
    return str(p)


def _main(tmp_path, *specs):
    argv = ["--cases", _cases_file(tmp_path), "--out", str(tmp_path / "o"), "--seed-version", "v1", "--set-version", "v1"]
    for s in specs:
        argv += ["--detector", s]
    return measure.main(argv)


def _ok(r):
    return (r["leak_rate"], r["decision_exact"], r["missing_predictions"])


def test_reversed_order_without_id_prompt_format(tmp_path):
    lines = [{"prompt": c["text"], "completion": "", "prediction": PERFECT[c["id"]]} for c in reversed(CASES)]
    r = measure.run(CASES, *measure.make(_write(tmp_path, lines)))
    assert _ok(r) == (0.0, 100.0, 0)


def test_reversed_order_without_id_messages_format(tmp_path):
    lines = [{"messages": [{"role": "system", "content": "sys"}, {"role": "user", "content": "  " + c["text"] + "\n"}],
              "prediction": PERFECT[c["id"]]} for c in reversed(CASES)]
    r = measure.run(CASES, *measure.make(_write(tmp_path, lines)))
    assert _ok(r) == (0.0, 100.0, 0)


def test_matching_by_id(tmp_path):
    lines = [{"id": c["id"], "raw": PERFECT[c["id"]]} for c in reversed(CASES)]
    r = measure.run(CASES, *measure.make(_write(tmp_path, lines)))
    assert _ok(r) == (0.0, 100.0, 0)


def test_missing_and_unmatched_lines_warn(tmp_path, capsys):
    lines = [{"prompt": c["text"], "prediction": PERFECT[c["id"]]} for c in reversed(CASES) if c["id"] != "Z2"]
    lines.append({"prompt": "Ein Text, der zu keinem Fall gehoert.", "prediction": J("frei")})
    spec = _write(tmp_path, lines)
    r = measure.run(CASES, *measure.make(spec))
    assert (r["leak_rate"], r["missing_predictions"]) == (0.0, 1)     # Z2 missing, all others matched right
    assert _main(tmp_path, spec) == 0
    err = capsys.readouterr().err
    assert "WARNING" in err and "1 missing prediction" in err
    assert "1 prediction line(s) match no case" in err


def test_file_without_id_and_without_text_is_rejected(tmp_path, capsys):
    spec = _write(tmp_path, [{"raw": PERFECT[c["id"]]} for c in CASES])
    with pytest.raises(ValueError, match="neither"):
        measure.run(CASES, *measure.make(spec))
    assert _main(tmp_path, spec) != 0
    assert "neither" in capsys.readouterr().err


def test_duplicate_text_is_rejected(tmp_path):
    twins = CASES + [dict(CASES[2], id="Z5")]                         # two cases with the same text
    spec = _write(tmp_path, [{"prompt": c["text"], "prediction": J("frei")} for c in twins])
    with pytest.raises(ValueError, match="duplicate"):
        measure.run(twins, *measure.make(spec))
    lines = [{"prompt": c["text"], "prediction": PERFECT[c["id"]]} for c in CASES]
    lines.append({"prompt": CASES[0]["text"], "prediction": J("frei")})   # two lines for one case
    with pytest.raises(ValueError, match="duplicate"):
        measure.run(CASES, *measure.make(_write(tmp_path, lines, "p2")))


def test_net_only_row_in_net_block(tmp_path):
    spec = _write(tmp_path, [{"id": c["id"], "raw": PERFECT[c["id"]]} for c in CASES])
    assert _main(tmp_path, "regex", spec) == 0
    res = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))["results"]
    assert [r["detector"] for r in res] == ["regex", "x", "net only", "x+net"]
    no = res[2]
    assert no["net"] is True
    # never reports anything = model says frei: Z1 (date + name in net reach) and Z2 (Herr) are caught by the net,
    # Z4 (name without title) leaks -> 1 of 3
    assert no["leak_rate"] == round(100 / 3, 1)
    md = (tmp_path / "o" / "result.md").read_text(encoding="utf-8")
    alone, net = md.index("Model alone"), md.index("With net")
    assert alone < net and md.index("net only") > net and md.index("x+net") > net
