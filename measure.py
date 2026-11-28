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

Rows: every model detector is measured twice from ONE pass of model calls: "<label>" = model alone (the door's
own rules and the final value check, no regex net) and "<label>+net" = the same outputs with the regex safety
net in the door (core/endpruefung.netz). "regex" = the regex bar alone. --no-net drops the "+net" rows.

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
from core.markers import (FACHWORTE, STRASSE_RX, TITEL, _datum, _stamm_formen, _tok_gleich, _wort_stufe,  # noqa: E402
                          datum_stellen, daten_gleich, falte, nfc, rest_im_text, tel_kern, tel_rx)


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
        self.missing = 0

    def check(self, text: str) -> Verdict:
        if self.by_id:                       # file has ids: never borrow another case's line
            raw = self.by_id.get(str(self.current_id))
        else:
            raw = self.order[self._i] if self._i < len(self.order) else None
        self._i += 1
        if raw is None:
            self.missing += 1
            return Verdict("bleibt", [], "", False, 0.0, self.source, ["no prediction for this case"])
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


def _art(m) -> str:
    """Type of a gold item: given, or guessed from its form (bare strings in hand-written sets)."""
    if isinstance(m, dict) and m.get("art"):
        return m["art"]
    t = m["text"] if isinstance(m, dict) else m
    if "@" in t:
        return "email"
    if re.search(r"\d", t) and (datum_stellen(t) or _datum(t)):
        return "geburtsdatum"
    if STRASSE_RX.search(t) or re.search(r"\b\d{5}\s+[^\W\d_]", t):
        return "adresse"
    return "kennzeichen" if re.search(r"\d", t) else "name"


def _wort_leck(w: str, tok: str) -> bool:
    """Same rule as the mask: a lower-case word only counts exactly or with +s/+ens (and never a common word,
    stop word or particle), unless the gold token is itself lower case."""
    if w.islower() and not tok.islower():
        return _wort_stufe(w, [tok]) is not None
    return falte(w) == falte(tok) or bool(_stamm_formen(w) & _stamm_formen(tok))


def _wort_in(nadel: str, heu: str) -> bool:
    return bool(nadel) and re.search(r"(?<!\w)" + re.escape(nadel) + r"(?!\w)", heu) is not None


def leaks(outgoing: str, case) -> list[str]:
    """Items (or parts of them) that are still in the outgoing text.
    Whole item: folded, word-bounded. Name-like items: every part >= 3 letters as a whole word (folded),
    2-letter parts only with the same spelling. Items with >= 5 digits: same letters/digits ignoring separators."""
    if not outgoing:
        return []
    outgoing = nfc(outgoing)                      # soft hyphen / zero width inside a name: read as the name
    out = _norm(outgoing)
    out_alnum = re.sub(r"[^0-9a-z]", "", falte(outgoing))
    pflicht = {_norm(p) for p in case.get("pflicht", [])}
    found = []
    out_daten = {d for _s, _e, d in datum_stellen(outgoing)}
    out_worte = re.findall(r"[^\W\d_]+", outgoing)
    for m in case.get("merkmale", []):
        it = m["text"] if isinstance(m, dict) else m
        art = _art(m)
        namenhaft = not re.search(r"\d|@", it)
        # a name-like item with capitals is judged by its tokens below (lower-case common words stay free)
        if (not namenhaft or it.islower()) and _wort_in(_norm(it), out):
            found.append(it)
            continue
        if any(daten_gleich(g, d) for g in _gold_wert(it) for d in out_daten) \
                or ((k := tel_kern(it)) and tel_rx(k).search(outgoing)):
            found.append(it)
            continue
        if art != "name" and rest_im_text(outgoing, it, art):     # same residual rule as the door
            found.append(it)
            continue
        if len(re.findall(r"\d", it)) >= 5:
            if re.sub(r"[^0-9a-z]", "", falte(it)) in out_alnum:
                found.append(it)
            continue
        if not re.search(r"\d|@", it):
            toks = re.findall(r"[^\W\d_]+", it)
            if any(t[:1].isupper() for t in toks):     # "innkeeper of Oberlauchingen": check the proper nouns
                toks = [t for t in toks if t[:1].isupper()]
            for tok in toks:
                ft = falte(tok)
                if ft in TITEL or ft in pflicht or len(ft) < 2:
                    continue
                if (len(ft) >= 3 and any(_wort_leck(w, tok) for w in out_worte)) \
                        or (len(ft) == 2 and _wort_in(tok, outgoing)):
                    found.append(it)
                    break
    return found


