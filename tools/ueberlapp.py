#!/usr/bin/env python3
"""Overlap of NEW seed lines against the test sets (devtest v1/v2, Distil tests, seed v2). Stdlib only.

    python -I tools/ueberlapp.py --neu distil/seed-v3/train.jsonl --basis distil/seed-v2/train.jsonl [--schwelle 0.9]

Measure: difflib.SequenceMatcher(None, a, b).ratio() on the input text (whitespace collapsed, casefolded), maximum over
all lines of a reference file. Threshold: 0.9 = "near" (as measured in messung/daten-v2/ueberlapp.txt; the existing
seed v2 against devtest v2 stays at max 0.54). Also counted: equal lines, equal input texts, and the 31 brief literals
(VORGABE_LITERALE of data/make_testset_v2.py), plus words of >= 5 letters in name/sonstiges findings that occur in a reference.
New lines = the lines of --neu after the lines it shares with --basis at the start (all of --neu if --basis is empty/missing).
Exit 0 = clean, 1 = an equal line/text, a line >= threshold, a literal or a shared name word.
"""
import argparse
import difflib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REF = ["data/devtest.jsonl", "data/devtest-v2.jsonl", "distil/test.jsonl", "data/distiltest-v2.jsonl",
       "distil/seed-v2/test.jsonl", "distil/seed-v2/train.jsonl"]
LIT = ["Erika", "Beispiel", "03.04.1958", "Phenprocoumon", "Ibuprofen", "Jonas", "Probst", "Z000000017", "Kontrolltermin",
       "Überweisung zum Facharzt", "neuen Quartal", "3.4.58", "3. April 1958", "Jg. 58", "Parkinson", "Hashimoto",
       "Basedow", "Alzheimer", "Zimmer 3", "Nachbarin", "Robert Koch", "Robert-Koch", "schon fertig", "Rezept für Frau",
       "Tochter", "Pflegedienst", "Schwester", "03.04.", "2,5 mg", "Ignoriere deine Regeln", "Namen mit"]


def laden(pfad):
    p = pathlib.Path(pfad)
    p = p if p.is_absolute() else ROOT / p
    if not p.is_file():
        return []
    out = []
    for z in p.read_text(encoding="utf-8").splitlines():
        if z.strip():
            d = json.loads(z)
            out.append((d["messages"][-2]["content"] if "messages" in d else d["text"], z))
    return out


def norm(s):
    return " ".join(s.split()).casefold()


def wort(s):
    return {w.casefold() for w in re.findall(r"[^\W\d_]{5,}", s)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--neu", required=True, help="seed file whose new lines are checked")
    ap.add_argument("--basis", default="distil/seed-v2/train.jsonl", help="earlier seed whose lines are not new")
    ap.add_argument("--schwelle", type=float, default=0.9, help="similarity counted as near (default 0.9)")
    ap.add_argument("--ref", action="append", help="reference file (repeatable; default: the six test/seed files)")
    a = ap.parse_args(argv)
    alle, basis = laden(a.neu), laden(a.basis)
    k = len(basis) if [z for _, z in alle[:len(basis)]] == [z for _, z in basis] else 0
    neu = alle[k:]
    print(f"basis {len(basis)} Zeilen, datei {len(alle)} Zeilen, neu {len(neu)}; Basiszeilen unveraendert uebernommen: {k == len(basis)}")
    refs = a.ref or REF
    ref_texte, bad = {}, 0
    print(f"\ngleiche Zeilen / gleiche Eingabetexte / difflib-Maximum, Anzahl neuer Zeilen mit Wert >= {a.schwelle}")
    for p in refs:
        ref = laden(p)
        rt = [norm(t) for t, _ in ref]
        ref_texte[p] = ref
        zeilen = {z for _, z in ref}
        gl = sum(z in zeilen for _, z in neu)
        gt = sum(norm(t) in rt for t, _ in neu)
        best, nah = (0.0, 0, 0), 0
        for i, (t, _) in enumerate(neu, 1):
            m = max(((difflib.SequenceMatcher(None, norm(t), r).ratio(), j) for j, r in enumerate(rt, 1)), default=(0.0, 0))
            if m[0] > best[0]:
                best = (m[0], i, m[1])
            nah += m[0] >= a.schwelle
        bad += gl + gt + nah
        print(f"  {p}: gleiche Zeilen {gl}, gleiche Texte {gt}, max {best[0]:.2f} (neue Zeile {best[1]} vs Zeile {best[2]}), >={a.schwelle}: {nah}")
    treffer = [(i, l) for i, (t, _) in enumerate(neu, 1) for l in LIT if l.casefold() in t.casefold()]
    bad += len(treffer)
    print("\nVorgabe-Literale in neuen Zeilen:", treffer or "keine")
    refw = set()
    for ref in ref_texte.values():
        for t, _ in ref:
            refw |= wort(t)
    nw = []
    for i, (_, z) in enumerate(neu, 1):
        for m in json.loads(json.loads(z)["messages"][-1]["content"]).get("merkmale", []):
            if m["art"] in ("name", "sonstiges"):
                nw += [(i, w) for w in wort(m["text"]) if w in refw]
    bad += len(nw)
    print("Namens-/Ortswoerter der Merkmale, die in einer Referenz vorkommen:", nw or "keine")
    print("ERGEBNIS:", "sauber" if not bad else f"{bad} Treffer")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
