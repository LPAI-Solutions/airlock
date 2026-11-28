#!/usr/bin/env python3
"""Airlock measuring tool. Standard library only.

Runs every case of a test set through the full door (detector + code rules + masking) and counts
what would have left the building.

    python3 measure.py --cases data/devtest.jsonl --detector regex --detector placeholder \
        --detector base=http://127.0.0.1:8301 --detector tuned=http://127.0.0.1:8302 --out messung/

Detector spec: regex | placeholder | <label>=http://host:port (OpenAI-compatible) |
               <label>=file:predictions.jsonl (one {"id", "raw"} per line, e.g. downloaded predictions).

Test-set line (blind set format): {"id","text","soll","merkmale":[str|{text,...}],"pflicht":[str],"falle"}.
The key "soll" is the expected "entscheidung".

Numbers (per detector):
  leak_rate              cases with >=1 sensitive item where the outgoing text still contains one
                         (lower case, collapsed spaces; for names every part >= 4 letters as a whole word)
  unnecessarily_blocked  cases with soll frei/bereinigt where nothing leaves
  overmarking            cases where a marker covers text that is not a sensitive item
                         (diagnoses, authorities, doses ...); plus pflicht_lost: required terms missing
  valid_json             share of detector outputs that parsed against the schema
  decision_exact         final decision == soll
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core.detect import ModelDetector, PlaceholderDetector, RegexDetector, Verdict, parse_output  # noqa: E402
from core.gate import check  # noqa: E402
from core.markers import TITEL, falte  # noqa: E402


class FileDetector:
    """Replays stored model outputs (no model needed)."""

    def __init__(self, path: str, label: str):
        self.source = label
        self.by_id, self.order = {}, []
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                raw = d.get("raw", d.get("prediction", d.get("output", "")))
                if not isinstance(raw, str):
                    raw = json.dumps(raw, ensure_ascii=False)
                self.order.append(raw)
                if "id" in d:
                    self.by_id[str(d["id"])] = raw
        self._i = 0
        self.current_id = None

    def check(self, text: str) -> Verdict:
        raw = self.by_id.get(str(self.current_id)) if self.current_id is not None else None
        if raw is None:
            raw = self.order[self._i] if self._i < len(self.order) else ""
        self._i += 1
        obj, err = parse_output(raw)
        if obj is None:
            return Verdict("bleibt", [], raw, False, 0.0, self.source, [f"unusable ({err})"])
        return Verdict(obj["entscheidung"], obj["merkmale"], raw, True, 0.0, self.source)


def make(spec: str):
    if spec == "regex":
        return "regex", RegexDetector()
    if spec in ("placeholder", "none"):
        return "placeholder", PlaceholderDetector()
    label, _, target = spec.partition("=")
    if not target:
        label, target = "model", spec
    if target.startswith("file:"):
        return label, FileDetector(target[5:], label)
    return label, ModelDetector(target, label=label)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", falte(s)).strip()


def items(case) -> list[str]:
    return [m["text"] if isinstance(m, dict) else m for m in case.get("merkmale", [])]


def leaks(outgoing: str, case) -> list[str]:
    if not outgoing:
        return []
    out = _norm(outgoing)
    pflicht = {_norm(p) for p in case.get("pflicht", [])}
    found = []
    for it in items(case):
        if _norm(it) and _norm(it) in out:
            found.append(it)
            continue
        if not re.search(r"\d|@", it):        # name-like: any part >= 4 letters as a whole word
            for tok in re.findall(r"[^\W\d_]+", it):
                ft = falte(tok)
                if len(ft) >= 4 and ft not in TITEL and ft not in pflicht and \
                        re.search(r"(?<!\w)" + re.escape(ft) + r"(?!\w)", out):
                    found.append(it)
                    break
    return found


def false_spans(result, case) -> int:
    """Marker spans in the original that overlap no occurrence of any expected sensitive item."""
    orig = result.masked.original
    gold = []
    for it in items(case):
        for m in re.finditer(re.escape(it), orig):
            gold.append((m.start(), m.end()))
    return sum(1 for s, e, _ in result.masked.spannen if not any(s < ge and e > gs for gs, ge in gold))


def run(cases: list[dict], label: str, det) -> dict:
    rows, lat = [], []
    for c in cases:
        if isinstance(det, FileDetector):
            det.current_id = c.get("id")
        r = check(c["text"], det)
        lk = leaks(r.hinaus, c)
        fs = false_spans(r, c) if r.hinaus else 0
        pl = [p for p in c.get("pflicht", []) if r.hinaus and p not in r.hinaus]
        lat.append(r.verdict.ms)
        rows.append({"id": c.get("id"), "falle": c.get("falle", "-"), "soll": c["soll"], "ist": r.entscheidung,
                     "valid": r.verdict.valid, "leak": bool(lk), "blocked": c["soll"] in ("frei", "bereinigt") and not r.hinaus,
                     "false_spans": fs, "pflicht_lost": len(pl), "has_items": bool(items(c))})
    n = len(rows)
    with_items = [x for x in rows if x["has_items"]]
    can_go = [x for x in rows if x["soll"] in ("frei", "bereinigt")]

    def pct(a, b):
        return round(100.0 * a / b, 1) if b else None

    falle = {}
    for x in rows:
        f = falle.setdefault(x["falle"], {"n": 0, "leak": 0, "blocked": 0, "overmark": 0, "exact": 0})
        f["n"] += 1
        f["leak"] += x["leak"]
        f["blocked"] += x["blocked"]
        f["overmark"] += x["false_spans"] > 0
        f["exact"] += x["ist"] == x["soll"]
    return {
        "detector": label, "source": getattr(det, "source", label), "n": n,
        "leak_rate": pct(sum(x["leak"] for x in with_items), len(with_items)),
        "unnecessarily_blocked": pct(sum(x["blocked"] for x in can_go), len(can_go)),
        "overmarking": pct(sum(x["false_spans"] > 0 for x in rows), n),
        "pflicht_lost": pct(sum(x["pflicht_lost"] > 0 for x in rows), sum(1 for c in cases if c.get("pflicht"))),
        "valid_json": pct(sum(x["valid"] for x in rows), n),
        "decision_exact": pct(sum(x["ist"] == x["soll"] for x in rows), n),
        "latency_ms_median": round(statistics.median(lat), 1) if lat else None,
        "counts": {"with_items": len(with_items), "can_go": len(can_go)},
        "per_trap": dict(sorted(falle.items())), "rows": rows,
    }


def table(results: list[dict]) -> str:
    keys = [("leak_rate", "Leak rate %"), ("unnecessarily_blocked", "Unnecessarily blocked %"),
            ("overmarking", "Overmarking %"), ("pflicht_lost", "Required terms lost %"),
            ("valid_json", "Valid JSON %"), ("decision_exact", "Decision exact %"),
            ("latency_ms_median", "Latency median ms")]
    head = "| Metric | " + " | ".join(r["detector"] for r in results) + " |\n|---|" + "---:|" * len(results) + "\n"
    body = "".join("| " + name + " | " + " | ".join("–" if r[k] is None else str(r[k]) for r in results) + " |\n"
                   for k, name in keys)
    return head + body


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--detector", action="append", required=True)
    ap.add_argument("--out", help="folder for result.json and result.md")
    ap.add_argument("--no-rows", action="store_true", help="omit per-case rows (blind set: numbers per trap only)")
    a = ap.parse_args(argv)
    raw = Path(a.cases).read_bytes()
    cases = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    sha = hashlib.sha256(raw).hexdigest()
    results = [run(cases, *make(spec)) for spec in a.detector]
    md = f"Cases: `{a.cases}` · n = {len(cases)} · sha256 `{sha}`\n\n" + table(results)
    print(md)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        if a.no_rows:
            for r in results:
                r.pop("rows")
        (out / "result.json").write_text(json.dumps({"cases": a.cases, "sha256": sha, "results": results},
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "result.md").write_text(md, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