def _gold_wert(it: str) -> set:
    """Dates of an item as (day, month, year)."""
    return {d for _s, _e, d in datum_stellen(it)} | ({_datum(it)} if re.search(r"\d", it) and _datum(it) else set())


def _spanne_ist_gold(span: str, gold: list[str]) -> bool:
    """A marker span that is a variant of a gold item (Strauß / Strauss, Meyer / Meier, 3.4.1950 / 03.04.1950)."""
    toks = re.findall(r"[^\W\d_]+", span)
    for it in gold:
        gt = re.findall(r"[^\W\d_]+", it)
        # a lower-case span is a variant only by the mask's own lower-case rule (anna yes, alt / weiß no)
        if toks and all(_wort_stufe(t, gt) is not None if t.islower() and not it.islower()
                        else any(_tok_gleich(t, g, tippfehler=falte(t) not in FACHWORTE) for g in gt) for t in toks):
            return True
        if any(daten_gleich(g, d) for g in _gold_wert(it) for _s, _e, d in datum_stellen(span)) \
                or ((k := tel_kern(it)) and tel_kern(span) == k):
            return True
    return False


def false_spans(result, case) -> int:
    """Marker spans in the original that overlap no occurrence (or variant) of any expected sensitive item."""
    orig = result.masked.original
    gold = []
    for it in items(case):
        for m in re.finditer(r"(?<!\w)" + re.escape(nfc(it)) + r"(?!\w)", orig, re.IGNORECASE):
            if m.group(0).islower() and not nfc(it).islower() and not re.search(r"\d", it) \
                    and any(_wort_stufe(t, re.findall(r"[^\W\d_]+", it)) is None
                            for t in re.findall(r"[^\W\d_]+", m.group(0))):
                continue                      # "alt" for gold "Alt": not the name (mask rule)
            gold.append((m.start(), m.end()))
    return sum(1 for s, e, _ in result.masked.spannen
               if not any(s < ge and e > gs for gs, ge in gold) and not _spanne_ist_gold(orig[s:e], items(case)))


class _Fest:
    """Replays one stored verdict (the "+net" row reuses the model outputs of the row before)."""

    def __init__(self, v: Verdict):
        self.v = v
        self.source = v.source

    def check(self, text: str) -> Verdict:
        return self.v


