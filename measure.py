#!/usr/bin/env python3
"""Airlock measuring tool. Standard library only.

Runs every case of a test set through the full door (detector + code rules + masking) and counts
what would have left the building.

    python3 measure.py --cases data/devtest.jsonl --detector regex --detector placeholder \
        --detector base=http://127.0.0.1:8301 --detector tuned=http://127.0.0.1:8302 \
        --seed-version v1 --set-version v1 --out messung/<new folder>/

Detector spec: regex | placeholder | <label>=http://host:port (OpenAI-compatible) |
               <label>=file:predictions.jsonl (one {"id", "raw"} per line, e.g. downloaded predictions).
A file line is matched to a case by "id", else by its case text ("prompt"/"question"/"input"/"text", or the user
turn of "messages"; equal to the case text up to outer whitespace), never by position. Lines matching no case and
cases without a line are counted and warned about; a line with neither id nor text, or a text fitting several
cases, stops the run (exit 2).

Provenance per row: --seed-version is v<digits>[a-z] (v1, v12, v1b: at most one lower-case letter, a seed derived
from v1) or none, --set-version is v<digits> or none (anything else: exit 2). Every model
row inherits --seed-version unless --provenance <label>:seed=v2,runtime=mlx,quant=bf16,weights=<sha256> (repeatable,
any of the four keys; weights = sha256 of the weight/adapter file, 64 hex; a model in several shard files takes
weights=<sha256>+<sha256>[+...], one per shard in shard file name order, each checkable against Hugging Face) names its own; a base model takes seed=none. regex, placeholder and "net only" carry seed none, "+net"
rows that of their model row. result.json and the table show seed_version, runtime, quant and weights per row.
weights= is declared, not hashed by measure.py (the check against the files is identitaet.txt): an obvious placeholder
(000...0, abab..., fewer than 8 different hex digits or a period of 16 or fewer) is exit 2, and two rows naming the
same weights value or shard sha256 get a WARNING (labels and seeds named); the run goes on.
Row identity ("model") of an HTTP detector is the weights sha256 from --provenance: "weights sha256:<64 hex>"
(several shards: "<64 hex>+<64 hex>"; the table shortens each to 12 hex and names the shard count, result.json
keeps them whole, '+'-joined). Never GET /v1/models: mlx_lm.server lists its cache there,
not the loaded model (Empfang 15:16: :8301 answered Qwen/Qwen3-1.7B while serving Qwen/Qwen3-0.6B). That answer
is kept apart as server_reported_ids (as reported by the server, not proof of the loaded model; empty list plus
server_reported_error when none came back). Without weights= the row is "<url> (UNVERIFIED: no weights sha256)"
with a WARNING; the run goes on. A file detector keeps file:<name> sha256:<hex> of its prediction file.

Output (--out): result.json (commit, seed/set version, time, row identity and server_reported_ids per row, numbers with n and N; no path:
file detectors as file:<name> sha256:<hex>, local model paths and --cases by name only),
result.md (the table, every percentage as "n of N", sums per class, language and trap) and raw.jsonl (id,
detector, raw model output per case; replays as <label>=file:raw.jsonl, lines filtered by "detector").
--no-rows (blind set, measured outside the build, --out may point outside the repo): no per-case rows, no
raw.jsonl, no case text anywhere; only sums. A file prediction is text, {role, content} (Distil) or the output
object; any other format stops the run. A file row with fewer than half schema-conformant outputs gets a loud WARNING.

Test-set line (blind set format): {"id","text","soll","merkmale":[str|{text,...}],"pflicht":[str],"falle"},
optional "sprache" (or "lang").
The key "soll" is the expected "entscheidung".

Rows: every model detector is measured twice from ONE pass of model calls: "<label>" = model alone (the door's
own rules and the final value check, no regex net) and "<label>+net" = the same outputs with the regex safety
net in the door (core/endpruefung.netz). "regex" = the regex bar alone. "net only" = a detector that never
reports anything (the model always says frei) plus the net: the floor any "+net" row has to beat. The table has
two blocks, "Model alone" and "With net". --no-net drops "net only" and the "+net" rows.

Numbers (per detector):
  leak_rate              cases with >=1 sensitive item where the outgoing text still contains one
                         (lower case, collapsed spaces; for names every part of 3+ letters as a whole word,
                         2 letters if spelled the same)
  unnecessarily_blocked  cases with soll frei/bereinigt where nothing leaves
  overmarking            cases where a marker covers text that is not a sensitive item
                         (diagnoses, authorities, doses ...); plus pflicht_lost: required terms missing
  parses_json            share of detector outputs that json.loads accepts as they are (no think block, code fence
                         or surrounding text removed); a missing prediction does not parse
  schema_conformant      share of detector outputs that follow the output schema: decision, findings with text,
                         art one of the known types (or a synonym the door maps), person an integer or null.
                         Output that parses but gives a person as text or an unknown art is JSON, not conformant
                         (pruef-8 Fund 42: this row was once called "Valid JSON")
  decision_exact         final decision of the door == soll
  model_decision_exact   the detector's own "entscheidung" field == soll (unusable output = wrong)
  latency_ms_median/p90  wall clock of each detector call (perf_counter in measure.py, ms; p90 = nearest rank) over
                         latency_n cases with an answer; "+net" rows reuse the calls of their model row; file
                         detectors have no time (null, n 0). raw.jsonl carries latency_ms per line.
A dead model server is no answer: counted as a missing prediction, like a missing file line.

Near training/test data (--near-ref PATH, repeatable; --near-threshold, default 0.9): give the training seed AND the
Distil test set of the run behind the model (seed v1: distil/train.jsonl + distil/test.jsonl, the latter line-equal to
devtest v1; seed v2: distil/seed-v2/train.jsonl + distil/seed-v2/test.jsonl). Every case is "near training/test data"
if its scaffold resembles any reference line at least as much as the threshold, else "far". Method of review pruef-8
(probe ueberlapp_naehe.py): scaffold = digits to 0, words with a capital letter (not at a sentence start) to X, the
rest case-folded; resemblance = difflib.SequenceMatcher(autojunk=False).ratio(), the largest over all reference
lines. A reference line's text is its user turn (messages) or prompt/question/input/text. raw.jsonl gets near_ref
and near_score per line, result.json "per_near_ref" per row and "near_ref" (references by name + sha256, threshold,
counts), result.md one more table: leak, blocked and decision exact as n of N, near and far apart. Without
--near-ref nothing of this is written.
A test-set line with an unknown "soll" or an item that is not verbatim in its text stops the run.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import statistics
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from time import perf_counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core.detect import ENTSCHEIDUNGEN, ModelDetector, PlaceholderDetector, RegexDetector, Verdict, parse_output  # noqa: E402
from core.gate import check  # noqa: E402
from core.markers import (ART_SYNONYME, FACHWORTE, STRASSE_RX, TITEL, _datum, _stamm_formen, _tok_gleich, _wort_stufe,  # noqa: E402
                          datum_stellen, daten_gleich, falte, nfc, rest_im_text, tel_kern, tel_rx)


def _vorhersage(d: dict, wo: str) -> str:
    """The model output of a line: "raw", "prediction" or "output" as text, as {role, content} (Distil), or as the
    output object itself. Anything else stops the run: an unreadable format must never count as invalid output."""
    for k in ("raw", "prediction", "output"):
        if k in d:
            v = d[k]
            break
    else:
        raise ValueError(f"{wo}: no prediction (raw / prediction / output)")
    if isinstance(v, str):
        return v
    if isinstance(v, dict) and isinstance(v.get("content"), str):
        return v["content"]
    if isinstance(v, dict) and "entscheidung" in v:
        return json.dumps(v, ensure_ascii=False)
    raise ValueError(f"{wo}: unknown prediction format ({type(v).__name__}"
                     f"{' with keys ' + ', '.join(map(str, v)) if isinstance(v, dict) else ''})")


def _falltext(d: dict):
    """Case text of a prediction line: prompt/question/input/text, or the user content of a messages list."""
    for k in ("prompt", "question", "input", "text", "messages"):
        v = d.get(k)
        if isinstance(v, list):               # messages format: the (last) user turn is the case text
            user = [m.get("content") for m in v if isinstance(m, dict) and m.get("role") == "user"]
            v = user[-1] if user else None
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


class FileDetector:
    """Replays stored model outputs (no model needed). A line belongs to a case by its "id", else by its case text
    (prompt/question/input/text or the user turn of "messages", equal to the case text up to outer whitespace).
    Never by position: a line without either is rejected, and so is a text that fits more than one case."""

    def __init__(self, path: str, label: str):
        self.source, self.path = label, str(path)
        self.lines = []                       # (id or None, text or None, raw)
        roh = [(nr, json.loads(line)) for nr, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1)
               if line.strip()]
        namen = sorted({str(d["detector"]) for _, d in roh if isinstance(d, dict) and "detector" in d})
        if namen:                             # a raw.jsonl of an earlier run: replay only this label's lines
            roh = [(nr, d) for nr, d in roh if str(d.get("detector")) == label]
            if not roh:
                raise ValueError(f"{path}: no line for detector {label!r} (the file has {', '.join(namen)}); "
                                 "name the file detector like the row it replays")
        for nr, d in roh:
                if not isinstance(d, dict):
                    raise ValueError(f"{path}: line {nr} is not a JSON object")
                raw = _vorhersage(d, f"{path}: line {nr}")
                pid = str(d["id"]) if d.get("id") is not None else None
                text = _falltext(d)
                if pid is None and text is None:
                    raise ValueError(f"{path}: line {nr} has neither an id nor a case text "
                                     "(prompt/question/input/text/messages): cannot be matched to a case")
                self.lines.append((pid, text, raw))
        self.by_case: dict[int, str] = {}
        self.unmatched = self.conflicts = 0
        self.current = None
        self.missing = 0

    def bind(self, cases: list[dict]) -> None:
        """Matches every line to one case index; unmatched lines are counted, ambiguity is an error."""
        by_id, by_text = {}, {}
        for i, c in enumerate(cases):
            if c.get("id") is not None:
                by_id.setdefault(str(c["id"]), []).append(i)
            by_text.setdefault(c["text"].strip(), []).append(i)
        self.by_case, self.unmatched, self.conflicts = {}, 0, 0
        for nr, (pid, text, raw) in enumerate(self.lines, 1):
            if pid is not None:
                ziel, wie = by_id.get(pid, []), f"id {pid!r}"
                if len(ziel) == 1 and text is not None and text != cases[ziel[0]]["text"].strip():
                    self.conflicts += 1           # old file, new set with the same ids: never trust the id alone
                    continue
            else:
                ziel, wie = by_text.get(text, []), f"the case text of prediction line {nr}"
            if len(ziel) > 1:
                raise ValueError(f"{self.source}: duplicate: {wie} fits {len(ziel)} cases")
            if not ziel:
                self.unmatched += 1
                continue
            if ziel[0] in self.by_case:
                raise ValueError(f"{self.source}: duplicate: two prediction lines for case {ziel[0] + 1} ({wie})")
            self.by_case[ziel[0]] = raw

    def check(self, text: str) -> Verdict:
        raw = self.by_case.get(self.current)
        if raw is None:
            self.missing += 1
            return Verdict("bleibt", [], "", False, 0.0, self.source, ["no prediction for this case"])
        obj, err = parse_output(raw)
        if obj is None:
            return Verdict("bleibt", [], raw, False, 0.0, self.source, [f"unusable ({err})"])
        return Verdict(obj["entscheidung"], obj["merkmale"], raw, True, 0.0, self.source)


class NeverDetector:
    """Reports nothing, ever: the model always says "frei". With the net on it is the "net only" row."""
    source = "never reports (always frei)"

    def check(self, text: str) -> Verdict:
        return Verdict("frei", [], '{"entscheidung":"frei","merkmale":[]}', True, 0.0, self.source)


def _ziel(spec: str) -> tuple[str, str]:
    """(label, target) of a detector spec; target "" for regex and placeholder."""
    if spec == "regex":
        return "regex", ""
    if spec in ("placeholder", "none"):
        return "placeholder", ""
    label, _, target = spec.partition("=")
    return ("model", spec) if not target else (label, target)


VERSION = re.compile(r"v\d+|none")                  # --set-version
SEED_VERSION = re.compile(r"v\d+[a-z]?|none")       # --seed-version and --provenance seed= (v1b = v1 + v3 lines 41-52)
HERKUNFT_WERT = re.compile(r"[A-Za-z0-9._+-]+")
SHA256 = re.compile(r"[0-9a-fA-F]{64}")
HERKUNFT_KEYS = ("seed", "runtime", "quant", "weights")


def _platzhalter(h: str) -> bool:
    """bau-7 R1 Fund 2: an obvious placeholder instead of a real sha256 (000...0, fff...f, abab..., 0123456789abcdef x4):
    fewer than 8 different hex digits or a period of 16 or fewer. A real sha256 is neither (chance below 1e-18)."""
    return len(set(h)) < 8 or any(h == h[:k] * (len(h) // k) for k in (1, 2, 4, 8, 16))


def gleiche_gewichte(prov: dict, seeds: dict) -> list[str]:
    """bau-7 R1 Fund 2: two model rows that name the same weights value or the same shard sha256 are one model under
    two labels, or one row's weights= is wrong: one WARNING line per pair (labels and seeds named), the run goes on."""
    aus, labels = [], [x for x in prov if prov[x].get("weights")]
    for i, x in enumerate(labels):
        for y in labels[i + 1:]:
            if set(prov[x]["weights"].split("+")) & set(prov[y]["weights"].split("+")):
                aus.append(f"WARNING: {x} (seed {seeds[x]}) and {y} (seed {seeds[y]}) name the same weights sha256 "
                           f"({prov[x]['weights'][:12]}…): one model under two labels, or a wrong weights= value")
    return aus


