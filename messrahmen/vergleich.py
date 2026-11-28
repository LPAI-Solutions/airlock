#!/usr/bin/env python3
"""Messrahmen „Basis gegen Lösung“ — nur Standardbibliothek, keine Fachlogik.

Fallliste rein (JSONL: ein Objekt je Zeile, oder JSON-Liste), zwei Varianten laufen
über dieselben Fälle, Ergebnis als JSON + Markdown-Tabelle raus.

  python3 messrahmen/vergleich.py --faelle F.jsonl --basis modul:funktion --loesung modul:funktion [--aus ergebnisse/]

Fall:      {"id": "f1", "eingabe": <beliebig>, "erwartet": <optional>}
Variante:  def funktion(eingabe) -> ausgabe     (Python-Funktion; Modul relativ zum Arbeitsordner
                                                 oder zu --pfad; HTTP-Aufrufe gehören in die Funktion)
Bewertung: --bewertung exakt (Standard) | enthaelt | modul:funktion(ausgabe, erwartet) -> bool|float 0..1
Fälle ohne "erwartet" werden nur gemessen (Zeit, Fehler), nicht bewertet.

Exit: 0 ok · 2 leere Fallliste · 3 Fallliste kaputt · 4 Variante/Bewertung nicht ladbar · 5 Aufruf falsch
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import platform
import statistics
import sys
import time
import traceback
from pathlib import Path


class Abbruch(Exception):
    def __init__(self, code: int, text: str):
        super().__init__(text)
        self.code = code


def lade_faelle(pfad: Path) -> list[dict]:
    if not pfad.is_file():
        raise Abbruch(3, f"Fallliste nicht gefunden: {pfad}")
    roh = pfad.read_text(encoding="utf-8")
    if not roh.strip():
        raise Abbruch(2, f"Fallliste ist leer: {pfad}")
    faelle: list = []
    if roh.lstrip().startswith("["):
        try:
            faelle = json.loads(roh)
        except json.JSONDecodeError as e:
            raise Abbruch(3, f"Fallliste kaputt (JSON, Zeile {e.lineno}): {e.msg}") from None
    else:
        for nr, zeile in enumerate(roh.splitlines(), 1):
            if not zeile.strip() or zeile.lstrip().startswith("//"):
                continue
            try:
                faelle.append(json.loads(zeile))
            except json.JSONDecodeError as e:
                raise Abbruch(3, f"Fallliste kaputt (Zeile {nr}): {e.msg}") from None
    if not faelle:
        raise Abbruch(2, f"Fallliste enthält keine Fälle: {pfad}")
    gesehen: set = set()
    for i, f in enumerate(faelle, 1):
        if not isinstance(f, dict) or "eingabe" not in f:
            raise Abbruch(3, f"Fall {i} ist kein Objekt mit Feld 'eingabe'")
        f.setdefault("id", f"fall-{i}")
        if f["id"] in gesehen:
            raise Abbruch(3, f"Fall-ID doppelt: {f['id']}")
        gesehen.add(f["id"])
    return faelle


def lade_funktion(spec: str, rolle: str):
    modul, _, name = spec.partition(":")
    if not modul or not name:
        raise Abbruch(5, f"{rolle}: Form modul:funktion erwartet, bekam '{spec}'")
    try:
        fn = getattr(importlib.import_module(modul), name)
    except (ImportError, AttributeError) as e:
        raise Abbruch(4, f"{rolle} nicht ladbar ({spec}): {e}") from None
    if not callable(fn):
        raise Abbruch(4, f"{rolle} ist nicht aufrufbar: {spec}")
    return fn


def bewerter(art: str):
    if art == "exakt":
        return lambda aus, erw: float(aus == erw)
    if art == "enthaelt":
        return lambda aus, erw: float(str(erw).lower() in str(aus).lower())
    fn = lade_funktion(art, "Bewertung")
    return lambda aus, erw: float(fn(aus, erw))


def laufe(fn, faelle: list[dict], bewerte) -> list[dict]:
    zeilen = []
    for f in faelle:
        t0 = time.perf_counter()
        z = {"id": f["id"], "ausgabe": None, "fehler": None, "punkte": None}
        try:
            z["ausgabe"] = fn(f["eingabe"])
        except Exception as e:  # Variante darf scheitern; der Lauf nicht.
            z["fehler"] = f"{type(e).__name__}: {e}"
            z["spur"] = traceback.format_exc(limit=3)
        z["ms"] = round((time.perf_counter() - t0) * 1000, 3)
        if "erwartet" in f and z["fehler"] is None:
            try:
                z["punkte"] = bewerte(z["ausgabe"], f["erwartet"])
            except Exception as e:
                z["fehler"] = f"Bewertung: {type(e).__name__}: {e}"
        elif "erwartet" in f:
            z["punkte"] = 0.0
        zeilen.append(z)
    return zeilen


def zusammenfassen(zeilen: list[dict]) -> dict:
    bewertet = [z["punkte"] for z in zeilen if z["punkte"] is not None]
    ms = [z["ms"] for z in zeilen]
    return {
        "faelle": len(zeilen),
        "bewertet": len(bewertet),
        "punkte": round(sum(bewertet), 3),
        "quote": round(sum(bewertet) / len(bewertet), 4) if bewertet else None,
        "fehler": sum(1 for z in zeilen if z["fehler"]),
        "ms_median": round(statistics.median(ms), 3),
        "ms_summe": round(sum(ms), 3),
    }


def markdown(erg: dict) -> str:
    b, l = erg["basis"]["summe"], erg["loesung"]["summe"]
    q = lambda x: "–" if x is None else f"{x * 100:.1f} %"
    zeilen = [
        f"# Vergleich Basis gegen Lösung",
        "",
        f"Fallliste `{erg['meta']['faelle_datei']}` · sha256 `{erg['meta']['faelle_sha256'][:12]}` · "
        f"{erg['meta']['zeit']} · Python {erg['meta']['python']}",
        "",
        "| Kennzahl | Basis | Lösung | Differenz |",
        "|---|---:|---:|---:|",
        f"| Fälle | {b['faelle']} | {l['faelle']} | |",
        f"| Bewertet | {b['bewertet']} | {l['bewertet']} | |",
        f"| Punkte | {b['punkte']} | {l['punkte']} | {round(l['punkte'] - b['punkte'], 3):+} |",
        f"| Quote | {q(b['quote'])} | {q(l['quote'])} | "
        + ("–" if b["quote"] is None or l["quote"] is None else f"{(l['quote'] - b['quote']) * 100:+.1f} Pp")
        + " |",
        f"| Fehler | {b['fehler']} | {l['fehler']} | {l['fehler'] - b['fehler']:+} |",
        f"| Zeit Median (ms) | {b['ms_median']} | {l['ms_median']} | {round(l['ms_median'] - b['ms_median'], 3):+} |",
        "",
        f"Paarweise: Lösung besser in {erg['paarweise']['besser']}, schlechter in {erg['paarweise']['schlechter']}, "
        f"gleich in {erg['paarweise']['gleich']} Fällen.",
        "",
        "| Fall | Basis | Lösung |",
        "|---|---:|---:|",
    ]
    for zb, zl in zip(erg["basis"]["zeilen"], erg["loesung"]["zeilen"]):
        zelle = lambda z: "Fehler" if z["fehler"] else ("–" if z["punkte"] is None else f"{z['punkte']:g}")
        zeilen.append(f"| {zb['id']} | {zelle(zb)} | {zelle(zl)} |")
    return "\n".join(zeilen) + "\n"


class Parser(argparse.ArgumentParser):
    """Aufruffehler mit Exit 5 statt argparse-Standard 2 (2 heißt hier: leere Fallliste)."""

    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"ABBRUCH: Aufruf falsch: {message}", file=sys.stderr)
        raise SystemExit(5)


def main(argv: list[str] | None = None) -> int:
    ap = Parser(description=__doc__.split("\n")[0])
    ap.add_argument("--faelle", required=True, type=Path)
    ap.add_argument("--basis", required=True)
    ap.add_argument("--loesung", required=True)
    ap.add_argument("--bewertung", default="exakt")
    ap.add_argument("--pfad", action="append", default=[], help="zusätzlicher Suchpfad für Module")
    ap.add_argument("--aus", type=Path, help="Ordner für ergebnis.json + ergebnis.md (sonst nur stdout)")
    a = ap.parse_args(argv)
    sys.path[:0] = [str(Path.cwd())] + a.pfad
    try:
        faelle = lade_faelle(a.faelle)
        fb, fl = lade_funktion(a.basis, "Basis"), lade_funktion(a.loesung, "Lösung")
        bew = bewerter(a.bewertung)
    except Abbruch as e:
        print(f"ABBRUCH: {e}", file=sys.stderr)
        return e.code
    zb, zl = laufe(fb, faelle, bew), laufe(fl, faelle, bew)
    paar = {"besser": 0, "schlechter": 0, "gleich": 0}
    for x, y in zip(zb, zl):
        if x["punkte"] is None or y["punkte"] is None:
            continue
        paar["besser" if y["punkte"] > x["punkte"] else "schlechter" if y["punkte"] < x["punkte"] else "gleich"] += 1
    erg = {
        "meta": {
            "faelle_datei": str(a.faelle),
            "faelle_sha256": hashlib.sha256(a.faelle.read_bytes()).hexdigest(),
            "zeit": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "python": platform.python_version(),
            "basis": a.basis, "loesung": a.loesung, "bewertung": a.bewertung,
        },
        "basis": {"summe": zusammenfassen(zb), "zeilen": zb},
        "loesung": {"summe": zusammenfassen(zl), "zeilen": zl},
        "paarweise": paar,
    }
    md = markdown(erg)
    if a.aus:
        a.aus.mkdir(parents=True, exist_ok=True)
        (a.aus / "ergebnis.json").write_text(json.dumps(erg, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        (a.aus / "ergebnis.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
