# PRUEFLING: measure.py
"""Response time per detector: wall clock of each detector call (perf_counter in measure.py), latency_ms per line
in raw.jsonl, median, p90 and n per detector in result.json and result.md. File detectors have no time: null,
never 0. Invented data only."""
import json

import measure
from core.detect import Verdict

CASES = [{"id": f"L{i}", "text": f"Wie lange gilt Rezept Nummer {i} in der Apotheke?", "soll": "frei", "merkmale": [],
          "pflicht": [], "falle": "-"} for i in range(1, 11)]
UHR = [0.0]


class Langsam:
    """Takes 1, 2, ... 10 ms on the fake clock, answers frei."""
    source = "fake"

    def __init__(self):
        self.i = 0

    def check(self, text):
        self.i += 1
        UHR[0] += self.i / 1000
        return Verdict("frei", [], '{"entscheidung":"frei","merkmale":[]}', True, 0.0, self.source)


def _lauf(tmp_path, monkeypatch, *specs):
    c = tmp_path / "cases.jsonl"
    c.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in CASES), encoding="utf-8")
    p = tmp_path / "p.jsonl"
    p.write_text("".join(json.dumps({"id": x["id"], "raw": '{"entscheidung":"frei","merkmale":[]}'}) + "\n"
                         for x in CASES), encoding="utf-8")
    orig = measure.make
    monkeypatch.setattr(measure, "make", lambda s: ("slow", Langsam()) if s == "slow" else orig(s))
    monkeypatch.setattr(measure, "perf_counter", lambda: UHR[0])
    argv = ["--cases", str(c), "--out", str(tmp_path / "o"), "--seed-version", "v1", "--set-version", "v1"]
    for s in specs:
        argv += ["--detector", s.replace("FILE", str(p))]
    assert measure.main(argv) == 0
    d = json.loads((tmp_path / "o" / "result.json").read_text(encoding="utf-8"))
    raw = [json.loads(x) for x in (tmp_path / "o" / "raw.jsonl").read_text(encoding="utf-8").splitlines()]
    return {r["detector"]: r for r in d["results"]}, raw, (tmp_path / "o" / "result.md").read_text(encoding="utf-8")


def test_median_p90_n_per_detector(tmp_path, monkeypatch):
    res, raw, md = _lauf(tmp_path, monkeypatch, "slow")
    s = res["slow"]
    assert (s["latency_ms_median"], s["latency_ms_p90"], s["latency_n"]) == (5.5, 9.0, 10)
    assert (res["slow+net"]["latency_ms_median"], res["slow+net"]["latency_ms_p90"]) == (5.5, 9.0)  # same calls
    assert sorted(r["latency_ms"] for r in raw if r["detector"] == "slow") == [float(i) for i in range(1, 11)]
    zeile = next(x for x in md.splitlines() if x.startswith("| Latency p90 ms |"))
    assert "9.0" in zeile
    assert any(x.startswith("| Latency n |") for x in md.splitlines())


def test_file_detector_has_no_time_null_not_zero(tmp_path, monkeypatch):
    res, raw, _ = _lauf(tmp_path, monkeypatch, "f=file:FILE")
    f = res["f"]
    assert f["latency_ms_median"] is None and f["latency_ms_p90"] is None and f["latency_n"] == 0
    assert [r["latency_ms"] for r in raw if r["detector"] == "f"] == [None] * 10


def test_regex_and_net_only_carry_a_time(tmp_path, monkeypatch):
    monkeypatch.setattr(measure, "perf_counter", __import__("time").perf_counter)
    res, raw, _ = _lauf(tmp_path, monkeypatch, "regex")
    for k in ("regex", "net only"):
        assert res[k]["latency_n"] == 10 and res[k]["latency_ms_median"] is not None
        assert res[k]["latency_ms_p90"] >= res[k]["latency_ms_median"] >= 0
    assert all(isinstance(r["latency_ms"], float) for r in raw if r["detector"] == "regex")
