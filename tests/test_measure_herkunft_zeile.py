# PRUEFLING: measure.py
"""Fund 23 (pruef-4): provenance per row. --seed-version must be v<digits>[a-z] (v1b: fifth run) or none,
--set-version v<digits> or none (else exit 2);
--provenance label:seed=..,runtime=..,quant=.. sets it per detector, the rest inherit --seed-version, base models
can carry seed none; result.json and result.md show seed, runtime and quant per row. Invented data only."""
import json

import pytest

import measure

CASES = [{"id": "Z1", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [],
          "falle": "-"}]


def _argv(tmp_path, *extra, seed="v2", set_="v2"):
    c = tmp_path / "cases.jsonl"
    c.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in CASES), encoding="utf-8")
    p = tmp_path / "p.jsonl"
    p.write_text(json.dumps({"id": "Z1", "raw": '{"entscheidung":"frei","merkmale":[]}'}) + "\n", encoding="utf-8")
    return ["--cases", str(c), "--out", str(tmp_path / "o"), "--seed-version", seed, "--set-version", set_,
            "--detector", "regex", "--detector", f"base=file:{p}", "--detector", f"tuned-a=file:{p}",
            "--detector", f"tuned-b=file:{p}", *extra]


def _rows(tmp_path):
    d = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))
    return {r["detector"]: (r["seed_version"], r["runtime"], r["quant"]) for r in d["results"]}


@pytest.mark.parametrize("seed,set_", [("2", "v2"), ("V2", "v2"), ("v2bb", "v2"), ("v2B", "v2"), ("1b", "v2"),
                                       ("v", "v2"), ("", "v2"), ("v2", "latest"), ("v2", "v"), ("v2", "v2b")])
def test_versions_must_be_v_digits_or_none(tmp_path, seed, set_):
    assert measure.main(_argv(tmp_path, seed=seed, set_=set_)) == 2


@pytest.mark.parametrize("seed,set_", [("none", "v2"), ("v12", "v1"), ("v1b", "v2")])
def test_valid_versions_pass(tmp_path, seed, set_):
    assert measure.main(_argv(tmp_path, seed=seed, set_=set_)) == 0


def test_provenance_per_row_with_inheritance(tmp_path):
    assert measure.main(_argv(tmp_path, "--provenance", "base:seed=none,runtime=mlx,quant=bf16",
                              "--provenance", "tuned-a:seed=v1,runtime=mlx,quant=4bit")) == 0
    r = _rows(tmp_path)
    assert r["base"] == r["base+net"] == ("none", "mlx", "bf16")
    assert r["tuned-a"] == r["tuned-a+net"] == ("v1", "mlx", "4bit")
    assert r["tuned-b"] == ("v2", None, None)                # no entry: inherits --seed-version
    assert r["regex"][0] == "none" and r["net only"][0] == "none"   # no training seed behind the regex bar
    md = (tmp_path / "o" / "result.md").read_text(encoding="utf-8").splitlines()
    seed = next(x for x in md if x.startswith("| Seed |"))
    assert "none" in seed and "v1" in seed and "v2" in seed
    assert "bf16" in next(x for x in md if x.startswith("| Quant |"))
    assert "mlx" in next(x for x in md if x.startswith("| Runtime |"))


@pytest.mark.parametrize("prov", ["nobody:seed=v1", "base:seed=2", "base:colour=red", "base", "base:seed",
                                  "base:runtime=ml x", "base:seed=v1,seed=v2"])
def test_bad_provenance_exit_2(tmp_path, prov):
    assert measure.main(_argv(tmp_path, "--provenance", prov)) == 2


def test_provenance_twice_for_one_label_exit_2(tmp_path):
    assert measure.main(_argv(tmp_path, "--provenance", "base:seed=none", "--provenance", "base:quant=bf16")) == 2
