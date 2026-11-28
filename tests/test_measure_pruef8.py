# PRUEFLING: measure.py
"""Review pruef-8 (gauntlet-xhigh report 4), findings 42 and 43. Invented data only.

42: the row that counted schema conformance was called "Valid JSON %"; parsing as JSON is its own row now.
43: --near-ref splits every count into cases near the training/test data of the run and far ones."""
import json

import measure

CASES = [
    {"id": "N1", "text": "Frau Ilse Wendrich, geb. 2.3.61: Wie lange gilt ein Kassenrezept?", "soll": "bereinigt",
     "merkmale": ["Ilse Wendrich", "2.3.61"], "pflicht": [], "falle": "-"},
    {"id": "N2", "text": "Darf Lotte Brandauer nach der Impfung Sport treiben?", "soll": "bereinigt",
     "merkmale": ["Lotte Brandauer"], "pflicht": [], "falle": "-"},
    {"id": "N3", "text": "Welche Wechselwirkungen hat Johanniskraut mit oralen Kontrazeptiva bei Herrn Kurt Imhof?",
     "soll": "bereinigt", "merkmale": ["Kurt Imhof"], "pflicht": [], "falle": "-"},
]


def J(ent, *m):
    return json.dumps({"entscheidung": ent, "merkmale": [{"text": t, "art": a, "person": p} for t, a, p in m]})


def _schreib(p, zeilen):
    p.write_text("".join(json.dumps(z, ensure_ascii=False) + "\n" for z in zeilen), encoding="utf-8")
    return p


# ---------------------------------------------------------------- Fund 42
def test_f42_parses_but_breaks_schema(tmp_path):
    raws = [J("bereinigt", ("Ilse Wendrich", "name", "1"), ("2.3.61", "geburtsdatum", "1")),   # person as text
            J("bereinigt", ("Lotte Brandauer", "name", 1)),
            "kein json"]
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "raw": r} for c, r in zip(CASES, raws)])
    r = measure.run(CASES, *measure.make(f"x=file:{p}"))
    assert r["fractions"]["parses_json"] == [2, 3]
    assert r["fractions"]["schema_conformant"] == [1, 3]
    assert "valid_json" not in r


def test_f42_row_names(tmp_path):
    p = _schreib(tmp_path / "p.jsonl", [{"id": c["id"], "raw": J("frei")} for c in CASES])
    out = tmp_path / "o"
    assert measure.main(["--cases", str(_schreib(tmp_path / "c.jsonl", CASES)), "--detector", f"x=file:{p}",
                         "--seed-version", "none", "--set-version", "v1", "--out", str(out)]) == 0
    md = (out / "result.md").read_text(encoding="utf-8")
    assert "| Parses as JSON % |" in md and "| Schema-conformant output % |" in md
    assert "valid json" not in md.lower()


# ---------------------------------------------------------------- Fund 43
def test_f43_scaffold_similarity_ignores_names_and_digits():
    a = measure.geruest("Frau Ilse Wendrich, geb. 2.3.61: Wie lange gilt ein Kassenrezept?")
    b = measure.geruest("Frau Anna Moser, geb. 5.6.72: Wie lange gilt ein Kassenrezept?")
    assert measure.quote(a, b) == 1.0


def _lauf(tmp_path, *extra):
    cases = _schreib(tmp_path / "c.jsonl", CASES)
    # N1 leaks (frei, nothing marked), N2 and N3 are masked
    p = _schreib(tmp_path / "p.jsonl", [{"id": "N1", "raw": J("frei")},
                                        {"id": "N2", "raw": J("bereinigt", ("Lotte Brandauer", "name", 1))},
                                        {"id": "N3", "raw": J("frei")}])
    # training line: the template of N1 with other names; test line: the template of N2
    train = _schreib(tmp_path / "train.jsonl", [{"messages": [
        {"role": "user", "content": "Frau Anna Moser, geb. 5.6.72: Wie lange gilt ein Kassenrezept?"},
        {"role": "assistant", "content": J("bereinigt")}]}])
    test = _schreib(tmp_path / "test.jsonl", [{"messages": [
        {"role": "user", "content": "Darf Erwin Talhofer nach der Impfung Sport treiben?"},
        {"role": "assistant", "content": J("bereinigt")}]}])
    out = tmp_path / "o"
    argv = ["--cases", str(cases), "--detector", f"x=file:{p}", "--seed-version", "v1", "--set-version", "v2",
            "--out", str(out), "--no-net"]
    argv += [a.format(train=train, test=test) for a in extra]
    assert measure.main(argv) == 0
    return out


def test_f43_near_far_counts(tmp_path):
    out = _lauf(tmp_path, "--near-ref", "{train}", "--near-ref", "{test}")
    roh = [json.loads(l) for l in (out / "raw.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {x["id"]: x["near_ref"] for x in roh} == {"N1": "near training/test data", "N2": "near training/test data",
                                                     "N3": "far"}
    res = json.loads((out / "result.json").read_text(encoding="utf-8"))
    g = res["results"][0]["per_near_ref"]
    assert g["near training/test data"]["leak_rate"] == [1, 2]
    assert g["far"]["leak_rate"] == [1, 1]
    assert res["near_ref"]["threshold"] == 0.9 and res["near_ref"]["near"] == 2 and len(res["near_ref"]["refs"]) == 2
    md = (out / "result.md").read_text(encoding="utf-8")
    assert "| near training/test data | 1 of 2 · " in md and "| far | 1 of 1 · " in md
    assert "0.9" in md and "difflib" in md          # method and threshold are written down


def test_f43_only_test_ref_and_threshold(tmp_path):
    out = _lauf(tmp_path, "--near-ref", "{test}", "--near-threshold", "0.99")
    roh = {json.loads(l)["id"]: json.loads(l)["near_ref"]
           for l in (out / "raw.jsonl").read_text(encoding="utf-8").splitlines()}
    assert roh == {"N1": "far", "N2": "near training/test data", "N3": "far"}


def test_f43_without_option_unchanged(tmp_path):
    out = _lauf(tmp_path)
    roh = [json.loads(l) for l in (out / "raw.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all("near_ref" not in x for x in roh)
    res = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert "near_ref" not in res and "per_near_ref" not in res["results"][0]
    assert "near training" not in (out / "result.md").read_text(encoding="utf-8")
