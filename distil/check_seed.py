#!/usr/bin/env python3
"""Stdlib-only checker for the Airlock Distil seed (train.jsonl).

Usage: python3 distil/check_seed.py [distil/train.jsonl] [--saat {v1,v1b,v2,v3}]

Count targets per seed version (SAATEN): v1 and v2 40 lines (15 bereinigt / 12 bleibt / 13 frei), v3 52 lines
(21 / 16 / 15; v3 = v2 unchanged + 12 lines for F1 and F4), v1b 52 lines (21 / 16 / 15; v1b = v1 unchanged + the same
12 lines). Selection: --saat, or without it by the folder name of the file (seed-v3 -> v3, seed-v1b -> v1b, anything
else -> v2, which equals v1). Output and exit code for v1/v2 are unchanged.

Checks per line: messages format (optional system, then user, then assistant), assistant content is exactly
one JSON object with keys "entscheidung" and "merkmale" in that order, entscheidung in bleibt/bereinigt/frei,
each merkmal has text/art/person with a known art and an int person, persons numbered 1..n without gaps,
every merkmal text occurs verbatim in the user input, frei has empty merkmale, bereinigt has merkmale.
Across lines: no duplicate inputs, counts per entscheidung (target 15/12/13 of 40), every art at least 3 times.
If job_description.json lies next to the file, its task_description must equal core/prompt.py SYSTEM_PROMPT;
a system message inside a line must equal it as well. Exit 0 only with zero errors.
"""
import argparse
import collections
import importlib.util
import json
import pathlib
import sys

ARTEN = ("name", "geburtsdatum", "adresse", "telefon", "email", "kennzeichen", "sonstiges")
SAATEN = {
    "v1": ({"bereinigt": 15, "bleibt": 12, "frei": 13}, 40),
    "v2": ({"bereinigt": 15, "bleibt": 12, "frei": 13}, 40),
    "v3": ({"bereinigt": 21, "bleibt": 16, "frei": 15}, 52),
    "v1b": ({"bereinigt": 21, "bleibt": 16, "frei": 15}, 52),
}
ZIEL, ZIEL_ZEILEN = SAATEN["v2"]  # default (v1/v2)
MIN_JE_ART = 3

HIER = pathlib.Path(__file__).resolve().parent


def system_prompt():
    pfad = HIER.parent / "core" / "prompt.py"
    if not pfad.is_file():
        return None
    spec = importlib.util.spec_from_file_location("airlock_prompt", pfad)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, "SYSTEM_PROMPT", None)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check an Airlock Distil seed (train.jsonl).")
    ap.add_argument("datei", nargs="?", default=str(HIER / "train.jsonl"))
    ap.add_argument("--saat", choices=sorted(SAATEN), help="count targets; default: seed-v3 folder -> v3, seed-v1b folder -> v1b, else v2")
    args = ap.parse_args(argv)
    datei = pathlib.Path(args.datei)
    ordner = {"seed-v3": "v3", "seed-v1b": "v1b"}
    saat = args.saat or ordner.get(datei.resolve().parent.name, "v2")
    ZIEL, ZIEL_ZEILEN = SAATEN[saat]
    fehler = []
    sp = system_prompt()
    if sp is None:
        print("warning: core/prompt.py not found, system prompt not compared")

    jd = datei.parent / "job_description.json"
    if jd.is_file():
        try:
            td = json.loads(jd.read_text(encoding="utf-8")).get("task_description")
            if sp is not None and td != sp:
                fehler.append("job_description.json: task_description differs from core/prompt.py SYSTEM_PROMPT")
        except json.JSONDecodeError as e:
            fehler.append(f"job_description.json: invalid JSON ({e.msg})")

    je_ent = collections.Counter()
    je_art = collections.Counter()
    gesehen = {}
    n = 0
    for nr, zeile in enumerate(datei.read_text(encoding="utf-8").splitlines(), 1):
        if not zeile.strip():
            continue
        n += 1
        def f(msg):
            fehler.append(f"line {nr}: {msg}")
        try:
            d = json.loads(zeile)
        except json.JSONDecodeError as e:
            f(f"invalid JSON ({e.msg})")
            continue
        msgs = d.get("messages") if isinstance(d, dict) else None
        if not isinstance(msgs, list) or not all(isinstance(x, dict) for x in msgs):
            f("messages missing or not a list of objects")
            continue
        rollen = [x.get("role") for x in msgs]
        if rollen not in (["user", "assistant"], ["system", "user", "assistant"]):
            f(f"roles {rollen}, expected [system,] user, assistant")
            continue
        if not all(isinstance(x.get("content"), str) for x in msgs):
            f("content must be a string")
            continue
        if rollen[0] == "system" and sp is not None and msgs[0]["content"] != sp:
            f("system message differs from SYSTEM_PROMPT")
        frage, antwort = msgs[-2]["content"], msgs[-1]["content"]
        schluessel = " ".join(frage.split()).casefold()
        if schluessel in gesehen:
            f(f"duplicate input (same as line {gesehen[schluessel]})")
        gesehen.setdefault(schluessel, nr)
        try:
            a = json.loads(antwort)
        except json.JSONDecodeError as e:
            f(f"assistant content is not JSON ({e.msg})")
            continue
        if not isinstance(a, dict) or list(a) != ["entscheidung", "merkmale"]:
            f("assistant JSON must be an object with exactly entscheidung, merkmale (in this order)")
            continue
        ent, mm = a["entscheidung"], a["merkmale"]
        if ent not in ZIEL:
            f(f"unknown entscheidung {ent!r}")
            continue
        je_ent[ent] += 1
        if not isinstance(mm, list):
            f("merkmale is not a list")
            continue
        if ent == "frei" and mm:
            f("frei must have empty merkmale")
        if ent == "bereinigt" and not mm:
            f("bereinigt without merkmale (would be frei)")
        personen = []
        for i, x in enumerate(mm, 1):
            if not isinstance(x, dict) or list(x) != ["text", "art", "person"]:
                f(f"merkmal {i}: keys must be text, art, person")
                continue
            t, art, p = x["text"], x["art"], x["person"]
            if not isinstance(t, str) or not t.strip():
                f(f"merkmal {i}: empty text")
                continue
            if t not in frage:
                f(f"merkmal {i}: text {t!r} not verbatim in input")
            if art not in ARTEN:
                f(f"merkmal {i}: unknown art {art!r}")
            else:
                je_art[art] += 1
            if not isinstance(p, int) or isinstance(p, bool) or p < 1:
                f(f"merkmal {i}: person must be an int >= 1")
            else:
                personen.append(p)
        if personen and sorted(set(personen)) != list(range(1, max(personen) + 1)):
            f(f"person numbers not 1..n without gaps: {sorted(set(personen))}")
        if personen and personen[0] != 1:
            f("first merkmal should belong to person 1")

    if n != ZIEL_ZEILEN:
        fehler.append(f"{n} lines, expected {ZIEL_ZEILEN}")
    for ent, soll in ZIEL.items():
        if je_ent[ent] != soll:
            fehler.append(f"entscheidung {ent}: {je_ent[ent]}, expected {soll}")
    for art in ARTEN:
        if je_art[art] < MIN_JE_ART:
            fehler.append(f"art {art}: {je_art[art]}, expected at least {MIN_JE_ART}")

    for x in fehler:
        print("ERROR", x)
    print(f"lines {n} | " + " ".join(f"{k} {je_ent[k]}" for k in ZIEL)
          + " | " + " ".join(f"{k} {je_art[k]}" for k in ARTEN)
          + f" | {len(fehler)} errors")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
