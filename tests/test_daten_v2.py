"""Seed v2, devtest v2 and Distil test v2 (distil/seed-v2/, data/devtest-v2.jsonl, data/distiltest-v2.jsonl):
the repo's own checkers accept every line, no brief literal, no overlap of the Distil test with any devtest,
the upload folder carries unchanged copies of job_description and configs, and the gold round trip holds."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import measure
from core.gate import check
from core.markers import restore
from core.detect import Verdict

ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "distil" / "seed-v2"
sys.path.insert(0, str(ROOT / "data"))
import make_testset_v2 as gen  # noqa: E402


def _lies(p):
    return [json.loads(z) for z in p.read_text(encoding="utf-8").splitlines() if z.strip()]


def _aus_messages(p, prefix):
    out = []
    for d in _lies(p):
        msgs = d["messages"]
        user = next(m["content"] for m in msgs if m["role"] == "user")
        a = json.loads(next(m["content"] for m in msgs if m["role"] == "assistant"))
        out.append({"id": f"{prefix}{len(out) + 1}", "text": user, "soll": a["entscheidung"], "merkmale": a["merkmale"],
                    "pflicht": []})
    return out


DEV2 = _lies(gen.DEVTEST_V2)
TEST2 = _lies(gen.DISTILTEST_V2)
SEED2 = _aus_messages(V2 / "train.jsonl", "S2-")


def _run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)


def test_seed_v2_passes_check_seed():
    r = _run("distil/check_seed.py", "distil/seed-v2/train.jsonl")
    assert r.returncode == 0, r.stdout
    assert r.stdout.rstrip().endswith("| 0 errors")


def test_distil_test_v2_lines_pass_check_seed():
    # check_seed's count targets (40 lines, 15/12/13) are for the seed; every per-line rule must hold
    r = _run("distil/check_seed.py", "distil/seed-v2/test.jsonl")
    zeilen_fehler = [z for z in r.stdout.splitlines() if z.startswith("ERROR line") or "job_description" in z]
    assert zeilen_fehler == []
    assert "lines 60 |" in r.stdout


def test_generator_v2_check():
    r = _run("data/make_testset_v2.py", "--check")
    assert r.returncode == 0, r.stdout
    assert r.stdout.rstrip().endswith("0 errors")


def test_measure_accepts_v2_cases():
    measure.pruefe_faelle(DEV2)
    measure.pruefe_faelle(TEST2)
    measure.pruefe_faelle(SEED2)


@pytest.mark.parametrize("name", ["job_description.json", "config.yaml", "config-1.7b.yaml"])
def test_upload_folder_copies_unchanged(name):
    assert (V2 / name).read_bytes() == (ROOT / "distil" / name).read_bytes()


def test_no_brief_literal_in_seed_v2():
    treffer = [(c["id"], lit) for c in SEED2 for lit in gen.VORGABE_LITERALE if lit.lower() in c["text"].lower()]
    assert treffer == []


def test_distil_test_v2_not_line_equal_to_any_devtest():
    for b in (ROOT / "data/devtest.jsonl", gen.DEVTEST_V2, ROOT / "distil/test.jsonl", V2 / "train.jsonl"):
        assert gen.ueberlapp(V2 / "test.jsonl", b) == (0, 0), b


def test_v1_files_untouched_by_v2_ids():
    # v1 and v2 never mix: devtest v2 ids V…, Distil test v2 ids T…, devtest v1 ids G…
    assert all(c["id"].startswith("V") for c in DEV2) and all(c["id"].startswith("T") for c in TEST2)
    assert all(c["id"].startswith("G") for c in _lies(ROOT / "data/devtest.jsonl"))


class Gold:
    source = "gold"

    def __init__(self, c):
        self.c = c

    def check(self, text):
        return Verdict(self.c["soll"], self.c["merkmale"], "", True, 0.0, "gold")


@pytest.mark.parametrize("c", DEV2 + TEST2 + SEED2, ids=lambda c: c["id"])
def test_gold_v2_no_leak_every_marker_back(c):
    r = check(c["text"], Gold(c))
    assert r.entscheidung == c["soll"]
    assert measure.leaks(r.hinaus, c) == []
    for p in c.get("pflicht", []):
        if r.hinaus:
            assert p in r.hinaus, f"required term lost: {p}"
    back = restore(r.hinaus, r.masked)
    if r.hinaus:
        assert back.warnungen == [], back.warnungen
        assert all(n == r.hinaus.count(mk) for mk, n in back.zaehlung.items())
        assert "⟦" not in back.text
