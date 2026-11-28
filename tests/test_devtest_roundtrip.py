"""Target: with the gold findings of every devtest case, nothing leaks and every marker comes back
exactly as often as it was sent (no warning). Also gold for the 40 seed lines."""
import json
from pathlib import Path

import pytest

import measure
from core.gate import check
from core.markers import mask, restore
from core.detect import Verdict

ROOT = Path(__file__).resolve().parent.parent
DEV = [json.loads(x) for x in (ROOT / "data/devtest.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
SEED = []
for x in (ROOT / "distil/train.jsonl").read_text(encoding="utf-8").splitlines():
    if x.strip():
        msgs = json.loads(x)["messages"]
        user = next(m["content"] for m in msgs if m["role"] == "user")
        out = json.loads(next(m["content"] for m in msgs if m["role"] == "assistant"))
        SEED.append({"id": f"S{len(SEED)+1}", "text": user, "soll": out["entscheidung"], "merkmale": out["merkmale"], "pflicht": []})


class Gold:
    source = "gold"

    def __init__(self, c):
        self.c = c

    def check(self, text):
        return Verdict(self.c["soll"], self.c["merkmale"], "", True, 0.0, "gold")


# Known limits of the final check (owner decision 13:05: a reported part as a whole word always blocks):
# the gold text still holds a part of the finding as an ordinary word, so the door stays shut (fail closed).
GESPERRT_BEKANNT = {"G081": "connector 'of' of the reported finding stands in 'certificate of good conduct'"}


@pytest.mark.parametrize("c", DEV + SEED, ids=lambda c: c["id"])
def test_gold_no_leak_every_marker_back(c):
    r = check(c["text"], Gold(c))
    if c["id"] in GESPERRT_BEKANNT:
        assert r.entscheidung == "bleibt" and r.hinaus == "", GESPERRT_BEKANNT[c["id"]]
        return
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
