# PRUEFLING: distil/check_seed.py
"""check_seed.py counts per seed version: v1/v2 40 lines (15/12/13), v3 52 lines (21/16/15).
Selection by argument --saat {v1,v2,v3} or, without it, by the folder name of the file (seed-v3 -> v3, else v2).
v2 behaviour stays as it was. Real files of the repo, nothing invented."""
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECK = ROOT / "distil" / "check_seed.py"
V1 = "distil/train.jsonl"
V2 = "distil/seed-v2/train.jsonl"
V3 = "distil/seed-v3/train.jsonl"


def run(*args):
    p = subprocess.run([sys.executable, "-I", str(CHECK), *args], cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def test_v2_default_green():
    rc, out = run(V2)
    assert rc == 0 and out.rstrip().endswith("0 errors"), out


def test_v1_default_green():
    rc, out = run(V1)
    assert rc == 0 and out.rstrip().endswith("0 errors"), out


def test_v2_explicit_green():
    rc, out = run(V2, "--saat", "v2")
    assert rc == 0 and out.rstrip().endswith("0 errors"), out


def test_v3_against_v2_targets_red():
    rc, out = run(V3, "--saat", "v2")
    assert rc == 1, out
    assert "52 lines, expected 40" in out, out
    assert "entscheidung bereinigt: 21, expected 15" in out, out


def test_v3_against_v3_targets_green():
    rc, out = run(V3, "--saat", "v3")
    assert rc == 0 and out.rstrip().endswith("0 errors"), out


def test_v3_by_folder_name_green():
    rc, out = run(V3)
    assert rc == 0 and out.rstrip().endswith("0 errors"), out


def test_v2_against_v3_targets_red():
    rc, out = run(V2, "--saat", "v3")
    assert rc == 1, out
    assert "40 lines, expected 52" in out, out


def test_v3_starts_with_v2_unchanged():
    v2 = (ROOT / V2).read_bytes()
    v3 = (ROOT / V3).read_bytes()
    assert v3.startswith(v2) and len(v3.splitlines()) == 52


V1B = "distil/seed-v1b/train.jsonl"


def test_v1b_by_folder_name_green():
    rc, out = run(V1B)
    assert rc == 0 and out.rstrip().endswith("0 errors"), out


def test_v1b_against_v1_targets_red():
    rc, out = run(V1B, "--saat", "v1")
    assert rc == 1 and "52 lines, expected 40" in out, out


def test_v1b_is_v1_plus_v3_lines_41_to_52():
    v1 = (ROOT / V1).read_bytes()
    v3 = (ROOT / V3).read_bytes().splitlines(keepends=True)
    v1b = (ROOT / V1B).read_bytes()
    assert v1b == v1 + b"".join(v3[40:52]) and len(v1b.splitlines()) == 52
