# PRUEFLING: measure.py
"""Fund 37 (pruef-5): no absolute path (and so no user name) in result.json or result.md. A file detector is
"file:<name> sha256:<hex>", a model id that is a local path keeps only its last part (a file adds its sha256).
Invented data only."""
import getpass
import hashlib
import io
import json

import measure
from core.detect import ModelDetector

CASES = [{"id": "P1", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [],
          "falle": "-"}]


def test_file_detector_name_and_sha_no_path(tmp_path):
    c = tmp_path / "cases.jsonl"
    c.write_text(json.dumps(CASES[0], ensure_ascii=False) + "\n", encoding="utf-8")
    p = tmp_path / "preds.jsonl"
    p.write_text(json.dumps({"id": "P1", "raw": '{"entscheidung":"frei","merkmale":[]}'}) + "\n", encoding="utf-8")
    assert measure.main(["--cases", str(c), "--detector", f"m=file:{p}", "--seed-version", "v1", "--set-version",
                         "v1", "--out", str(tmp_path / "o")]) == 0
    d = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))
    sha = hashlib.sha256(p.read_bytes()).hexdigest()
    assert {r["detector"]: r["model"] for r in d["results"]}["m"] == f"file:preds.jsonl sha256:{sha}"
    for name in ("result.json", "result.md", "raw.jsonl"):
        text = (tmp_path / "o" / name).read_text(encoding="utf-8")
        assert str(tmp_path) not in text and getpass.getuser() not in text, name


class _Antwort(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_local_model_path_keeps_only_its_name(tmp_path, monkeypatch):
    ordner = tmp_path / "Qwen3-0.6B-mlx-bf16"
    ordner.mkdir()
    datei = tmp_path / "tuned.gguf"
    datei.write_bytes(b"gewichte")
    ids = [str(ordner), str(datei), "/nirgends/modelle/tuned-1.7b", "Qwen/Qwen3-0.6B"]
    monkeypatch.setattr(measure.urllib.request, "urlopen",
                        lambda *a, **k: _Antwort(json.dumps({"data": [{"id": i} for i in ids]}).encode()))
    k = measure.kennung("base", ModelDetector("http://127.0.0.1:9", label="base"))
    sha = hashlib.sha256(b"gewichte").hexdigest()
    assert k["server_reported_ids"] == ["Qwen3-0.6B-mlx-bf16", f"tuned.gguf sha256:{sha}", "tuned-1.7b",
                                        "Qwen/Qwen3-0.6B"]          # reported ids keep no path either (Fund 37)
    assert str(tmp_path) not in json.dumps(k)