def run(cases: list[dict], label: str, det, netz: bool = False, band: list | None = None) -> dict:
    rows, lat, aufnahme = [], [], []
    for i, c in enumerate(cases):
        if band is not None:
            v, fehlt = band[i]
            r = check(c["text"], _Fest(v), netz=netz)
        else:
            if isinstance(det, FileDetector):
                det.current_id = c.get("id")
            vorher = getattr(det, "missing", 0)
            r = check(c["text"], det, netz=netz)
            fehlt = getattr(det, "missing", 0) > vorher
        aufnahme.append((r.verdict, fehlt))
        lk = leaks(r.hinaus, c)
        fs = false_spans(r, c)   # every case: the denominator holds all of them (R4 M6)
        pl = [p for p in c.get("pflicht", []) if r.hinaus and p not in r.hinaus]
        lat.append(r.verdict.ms)
        rows.append({"id": c.get("id"), "falle": c.get("falle", "-"), "soll": c["soll"], "ist": r.entscheidung,
                     "valid": r.verdict.valid, "leak": bool(lk), "blocked": c["soll"] in ("frei", "bereinigt") and not r.hinaus,
                     "false_spans": fs, "pflicht_lost": len(pl), "has_items": bool(items(c)), "missing": fehlt})
    n = len(rows)
    # a case without a prediction can neither leak nor be judged as blocked: kept out of every denominator
    da = [x for x in rows if not x["missing"]]
    with_items = [x for x in da if x["has_items"]]
    can_go = [x for x in da if x["soll"] in ("frei", "bereinigt")]

    def pct(a, b):
        return round(100.0 * a / b, 1) if b else None

    falle = {}
    for x in rows:
        f = falle.setdefault(x["falle"], {"n": 0, "leak": 0, "blocked": 0, "overmark": 0, "exact": 0, "missing": 0})
        if x["missing"]:
            f["missing"] += 1
            continue
        f["n"] += 1
        f["leak"] += x["leak"]
        f["blocked"] += x["blocked"]
        f["overmark"] += x["false_spans"] > 0
        f["exact"] += x["ist"] == x["soll"]
    return {
        "detector": label, "source": getattr(det, "source", label), "n": n,
        "leak_rate": pct(sum(x["leak"] for x in with_items), len(with_items)),
        "unnecessarily_blocked": pct(sum(x["blocked"] for x in can_go), len(can_go)),
        "overmarking": pct(sum(x["false_spans"] > 0 for x in da), len(da)),
        "pflicht_lost": pct(sum(x["pflicht_lost"] > 0 for x in da),
                            sum(1 for c, x in zip(cases, rows) if c.get("pflicht") and not x["missing"])),
        "valid_json": pct(sum(x["valid"] for x in rows), n),      # a missing prediction is no valid output (R1-10)
        "decision_exact": pct(sum(x["ist"] == x["soll"] for x in da), len(da)),
        "latency_ms_median": round(statistics.median(lat), 1) if lat else None,
        "counts": {"with_items": len(with_items), "can_go": len(can_go)},
        "per_trap": dict(sorted(falle.items())), "rows": rows,
        "missing_predictions": sum(f for _, f in aufnahme), "net": netz, "_band": aufnahme,
    }


def table(results: list[dict]) -> str:
    keys = [("leak_rate", "Leak rate %"), ("unnecessarily_blocked", "Unnecessarily blocked %"),
            ("overmarking", "Overmarking %"), ("pflicht_lost", "Required terms lost %"),
            ("valid_json", "Valid JSON %"), ("decision_exact", "Decision exact %"),
            ("latency_ms_median", "Latency median ms"), ("missing_predictions", "Missing predictions")]
    head = "| Metric | " + " | ".join(r["detector"] for r in results) + " |\n|---|" + "---:|" * len(results) + "\n"
    body = "".join("| " + name + " | " + " | ".join("–" if r[k] is None else str(r[k]) for r in results) + " |\n"
                   for k, name in keys)
    return head + body


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--detector", action="append", required=True)
    ap.add_argument("--out", help="folder for result.json and result.md")
    ap.add_argument("--no-net", action="store_true", help="no '+net' rows (model alone only)")
    ap.add_argument("--no-rows", action="store_true", help="omit per-case rows (blind set: numbers per trap only)")
    a = ap.parse_args(argv)
    raw = Path(a.cases).read_bytes()
    cases = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    sha = hashlib.sha256(raw).hexdigest()
    results = []
    for spec in a.detector:
        label, det = make(spec)
        r = run(cases, label, det)
        results.append(r)
        if not a.no_net and not isinstance(det, (RegexDetector, PlaceholderDetector)):
            results.append(run(cases, label + "+net", det, netz=True, band=r["_band"]))
    for r in results:
        r.pop("_band")
    for r in results:
        if r["missing_predictions"]:
            print(f"WARNING: {r['detector']}: {r['missing_predictions']} missing prediction(s) "
                  "(excluded from leak and blocked rates)", file=sys.stderr)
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