def herkunft(eintraege: list[str], labels: list[str]) -> dict:
    """--provenance label:seed=v2,runtime=mlx,quant=bf16,weights=<sha256> -> {label: {key: value}}; any flaw is a
    ValueError. weights = sha256 of the weight/adapter file (64 hex, stored lower case), optional (pruef-10 F46); a
    model in several shard files gives one sha256 per shard, '+'-joined in shard file name order, stored as that
    '+'-joined string (pruef-11: the sha256 of the byte concatenation cannot be checked against Hugging Face). An
    empty, malformed or repeated part is a ValueError."""
    aus = {}
    for e in eintraege:
        label, doppel, rest = e.partition(":")
        if not doppel or not rest:
            raise ValueError(f"--provenance {e!r}: expected <label>:seed=..,runtime=..,quant=..,weights=..")
        if label not in labels:
            raise ValueError(f"--provenance {e!r}: no detector labelled {label!r} (have {', '.join(labels)})")
        if label in aus:
            raise ValueError(f"--provenance: {label!r} given twice")
        werte = {}
        for teil in rest.split(","):
            k, gleich, v = teil.partition("=")
            if k not in HERKUNFT_KEYS or not gleich or k in werte or not HERKUNFT_WERT.fullmatch(v):
                raise ValueError(f"--provenance {e!r}: {teil!r} is not seed=, runtime=, quant= or weights= once with "
                                 "a plain value")
            if k == "seed" and not SEED_VERSION.fullmatch(v):
                raise ValueError(f"--provenance {e!r}: seed must be v<digits>[a-z] or none, not {v!r}")
            if k == "weights":
                teile = v.lower().split("+")
                if not all(SHA256.fullmatch(t) for t in teile):
                    raise ValueError(f"--provenance {e!r}: weights must be a sha256 (64 hex digits) or one per shard "
                                     f"joined by '+' (shard file name order), not {v!r}")
                if len(set(teile)) != len(teile):
                    raise ValueError(f"--provenance {e!r}: weights names the same shard sha256 twice")
                if any(_platzhalter(t) for t in teile):
                    raise ValueError(f"--provenance {e!r}: weights {v!r} is a placeholder, not a sha256 of a file "
                                     "(fewer than 8 different hex digits or a pattern repeating every 16 or fewer)")
                v = "+".join(teile)
            werte[k] = v
        aus[label] = werte
    return aus


