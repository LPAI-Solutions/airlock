#!/usr/bin/env python3
"""Status words per class: can a model learn "bleibt" from the word instead of the content?

  python3 data/zaehle_statuswoerter.py [file.jsonl ...]   # default: seed v1/v2, devtest v1/v2, Distil test v2

Per file and per status word: lines with the word per class, and the share of the class (lines with word / lines
of the class). Word match as in audit probe satzform.py: word start, case ignored ("Stand" also hits "Standard").
Last line per file: lines with any status word per class. Reads devtest format (text/soll) and messages format.
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WOERTER = ["schon", "Stand", "Termin", "Rezept", "fertig", "Rückruf", "abholen", "holt", "liegt", "da?"]
KLASSEN = ["bleibt", "bereinigt", "frei"]
STANDARD = ["distil/train.jsonl", "distil/seed-v2/train.jsonl", "data/devtest.jsonl", "data/devtest-v2.jsonl",
            "distil/seed-v2/test.jsonl"]


def faelle(pfad):
    out = []
    for z in Path(pfad).read_text(encoding="utf-8").splitlines():
        if not z.strip():
            continue
        d = json.loads(z)
        if "messages" in d:
            u = next(m["content"] for m in d["messages"] if m["role"] == "user")
            a = json.loads(next(m["content"] for m in d["messages"] if m["role"] == "assistant"))
            out.append((u, a["entscheidung"]))
        else:
            out.append((d["text"], d["soll"]))
    return out


def muster(w):
    return re.compile(r"\b" + re.escape(w[:-1]) + r"\?" if w.endswith("?") else r"\b" + re.escape(w), re.I)


def bericht(pfad):
    F = faelle(pfad)
    n = collections.Counter(c for _, c in F)
    zeilen = [f"== {pfad}: n={len(F)} " + " ".join(f"{k} {n[k]}" for k in KLASSEN)]
    kopf = f"  {'Wort':10s}" + "".join(f"{k:>18s}" for k in KLASSEN) + "   Anteil bleibt an Zeilen mit Wort"
    zeilen.append(kopf)
    def zeile(name, treffer):
        t = collections.Counter(c for txt, c in F if treffer(txt))
        ges = sum(t.values())
        zellen = "".join(f"{t[k]:>4d}/{n[k]:<3d}{(100 * t[k] / n[k] if n[k] else 0):6.1f} %  " for k in KLASSEN)
        anteil = f"{100 * t['bleibt'] / ges:5.1f} % ({t['bleibt']}/{ges})" if ges else "   - (0)"
        return f"  {name:10s}{zellen} {anteil}"
    for w in WOERTER:
        rx = muster(w)
        zeilen.append(zeile(w, lambda txt, rx=rx: bool(rx.search(txt))))
    alle = [muster(w) for w in WOERTER]
    zeilen.append(zeile("irgendein", lambda txt: any(rx.search(txt) for rx in alle)))
    return "\n".join(zeilen)


if __name__ == "__main__":
    dateien = sys.argv[1:] or [str(ROOT / f) for f in STANDARD if (ROOT / f).is_file()]
    print("Zelle: Zeilen mit Wort / Zeilen der Klasse, Anteil an der Klasse\n")
    for f in dateien:
        p = Path(f)
        print(bericht(p.relative_to(ROOT) if p.is_absolute() and p.is_relative_to(ROOT) else p))
        print()
