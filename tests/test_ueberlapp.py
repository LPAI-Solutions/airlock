# PRUEFLING: tools/ueberlapp.py
"""Overlap tool: new lines of a seed against the test sets. Real files of the repo; threshold 0.9 = near."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "ueberlapp.py"


def run(*args):
    p = subprocess.run([sys.executable, "-I", str(TOOL), *args], cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def test_seed_v3_new_lines_clean():
    rc, out = run("--neu", "distil/seed-v3/train.jsonl", "--basis", "distil/seed-v2/train.jsonl")
    assert rc == 0, out
    assert "neu 12" in out and "gleiche Zeilen 0, gleiche Texte 0" in out and ">=0.9: 0" in out, out


def test_copy_of_devtest_line_is_found(tmp_path):
    zeile = json.loads((ROOT / "data/devtest-v2.jsonl").read_text(encoding="utf-8").splitlines()[0])
    neu = tmp_path / "neu.jsonl"
    neu.write_text(json.dumps({"messages": [{"role": "user", "content": zeile["text"]},
                                            {"role": "assistant", "content": "{}"}]}) + "\n", encoding="utf-8")
    rc, out = run("--neu", str(neu), "--basis", str(tmp_path / "leer.jsonl"))
    assert rc == 1, out
    assert ">=0.9: 1" in out, out


def test_threshold_is_an_argument():
    rc, out = run("--neu", "distil/seed-v3/train.jsonl", "--basis", "distil/seed-v2/train.jsonl", "--schwelle", "0.3")
    assert rc == 1, out