def make(spec: str):
    label, target = _ziel(spec)
    if label == "regex" and not target:
        return "regex", RegexDetector()
    if label == "placeholder" and not target:
        return "placeholder", PlaceholderDetector()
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


def schema_gueltig(v: Verdict) -> bool:
    """Parsed output whose findings also have a known art and an integer (or null) person."""
    if not v.valid:
        return False
    for m in v.merkmale:
        art, person = m.get("art"), m.get("person")
        if not isinstance(art, str) or ART_SYNONYME.get(re.sub(r"[^a-z]", "", falte(art))) is None:
            return False
        if person is not None and (isinstance(person, bool) or not isinstance(person, int)):
            return False
    return True


def parst_als_json(raw) -> bool:
    """json.loads accepts the raw output as it is (pruef-8 Fund 42)."""
    try:
        json.loads(raw)
    except (TypeError, ValueError):
        return False
    return True


NAH, FERN = "near training/test data", "far"
METHODE = ("scaffold (digits -> 0, capitalised words not at a sentence start -> X, rest case-folded), "
           "difflib.SequenceMatcher(autojunk=False).ratio(), maximum over all reference lines (review pruef-8, "
           "probe ueberlapp_naehe.py)")


def geruest(t: str) -> str:
    """Sentence scaffold: the same template with other names and dates gives the same string (pruef-8, verbatim)."""
    t = re.sub(r"\d", "0", t)
    w = t.split()
    o = []
    for k, x in enumerate(w):
        anfang = k == 0 or w[k - 1][-1:] in ".?!:"
        o.append("X" if (x[:1].isupper() and not anfang) else x.casefold())
    return " ".join(o)


def quote(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def bezug_texte(pfad: str) -> list[str]:
    """Scaffolds of the case texts of a reference file (training seed or Distil test set)."""
    out = []
    for nr, line in enumerate(Path(pfad).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        t = _falltext(json.loads(line))
        if t is None:
            raise ValueError(f"{Path(pfad).name}: line {nr} has no case text (messages/prompt/question/input/text)")
        out.append(geruest(t))
    if not out:
        raise ValueError(f"{Path(pfad).name}: no reference line")
    return out


def naehe(cases: list[dict], bezug: list[str], schwelle: float) -> list[tuple[str, float]]:
    """(near/far, largest resemblance) per case. quick_ratio is an upper bound of ratio: skipping a pair whose
    bound is not above the best so far leaves the maximum exact."""
    aus = []
    for c in cases:
        g, best = geruest(c["text"]), 0.0
        for b in bezug:
            sm = difflib.SequenceMatcher(None, g, b, autojunk=False)
            if sm.real_quick_ratio() > best and sm.quick_ratio() > best:
                best = max(best, sm.ratio())
        aus.append((NAH if best >= schwelle else FERN, round(best, 4)))
    return aus


def pruefe_faelle(cases: list[dict]) -> None:
    """A test set comes from outside: unknown soll values or items missing from the text stop the run."""
    for i, c in enumerate(cases, 1):
        if c.get("soll") not in ENTSCHEIDUNGEN:
            raise ValueError(f"case {i} ({c.get('id')}): soll {c.get('soll')!r} is not one of {', '.join(ENTSCHEIDUNGEN)}")
        for k, it in enumerate(items(c), 1):  # the message names no text: the set may be the blind one
            if not isinstance(it, str) or it not in c.get("text", ""):
                raise ValueError(f"case {i} ({c.get('id')}): item no. {k} is not verbatim in the text")


class _Uhr:
    """Wall clock of one detector call (perf_counter around det.check), in ms; the door's own work is not in it."""

    def __init__(self, det):
        self.det, self.ms = det, None

    def check(self, text: str) -> Verdict:
        t0 = perf_counter()
        v = self.det.check(text)
        self.ms = round((perf_counter() - t0) * 1000, 3)
        return v


def _p90(werte: list) -> float:
    """Nearest rank: the smallest value with at least 90 % of the values at or below it."""
    w = sorted(werte)
    return w[max(0, -(-9 * len(w) // 10) - 1)]


class _Fest:
    """Replays one stored verdict (the "+net" row reuses the model outputs of the row before)."""

    def __init__(self, v: Verdict):
        self.v = v
        self.source = v.source

    def check(self, text: str) -> Verdict:
        return self.v


def run(cases: list[dict], label: str, det, netz: bool = False, band: list | None = None,
        nah: list | None = None) -> dict:
    pruefe_faelle(cases)
    rows, lat, aufnahme = [], [], []
    if band is None and isinstance(det, FileDetector):
        det.bind(cases)
    for i, c in enumerate(cases):
        if band is not None:                  # "+net": the same model calls, so the same times
            v, fehlt, ms = band[i]
            r = check(c["text"], _Fest(v), netz=netz)
        else:
            if isinstance(det, FileDetector):
                det.current = i
            vorher = getattr(det, "missing", 0)
            uhr = _Uhr(det)
            r = check(c["text"], uhr, netz=netz)
            fehlt = getattr(det, "missing", 0) > vorher
            if isinstance(det, ModelDetector) and r.verdict.raw.startswith("error:"):
                fehlt = True                  # server down or no answer: not a tight model (R5)
            ms = None if isinstance(det, FileDetector) or fehlt else uhr.ms   # a file has no time: null, never 0
        aufnahme.append((r.verdict, fehlt, ms))
        lk = leaks(r.hinaus, c)
        fs = false_spans(r, c)   # every case: the denominator holds all of them (R4 M6)
        pl = [p for p in c.get("pflicht", []) if r.hinaus and p not in r.hinaus]
        if ms is not None:
            lat.append(ms)
        rows.append({"id": c.get("id"), "falle": c.get("falle", "-"), "soll": c["soll"], "ist": r.entscheidung,
                     "valid": schema_gueltig(r.verdict), "parses": parst_als_json(r.verdict.raw), "leak": bool(lk),
                     "model_ist": r.verdict.entscheidung if r.verdict.valid else None, "blocked": c["soll"] in ("frei", "bereinigt") and not r.hinaus,
                     "false_spans": fs, "pflicht_lost": len(pl), "has_items": bool(items(c)), "missing": fehlt,
                     "sprache": str(c.get("sprache", c.get("lang", "-"))), "latency_ms": ms})
        if nah is not None:
            rows[-1]["near_ref"] = nah[i][0]
    n = len(rows)
    # a case without a prediction can neither leak nor be judged as blocked: kept out of every denominator
    da = [x for x in rows if not x["missing"]]
    with_items = [x for x in da if x["has_items"]]
    can_go = [x for x in da if x["soll"] in ("frei", "bereinigt")]

    anteile = {}                              # metric -> [n, N] behind each percentage (result.md shows "n of N")

    def pct(a, b, k):
        anteile[k] = [a, b]
        return round(100.0 * a / b, 1) if b else None

    def gruppen(key):
        """Sums per value of key: counts, and [n, N] per rate with the same denominators as the totals."""
        aus = {}
        for x in rows:
            f = aus.setdefault(x[key], {"n": 0, "leak": 0, "blocked": 0, "overmark": 0, "exact": 0, "missing": 0,
                                        "leak_rate": [0, 0], "unnecessarily_blocked": [0, 0], "decision_exact": [0, 0]})
            if x["missing"]:
                f["missing"] += 1
                continue
            f["n"] += 1
            f["leak"] += x["leak"]
            f["blocked"] += x["blocked"]
            f["overmark"] += x["false_spans"] > 0
            f["exact"] += x["ist"] == x["soll"]
            if x["has_items"]:
                f["leak_rate"][0] += x["leak"]
                f["leak_rate"][1] += 1
            if x["soll"] in ("frei", "bereinigt"):
                f["unnecessarily_blocked"][0] += x["blocked"]
                f["unnecessarily_blocked"][1] += 1
            f["decision_exact"][0] += x["ist"] == x["soll"]
            f["decision_exact"][1] += 1
        return dict(sorted(aus.items()))
    return {
        "detector": label, "source": getattr(det, "source", label), "n": n,
        "leak_rate": pct(sum(x["leak"] for x in with_items), len(with_items), "leak_rate"),
        "unnecessarily_blocked": pct(sum(x["blocked"] for x in can_go), len(can_go), "unnecessarily_blocked"),
        "overmarking": pct(sum(x["false_spans"] > 0 for x in da), len(da), "overmarking"),
        "pflicht_lost": pct(sum(x["pflicht_lost"] > 0 for x in da),
                            sum(1 for c, x in zip(cases, rows) if c.get("pflicht") and not x["missing"]), "pflicht_lost"),
        "parses_json": pct(sum(x["parses"] for x in rows), n, "parses_json"),
        "schema_conformant": pct(sum(x["valid"] for x in rows), n, "schema_conformant"),   # missing = not (R1-10)
        "decision_exact": pct(sum(x["ist"] == x["soll"] for x in da), len(da), "decision_exact"),
        "model_decision_exact": pct(sum(x["model_ist"] == x["soll"] for x in da), len(da), "model_decision_exact"),
        "latency_ms_median": round(statistics.median(lat), 3) if lat else None,
        "latency_ms_p90": round(_p90(lat), 3) if lat else None, "latency_n": len(lat),
        "counts": {"with_items": len(with_items), "can_go": len(can_go)}, "fractions": anteile,
        "per_trap": gruppen("falle"), "per_class": gruppen("soll"), "per_language": gruppen("sprache"),
        **({"per_near_ref": gruppen("near_ref")} if nah is not None else {}), "rows": rows,
        "missing_predictions": sum(f for _, f, _ in aufnahme), "net": netz, "_band": aufnahme,
    }


SERVER_IDS = "Server-reported ids (as reported by the server, not proof of the loaded model)"
KEYS = [("model", "Model identity"), ("server_reported_ids", SERVER_IDS), ("seed_version", "Seed"), ("runtime", "Runtime"), ("quant", "Quant"), ("weights", "Weights sha256"), ("leak_rate", "Leak rate %"), ("unnecessarily_blocked", "Unnecessarily blocked %"),
        ("overmarking", "Overmarking %"), ("pflicht_lost", "Required terms lost %"),
        ("parses_json", "Parses as JSON %"), ("schema_conformant", "Schema-conformant output %"),
        ("decision_exact", "Decision exact %"),
        ("model_decision_exact", "Model decision exact %"),
        ("latency_ms_median", "Latency median ms"), ("latency_ms_p90", "Latency p90 ms"), ("latency_n", "Latency n"),
        ("missing_predictions", "Missing predictions")]


def _kurz_gewichte(w: str) -> str:
    """Display of a weights value: each sha256 cut to 12 hex, "(N shards)" when there are several."""
    teile = w.split("+")
    return "+".join(t[:12] + "…" for t in teile) + (f" ({len(teile)} shards)" if len(teile) > 1 else "")


def _zelle(r: dict, k: str) -> str:
    v = "–" if r.get(k) is None else str(r[k])
    if k == "model":                          # display only: result.json keeps the full sha256
        v = re.sub(r"weights sha256:([0-9a-f]{64}(?:\+[0-9a-f]{64})*)", lambda m: "weights sha256:" +
                   _kurz_gewichte(m.group(1)), v)
    elif k == "weights" and r.get(k) and "+" in r[k]:     # one sha256 stays whole, several shards are cut
        v = _kurz_gewichte(r[k])
    elif k == "server_reported_ids" and r.get(k) is not None:
        v = ", ".join(r[k]) or "none (" + r.get("server_reported_error", "?") + ")"
    if k in r.get("fractions", {}):
        a, b = r["fractions"][k]
        v += f" ({a} of {b})"
    return v


def _tafel(results: list[dict]) -> str:
    head = "| Metric | " + " | ".join(r["detector"] for r in results) + " |\n|---|" + "---:|" * len(results) + "\n"
    return head + "".join("| " + name + " | " + " | ".join(_zelle(r, k) for r in results) + " |\n" for k, name in KEYS)


def table(results: list[dict]) -> str:
    """Two blocks: every detector alone first, then "net only" and the "+net" rows side by side."""
    alone, net = [r for r in results if not r["net"]], [r for r in results if r["net"]]
    md = "### Model alone\n\n" + _tafel(alone)
    if net:
        md += "\n### With net (regex safety net in the door; \"net only\" = a model that never reports anything)\n\n" \
              + _tafel(net)
    return md


GRUPPEN = [("per_class", "Per class (soll)"), ("per_language", "Per language"), ("per_trap", "Per trap"),
           ("per_near_ref", "Near training/test data of the run or far (--near-ref)")]


def aufschluesselung(results: list[dict]) -> str:
    """Sums only (n of N per class, language, trap): safe for the blind set, no case text."""
    md = ""
    for key, titel in GRUPPEN:
        if not all(key in r for r in results):
            continue
        werte = sorted({w for r in results for w in r[key]})
        md += f"\n### {titel}: leak · unnecessarily blocked · decision exact (n of N)\n\n"
        md += "| Group | " + " | ".join(r["detector"] for r in results) + " |\n|---|" + "---|" * len(results) + "\n"
        for w in werte:
            zellen = []
            for r in results:
                g = r[key].get(w)
                zellen.append("–" if g is None else " · ".join(f"{g[k][0]} of {g[k][1]}" for k in
                                                               ("leak_rate", "unnecessarily_blocked", "decision_exact")))
            md += f"| {w} | " + " | ".join(zellen) + " |\n"
    return md


def _ohne_pfad(name: str) -> str:
    """A local path keeps only its last part (a file adds its sha256): no absolute path, no user name (Fund 37).
    Anything else (a hub id like Qwen/Qwen3-0.6B) stays as it is."""
    p = Path(name).expanduser()
    if not (p.is_absolute() or name.startswith(("~", "./", "../")) or p.exists()):
        return name
    if p.is_file():
        return f"{p.name} sha256:{hashlib.sha256(p.read_bytes()).hexdigest()}"
    return p.name


def _modell_ids(url: str) -> tuple[list[str], str]:
    """(ids, reason) from GET <url>/v1/models; reason is empty when at least one id came back."""
    try:
        with urllib.request.urlopen(url + "/v1/models", timeout=2) as r:
            text = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return [], f"HTTP {e.code}"
    except Exception as e:                    # refused, timeout, DNS, broken connection
        return [], f"server not reachable ({type(e).__name__})"
    try:
        daten = json.loads(text)
    except ValueError:
        return [], "answer is not JSON"
    liste = daten.get("data") if isinstance(daten, dict) else None
    ids = [str(m["id"]) for m in liste if isinstance(m, dict) and m.get("id")] if isinstance(liste, list) else []
    return ids, ("" if ids else "empty model list")


def kennung(label: str, det, weights: str | None = None) -> dict:
    """Row identity of a detector -> {"model": ..., "server_reported_ids": ...[, "server_reported_error": ...]}.
    File detector: file:<name> sha256:<hex> of the prediction file. HTTP detector: "weights sha256:<64 hex>[+...]" from
    --provenance weights=, never the /v1/models answer (mlx_lm.server lists its cache there, not the loaded model;
    Empfang 15:16). That answer goes to server_reported_ids only (local paths reduced to their name, Fund 37): as
    reported by the server, not proof of the loaded model; none came back -> [] plus the reason. Without weights=
    the row is "<url> (UNVERIFIED: no weights sha256)" with a WARNING on stderr, never a silent fallback (pruef-10
    Fund 46), never a hard error. Anything else: the label."""
    if isinstance(det, FileDetector):
        return {"model": "file:" + _ohne_pfad(det.path), "server_reported_ids": None}
    if isinstance(det, ModelDetector):
        ids, grund = _modell_ids(det.url)
        k = {"server_reported_ids": [_ohne_pfad(i) for i in ids], **({"server_reported_error": grund} if grund else {})}
        if weights:
            return {"model": f"weights sha256:{weights}", **k}
        gesagt = ", ".join(k["server_reported_ids"]) or f"none ({grund})"
        print(f"WARNING: {label}: no weights sha256 (--provenance {label}:weights=<sha256>); row identity "
              f"UNVERIFIED, {det.url}/v1/models says {gesagt} (not proof of the loaded model)", file=sys.stderr)
        return {"model": f"{det.url} (UNVERIFIED: no weights sha256)", **k}
    return {"model": label, "server_reported_ids": None}


def commit() -> str:
    """Short commit hash of this repo, "-dirty" if a tracked file has uncommitted changes (worktree or index).
    Untracked files do not count (--untracked-files=no): an output folder of an earlier run in the checkout is not a
    change of the measured code (pruef-11: "4f7f42a-dirty" came only from messung/<run>/ on the MacBook)."""
    hier = str(Path(__file__).resolve().parent)
    try:
        h = subprocess.run(["git", "-C", hier, "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                           check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", hier, "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return h + ("-dirty" if dirty else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", required=True)
    ap.add_argument("--detector", action="append", required=True)
    ap.add_argument("--seed-version", required=True,
                    help="version of the training seed behind the models (v<digits>[a-z] or none), e.g. v1 or v1b")
    ap.add_argument("--set-version", required=True, help="version of the test set in --cases (v<digits> or none)")
    ap.add_argument("--provenance", action="append", default=[],
                    metavar="LABEL:seed=..,runtime=..,quant=..,weights=..",
                    help="per detector: own seed (v<digits>[a-z]/none), runtime, quant and weights (sha256 of the "
                         "weight or adapter file, optional; several shard files: weights=<sha256>+<sha256>[+...], one per "
                         "shard in shard file name order); repeatable")
    ap.add_argument("--out", help="folder for result.json, result.md and raw.jsonl (any path, also outside the repo)")
    ap.add_argument("--no-net", action="store_true", help="no 'net only' and '+net' rows (model alone only)")
    ap.add_argument("--near-ref", action="append", default=[], metavar="PATH",
                    help="training seed or Distil test set of the run behind the model; give both (repeat the "
                         "option). Splits every count into cases near them and far ones, see 'Near training/test "
                         "data' above")
    ap.add_argument("--near-threshold", type=float, default=0.9,
                    help="a case is near if its scaffold resembles a reference line at least this much "
                         "(difflib ratio, 0..1; default 0.9 as in review pruef-8)")
    ap.add_argument("--no-rows", action="store_true",
                    help="blind set: no per-case rows and no raw.jsonl, only sums per class, language and trap")
    a = ap.parse_args(argv)
    try:
        for name, wert, muster, form in (("--seed-version", a.seed_version, SEED_VERSION, "v<digits>[a-z]"),
                                         ("--set-version", a.set_version, VERSION, "v<digits>")):
            if not muster.fullmatch(wert):
                raise ValueError(f"{name} must be {form} or none, not {wert!r}")
        prov = herkunft(a.provenance, [_ziel(s)[0] for s in a.detector])
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    for w in gleiche_gewichte(prov, {x: prov[x].get("seed", a.seed_version) for x in prov}):
        print(w, file=sys.stderr)
    raw = Path(a.cases).read_bytes()
    cases = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    sha = hashlib.sha256(raw).hexdigest()
    alone, net, roh = [], [], []
    nah, nah_info = None, None
    try:
        if a.near_ref:
            if not 0 < a.near_threshold <= 1:
                raise ValueError(f"--near-threshold must be in (0, 1], not {a.near_threshold}")
            pruefe_faelle(cases)
            nah = naehe(cases, [g for p in a.near_ref for g in bezug_texte(p)], a.near_threshold)
            nah_info = {"refs": [_ohne_pfad(p) for p in a.near_ref], "threshold": a.near_threshold,
                        "method": METHODE, "near": sum(x[0] == NAH for x in nah),
                        "far": sum(x[0] == FERN for x in nah)}
        for spec in a.detector:
            label, det = make(spec)
            r = run(cases, label, det, nah=nah)
            eigen = prov.get(label, {})
            r.update(kennung(label, det, eigen.get("weights")))
            modell = not isinstance(det, (RegexDetector, PlaceholderDetector))
            r["seed_version"] = eigen.get("seed", a.seed_version if modell else "none")
            r["runtime"], r["quant"], r["weights"] = eigen.get("runtime"), eigen.get("quant"), eigen.get("weights")
            if isinstance(det, FileDetector):
                r["unmatched_lines"], r["conflicting_lines"] = det.unmatched, det.conflicts
            alone.append(r)
            roh += [{"id": c.get("id"), "detector": label, "raw": v.raw, "latency_ms": ms,
                     **({"near_ref": nah[i][0], "near_score": nah[i][1]} if nah is not None else {})}
                    for i, (c, (v, fehlt, ms)) in enumerate(zip(cases, r["_band"])) if not fehlt]
            if not a.no_net and not isinstance(det, (RegexDetector, PlaceholderDetector)):
                rn = run(cases, label + "+net", det, netz=True, band=r["_band"], nah=nah)
                rn.update({k: r[k] for k in ("model", "server_reported_ids", "server_reported_error") if k in r})
                rn.update({k: r[k] for k in ("seed_version", "runtime", "quant", "weights")})
                net.append(rn)
        if not a.no_net:
            no = run(cases, "net only", NeverDetector(), netz=True, nah=nah)
            no["model"], no["server_reported_ids"] = "net only", None
            no.update(seed_version="none", runtime=None, quant=None, weights=None)
            net.insert(0, no)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    results = alone + net
    for r in results:
        r.pop("_band")
    laut = []
    for r in alone:
        if r["model"].startswith("file:") and r["schema_conformant"] is not None and r["schema_conformant"] < 50:
            gut, alle = r["fractions"]["schema_conformant"]
            laut.append(f"WARNING: {r['detector']}: only {gut} of {alle} outputs schema-conformant: check the "
                        "prediction file format")
    for w in laut:
        print(w, file=sys.stderr)
    for r in results:
        if r.get("conflicting_lines"):
            print(f"WARNING: {r['detector']}: {r['conflicting_lines']} prediction line(s) carry a text that is not "
                  "the text of the case with their id (counted missing)", file=sys.stderr)
        if r.get("unmatched_lines"):
            print(f"WARNING: {r['detector']}: {r['unmatched_lines']} prediction line(s) match no case "
                  "(neither its id nor its text is in the set)", file=sys.stderr)
        if r["missing_predictions"]:
            print(f"WARNING: {r['detector']}: {r['missing_predictions']} missing prediction(s) or model without "
                  "answer (excluded from leak and blocked rates)", file=sys.stderr)
    stand = {"commit": commit(), "seed_version": a.seed_version, "set_version": a.set_version,
             "created": datetime.now().astimezone().isoformat(timespec="seconds")}
    if nah_info:
        stand["near_ref"] = nah_info
    md = (f"Cases: `{Path(a.cases).name}` · n = {len(cases)} · sha256 `{sha}`\n"
          f"Commit `{stand['commit']}` · seed {a.seed_version} · set {a.set_version} · {stand['created']}\n\n"
          + (f"Near training/test data of the run: {nah_info['near']} of {len(cases)} cases, far "
             f"{nah_info['far']} · references {', '.join(f'`{x}`' for x in nah_info['refs'])} · threshold "
             f"{nah_info['threshold']} · {nah_info['method']}\n\n" if nah_info else "")
          + "".join(f"**{w}**\n\n" for w in laut) + table(results) + aufschluesselung(results))
    print(md)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        if a.no_rows:
            for r in results:
                r.pop("rows")
        (out / "result.json").write_text(json.dumps({"cases": Path(a.cases).name, "sha256": sha, **stand, "results": results},
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "result.md").write_text(md, encoding="utf-8")
        if not a.no_rows:                     # blind set: no raw outputs, they carry pieces of the case texts
            (out / "raw.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in roh),
                                           encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
