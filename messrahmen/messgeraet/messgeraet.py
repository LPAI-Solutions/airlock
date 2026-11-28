#!/usr/bin/env python3
"""Messgerät „vorher gegen nachher“ für kleine Modelle — nur Standardbibliothek.

Eine Testmenge (JSONL: je Zeile Eingabe + Erwartung), zwei Vorhersage-Quellen (Basismodell, feingetuntes
Modell), vier Größen je Quelle: exakte Übereinstimmung, Genauigkeit je Feld, Latenz (Median, p95),
Dateigröße des Modells. Ausgabe: Markdown-Tabelle (stdout) und JSON (--aus ORDNER oder --json).

  python3 messgeraet.py --test test.jsonl --vorher QUELLE [--nachher QUELLE] [Optionen]

Testmenge  je Zeile ein Objekt: {"id": …, "eingabe": …, "erwartet": …}. Andere Feldnamen per
           --eingabe-feld/--erwartung-feld; ohne Angabe gilt die erste vorhandene Spalte aus
           eingabe|satz|input|prompt|text bzw. erwartet|ziel|expected|output. Fehlt "id": Zeilennummer.
QUELLE     datei:PFAD     fertige Vorhersagedatei, je Zeile {"id": …, "roh": "<Ausgabe>"} (Feld per
                          --vorhersage-feld, sonst roh|ausgabe|output), Latenz optional aus "sek" oder "ms"
           befehl:KOMMANDO je Fall ein Aufruf ohne Shell (shlex), Eingabe auf stdin, Ausgabe = stdout
           http:URL[#MODELL] OpenAI-kompatibler Endpunkt; URL bis /v1 (…/chat/completions wird angehängt)
                          oder vollständig; Systemtext per --system DATEI; Token per Umgebung MESSGERAET_TOKEN
Bewertung  Erwartung ist ein Objekt -> erstes JSON-Objekt der Ausgabe wird Feld für Feld verglichen
           (Typ streng: true ist nicht 1). --schema streng (Standard): Schlüssel müssen genau die der
           Erwartung sein, sonst Schemafehler; locker: fehlende Felder
           zählen nur im Feld falsch. Erwartung ist kein Objekt -> Zeichenkette: Ausgabe.strip() == Erwartung.strip(),
           sonst erster JSON-Wert der Ausgabe gegen die Erwartung.
Latenz     Median und p95 (Rang-Methode: Wert an Stelle ceil(0,95·n)) über Fälle mit Antwort;
           Zeitüberschreitungen zählen nicht in die Latenz, sondern als eigene Zahl und als falsch.
           Zeitlimit gilt je Fall als Gesamtzeit (auch bei tröpfchenweiser HTTP-Antwort). Achtung bei
           Servern mit nur einem Rechenfaden (mlx_lm.server, llama-server -np 1): ein abgebrochener Fall
           rechnet dort weiter. Nach jeder http-Zeitüberschreitung schickt das Gerät deshalb kurze Proben
           (max_tokens 1, nicht gezählt), bis der Server wieder antwortet (Deckel 5 × Zeitlimit); antwortet
           er bis dahin nicht, werden die übrigen Fälle nicht gesendet und zählen als „blockiert“ (Exit 6).
           Der Deckel gilt je Zeitüberschreitung, nicht für den ganzen Lauf.
           Jede Zeitüberschreitung meldet eine WARNUNG auf stderr.
Größe      --groesse-vorher/--groesse-nachher PFAD (mehrfach erlaubt, wird summiert): Datei oder Ordner,
           jede Datei einmal. Fürs Handy zählt Basis + Adapter oder die gemergte Datei, nie der Adapter allein.

Exit: 0 ok · 2 Testmenge leer · 3 Datei kaputt (JSON, fehlende Felder, doppelte/fremde ids)
      4 eine Quelle lieferte keine einzige Antwort (Tabelle wird trotzdem ausgegeben; Text unterscheidet
        „alle Fälle Zeitüberschreitung“ von „Server nicht erreichbar / Fehler“) · 5 Aufruf falsch
      6 Messung unvollständig: Fälle blockiert (nie gesendet) oder bei http: Fehler vom Server/Transport
        (Absturz, abgebrochene Antwort, 5xx) — Tabelle und Dateien trotzdem; Ergebnis gilt nicht
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import math
import os
import shlex
import signal
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

EINGABE_FELDER = ("eingabe", "satz", "input", "prompt", "text")
ERWARTUNG_FELDER = ("erwartet", "ziel", "expected", "output")
VORHERSAGE_FELDER = ("roh", "ausgabe", "output")


class Abbruch(Exception):
    def __init__(self, code: int, text: str):
        super().__init__(text)
        self.code = code


# ---------------------------------------------------------------- Laden

def lies_jsonl(pfad: Path, was: str) -> list:
    if not pfad.is_file():
        raise Abbruch(5, f"{was} nicht gefunden: {pfad}")
    try:
        roh = pfad.read_text(encoding="utf-8")
    except UnicodeDecodeError as e:
        raise Abbruch(3, f"{was} ist kein UTF-8: {e}") from None
    zeilen = []
    for nr, zeile in enumerate(roh.splitlines(), 1):
        if not zeile.strip():
            continue
        try:
            zeilen.append((nr, json.loads(zeile)))
        except json.JSONDecodeError as e:
            raise Abbruch(3, f"{was} kaputt (Zeile {nr}): {e.msg}") from None
    return zeilen


def waehle_feld(obj: dict, gewuenscht: str | None, kandidaten: tuple) -> str | None:
    if gewuenscht:
        return gewuenscht if gewuenscht in obj else None
    return next((k for k in kandidaten if k in obj), None)


def id_schluessel(wert, was: str, nr: int):
    if isinstance(wert, bool) or not isinstance(wert, (int, str)):
        raise Abbruch(3, f"{was} Zeile {nr}: id muss Zahl oder Text sein, ist {type(wert).__name__}")
    return wert


def lade_test(pfad: Path, eingabe_feld: str | None, erwartung_feld: str | None) -> list[dict]:
    zeilen = lies_jsonl(pfad, "Testmenge")
    if not zeilen:
        raise Abbruch(2, f"Testmenge ist leer: {pfad}")
    faelle, gesehen = [], set()
    for nr, obj in zeilen:
        if not isinstance(obj, dict):
            raise Abbruch(3, f"Testmenge Zeile {nr}: kein Objekt")
        fe = waehle_feld(obj, eingabe_feld, EINGABE_FELDER)
        fz = waehle_feld(obj, erwartung_feld, ERWARTUNG_FELDER)
        if fe is None or fz is None:
            fehlt = "Eingabe" if fe is None else "Erwartung"
            raise Abbruch(3, f"Testmenge Zeile {nr}: Feld für {fehlt} fehlt")
        fid = id_schluessel(obj.get("id", nr), "Testmenge", nr)
        if fid in gesehen:
            raise Abbruch(3, f"Testmenge Zeile {nr}: id doppelt: {fid!r}")
        gesehen.add(fid)
        faelle.append({"id": fid, "eingabe": obj[fe], "erwartet": obj[fz]})
    return faelle


# ---------------------------------------------------------------- Quellen
# Jede Quelle liefert je Fall: {"roh": str|None, "ms": float|None, "status": ok|fehlt|fehler|zeit}

def quelle_datei(pfad: Path, faelle: list[dict], feld: str | None) -> dict:
    zeilen = lies_jsonl(pfad, f"Vorhersagedatei {pfad.name}")
    vorh = {}
    for nr, obj in zeilen:
        if not isinstance(obj, dict) or "id" not in obj:
            raise Abbruch(3, f"Vorhersagedatei {pfad.name} Zeile {nr}: Objekt mit 'id' erwartet")
        fv = waehle_feld(obj, feld, VORHERSAGE_FELDER)
        if fv is None:
            raise Abbruch(3, f"Vorhersagedatei {pfad.name} Zeile {nr}: Feld für Ausgabe fehlt")
        fid = id_schluessel(obj["id"], f"Vorhersagedatei {pfad.name}", nr)
        if fid in vorh:
            raise Abbruch(3, f"Vorhersagedatei {pfad.name} Zeile {nr}: id doppelt: {fid!r}")
        ms = None
        if isinstance(obj.get("ms"), (int, float)) and not isinstance(obj.get("ms"), bool):
            ms = float(obj["ms"])
        elif isinstance(obj.get("sek"), (int, float)) and not isinstance(obj.get("sek"), bool):
            ms = float(obj["sek"]) * 1000
        roh = obj[fv]
        vorh[fid] = {"roh": roh if isinstance(roh, str) else json.dumps(roh, ensure_ascii=False),
                     "ms": ms, "status": "ok"}
    fremd = set(vorh) - {f["id"] for f in faelle}
    if fremd:
        beispiel = sorted(map(str, fremd))[:3]
        raise Abbruch(3, f"Vorhersagedatei {pfad.name}: {len(fremd)} ids nicht in der Testmenge, z. B. {beispiel}")
    return {f["id"]: vorh.get(f["id"], {"roh": None, "ms": None, "status": "fehlt"}) for f in faelle}


def als_text(eingabe) -> str:
    return eingabe if isinstance(eingabe, str) else json.dumps(eingabe, ensure_ascii=False)


def quelle_befehl(kommando: str, faelle: list[dict], zeitlimit: float) -> dict:
    argv = shlex.split(kommando)
    if not argv:
        raise Abbruch(5, "Quelle befehl: leeres Kommando")
    erg = {}
    for f in faelle:
        t0 = time.perf_counter()
        try:
            # eigene Prozessgruppe: bei Zeitüberschreitung werden auch Enkelprozesse beendet
            proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    start_new_session=True)
        except OSError as e:
            raise Abbruch(5, f"Quelle befehl nicht startbar: {e}") from None
        try:
            aus, _ = proc.communicate(als_text(f["eingabe"]).encode("utf-8"), timeout=zeitlimit)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
            erg[f["id"]] = {"roh": None, "ms": None, "status": "zeit"}
            continue
        ms = (time.perf_counter() - t0) * 1000
        if proc.returncode != 0:
            erg[f["id"]] = {"roh": None, "ms": ms, "status": "fehler"}
        else:  # kaputte Bytes werden ersetzt statt die ganze Messung abzubrechen
            erg[f["id"]] = {"roh": aus.decode("utf-8", errors="replace"), "ms": ms, "status": "ok"}
    return erg


def quelle_http(spez: str, faelle: list[dict], zeitlimit: float, system: str | None, max_tokens: int) -> dict:
    url, _, modell = spez.partition("#")
    if not url.startswith(("http://", "https://")):
        raise Abbruch(5, f"Quelle http: URL erwartet, bekam '{url}'")
    if not url.rstrip("/").endswith("/chat/completions"):
        url = url.rstrip("/") + "/chat/completions"
    kopf = {"Content-Type": "application/json"}
    if os.environ.get("MESSGERAET_TOKEN"):
        kopf["Authorization"] = "Bearer " + os.environ["MESSGERAET_TOKEN"]
    def ruhe_abwarten() -> bool:
        """Nach einer Zeitüberschreitung: kurze Proben, bis der Server antwortet (True) oder der Deckel greift."""
        probe = json.dumps({"model": modell or "modell", "messages": [{"role": "user", "content": "ok"}],
                            "temperature": 0, "max_tokens": 1}).encode()
        frist = time.perf_counter() + 5 * zeitlimit
        while time.perf_counter() < frist:
            rest = max(0.1, min(zeitlimit, frist - time.perf_counter()))
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data=probe, headers=kopf, method="POST"),
                                            timeout=rest) as antwort:
                    antwort.read()
                return True
            except (urllib.error.HTTPError, http.client.HTTPException):
                return True  # Server antwortet, wenn auch mit Fehler oder abgebrochen: er ist frei
            except urllib.error.URLError as e:
                if not isinstance(e.reason, TimeoutError):
                    return True  # nicht erreichbar: weiter, die Folgefälle zählen dann als fehler
            except TimeoutError:
                pass
            except OSError:
                return True
        return False

    erg = {}
    blockiert = False
    for f in faelle:
        if blockiert:
            erg[f["id"]] = {"roh": None, "ms": None, "status": "blockiert"}
            continue
        nachrichten = ([{"role": "system", "content": system}] if system else []) + \
                      [{"role": "user", "content": als_text(f["eingabe"])}]
        koerper = json.dumps({"model": modell or "modell", "messages": nachrichten, "temperature": 0,
                              "max_tokens": max_tokens}).encode()
        anfrage = urllib.request.Request(url, data=koerper, headers=kopf, method="POST")
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(anfrage, timeout=zeitlimit) as antwort:
                daten = json.loads(antwort.read().decode("utf-8"))
            ms = (time.perf_counter() - t0) * 1000
            if ms > zeitlimit * 1000:  # urllib begrenzt nur jeden Lesevorgang, nicht den ganzen Fall
                erg[f["id"]] = {"roh": None, "ms": None, "status": "zeit"}
                continue
            roh = daten["choices"][0]["message"]["content"]
            erg[f["id"]] = {"roh": roh if isinstance(roh, str) else None, "ms": ms,
                            "status": "ok" if isinstance(roh, str) else "fehler"}
        except TimeoutError:
            erg[f["id"]] = {"roh": None, "ms": None, "status": "zeit"}
        except urllib.error.URLError as e:
            status = "zeit" if isinstance(e.reason, TimeoutError) else "fehler"
            erg[f["id"]] = {"roh": None, "ms": None, "status": status}
        except (ValueError, KeyError, IndexError, TypeError, OSError, http.client.HTTPException):
            erg[f["id"]] = {"roh": None, "ms": None, "status": "fehler"}
        if erg[f["id"]]["status"] == "zeit" and not ruhe_abwarten():
            blockiert = True
    return erg


def lade_quelle(spez: str, faelle: list[dict], args) -> dict:
    art, sep, rest = spez.partition(":")
    if not sep or not rest:
        raise Abbruch(5, f"Quelle '{spez}': Form datei:PFAD | befehl:KOMMANDO | http:URL[#MODELL]")
    if art == "datei":
        return quelle_datei(Path(rest), faelle, args.vorhersage_feld)
    if art == "befehl":
        return quelle_befehl(rest, faelle, args.zeitlimit)
    if art == "http":
        system = None
        if args.system:
            if not args.system.is_file():
                raise Abbruch(5, f"Systemtext nicht gefunden: {args.system}")
            system = args.system.read_text(encoding="utf-8")
        return quelle_http(rest, faelle, args.zeitlimit, system, args.max_tokens)
    raise Abbruch(5, f"Quelle '{art}' unbekannt (datei | befehl | http)")


# ---------------------------------------------------------------- Bewerten

def gleich(a, b) -> bool:
    """Typstrenger Tiefenvergleich: true != 1, 1 != 1.0."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(gleich(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(gleich(x, y) for x, y in zip(a, b))
    return a == b


def erstes_json(roh: str, nur_objekt: bool):
    """Erster dekodierbarer JSON-Wert ab einer öffnenden Klammer; (True, wert) oder (False, None)."""
    zeichen = "{" if nur_objekt else "{["
    dec = json.JSONDecoder()
    for i, c in enumerate(roh):
        if c in zeichen:
            try:
                return True, dec.raw_decode(roh[i:])[0]
            except json.JSONDecodeError:
                continue
    return False, None


def bewerte(roh, erwartet, schema: str) -> dict:
    """-> {"gueltig": bool, "exakt": bool, "felder": {name: bool}}"""
    felder = list(erwartet) if isinstance(erwartet, dict) else []
    leer = {"gueltig": False, "exakt": False, "felder": {k: False for k in felder}}
    if not isinstance(roh, str):
        return leer
    if isinstance(erwartet, dict):
        ok, obj = erstes_json(roh, nur_objekt=True)
        if not ok or not isinstance(obj, dict):
            return leer
        if schema == "streng" and set(obj) != set(erwartet):
            return leer
        treffer = {k: k in obj and gleich(obj[k], erwartet[k]) for k in felder}
        return {"gueltig": True, "exakt": gleich(obj, erwartet), "felder": treffer}
    if isinstance(erwartet, str):
        return {"gueltig": True, "exakt": roh.strip() == erwartet.strip(), "felder": {}}
    ok, wert = erstes_json(roh, nur_objekt=False)
    if not ok:
        try:
            wert, ok = json.loads(roh), True
        except json.JSONDecodeError:
            return leer
    return {"gueltig": True, "exakt": gleich(wert, erwartet), "felder": {}}


def p95(werte: list[float]) -> float:
    s = sorted(werte)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def groesse(pfade: list[Path] | None) -> dict | None:
    if not pfade:
        return None
    summe, dateien, gesehen = 0, 0, set()
    for pfad in pfade:
        if not pfad.exists():
            raise Abbruch(5, f"Modellpfad nicht gefunden: {pfad}")
        if pfad.is_file():
            st = pfad.stat()
            if (st.st_dev, st.st_ino) not in gesehen:
                gesehen.add((st.st_dev, st.st_ino))
                summe += st.st_size
                dateien += 1
            continue
        for wurzel, _, namen in os.walk(pfad):
            for n in namen:
                p = Path(wurzel) / n
                try:
                    st = p.stat()          # folgt Symlinks (Hugging-Face-Cache: Zeiger auf blobs/)
                except OSError:
                    continue
                if (st.st_dev, st.st_ino) in gesehen:
                    continue
                gesehen.add((st.st_dev, st.st_ino))
                summe += st.st_size
                dateien += 1
    return {"pfad": " + ".join(map(str, pfade)), "byte": summe, "mb": round(summe / 1e6, 1), "dateien": dateien}


def auswerten(name: str, spez: str, faelle: list[dict], antworten: dict, schema: str, modellpfad) -> dict:
    n = len(faelle)
    exakt = gueltig = 0
    feld_n: dict[str, int] = {}
    feld_ok: dict[str, int] = {}
    status = {"ok": 0, "fehlt": 0, "fehler": 0, "zeit": 0, "blockiert": 0}
    ms = []
    je_fall = []
    for f in faelle:
        a = antworten[f["id"]]
        status[a["status"]] += 1
        if a["status"] == "ok" and a["ms"] is not None:
            ms.append(a["ms"])
        b = bewerte(a["roh"] if a["status"] == "ok" else None, f["erwartet"], schema)
        exakt += b["exakt"]
        gueltig += b["gueltig"]
        for k, v in b["felder"].items():
            feld_n[k] = feld_n.get(k, 0) + 1
            feld_ok[k] = feld_ok.get(k, 0) + v
        je_fall.append({"id": f["id"], "status": a["status"], "exakt": b["exakt"], "gueltig": b["gueltig"],
                        "ms": None if a["ms"] is None else round(a["ms"], 1), "roh": a["roh"]})
    summe_n, summe_ok = sum(feld_n.values()), sum(feld_ok.values())
    return {
        "name": name, "quelle": spez, "n": n,
        "exakt": exakt, "exakt_pct": round(100 * exakt / n, 1),
        "felder_pct": {k: round(100 * feld_ok[k] / feld_n[k], 1) for k in feld_n},
        "feld_gesamt_pct": round(100 * summe_ok / summe_n, 1) if summe_n else None,
        "ungueltig": n - gueltig, "status": status,
        "latenz_n": len(ms),
        "latenz_median_ms": round(statistics.median(ms), 1) if ms else None,
        "latenz_p95_ms": round(p95(ms), 1) if ms else None,
        "modell": groesse(modellpfad),
        "faelle": je_fall,
    }


# ---------------------------------------------------------------- Ausgabe

def zahl(x, einheit=""):
    return "—" if x is None else f"{x}{einheit}"


def differenz(a, b):
    if a is None or b is None:
        return "—"
    d = round(b - a, 1)
    return f"{d:+}"


def markdown(erg: dict, beispiele: int) -> str:
    seiten = erg["quellen"]
    v = seiten[0]
    w = seiten[1] if len(seiten) > 1 else None
    kopf = f"| Größe | {v['name']} |" + (f" {w['name']} | Δ |" if w else "")
    trenn = "|---|---:|" + ("---:|---:|" if w else "")

    def zeile(titel, a, b, einheit=""):
        z = f"| {titel} | {zahl(a, einheit)} |"
        return z + (f" {zahl(b, einheit)} | {differenz(a, b)} |" if w else "")

    def wert(seite, schluessel):
        return None if seite is None else seite[schluessel]

    felder = list(v["felder_pct"]) + [k for k in (w["felder_pct"] if w else {}) if k not in v["felder_pct"]]
    mb = lambda s: None if s is None or s["modell"] is None else s["modell"]["mb"]  # noqa: E731
    out = [f"# Messung vorher/nachher — {erg['test']['n']} Fälle",
           "",
           f"Testmenge `{erg['test']['pfad']}` (sha256 {erg['test']['sha256'][:12]}), Schema {erg['schema']}, "
           f"Zeitlimit {erg['zeitlimit_s']} s, gemessen {erg['zeitpunkt']}.",
           "", kopf, trenn,
           zeile("exakt %", v["exakt_pct"], wert(w, "exakt_pct")),
           zeile("Feld gesamt %", v["feld_gesamt_pct"], wert(w, "feld_gesamt_pct"))]
    for k in felder:
        out.append(zeile(f"Feld `{k}` %", v["felder_pct"].get(k), None if w is None else w["felder_pct"].get(k)))
    out += [zeile("ungültig (kein passendes JSON / ohne Antwort)", v["ungueltig"], wert(w, "ungueltig")),
            zeile("davon Zeitüberschreitung", v["status"]["zeit"], None if w is None else w["status"]["zeit"]),
            zeile("davon blockiert (nicht gesendet)", v["status"]["blockiert"],
                  None if w is None else w["status"]["blockiert"]),
            zeile("Latenz Median ms", v["latenz_median_ms"], wert(w, "latenz_median_ms")),
            zeile("Latenz p95 ms", v["latenz_p95_ms"], wert(w, "latenz_p95_ms")),
            zeile("Modell MB", mb(v), mb(w))]
    out.append("")
    for s in seiten:
        out.append(f"- **{s['name']}:** `{s['quelle']}` — Status " + ", ".join(f"{k} {n}" for k, n in s['status'].items()) + f", Latenz aus {s['latenz_n']} Fällen"
                   + (f", Modell `{s['modell']['pfad']}` {s['modell']['byte']} Byte in {s['modell']['dateien']} Dateien"
                      if s["modell"] else ""))
    if w and beispiele:
        besser = [(a, b) for a, b in zip(v["faelle"], w["faelle"]) if b["exakt"] and not a["exakt"]]
        schlechter = [(a, b) for a, b in zip(v["faelle"], w["faelle"]) if a["exakt"] and not b["exakt"]]
        out += ["", f"Fälle: nachher besser {len(besser)}, nachher schlechter {len(schlechter)}.", ""]
        if besser:
            out += [f"## Beispiele: nachher richtig, vorher falsch (erste {min(beispiele, len(besser))})", "",
                    "| id | Eingabe | Erwartet | vorher | nachher |", "|---|---|---|---|---|"]
            eingaben = {f["id"]: f for f in erg["_faelle"]}
            for a, b in besser[:beispiele]:
                f = eingaben[a["id"]]
                out.append(f"| {a['id']} | {zelle(f['eingabe'])} | {zelle(f['erwartet'])} | "
                           f"{zelle(a['roh'])} | {zelle(b['roh'])} |")
    return "\n".join(out) + "\n"


def zelle(x, laenge=80) -> str:
    t = "—" if x is None else (x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))
    t = " ".join(t.replace("|", "\\|").split())
    return t if len(t) <= laenge else t[:laenge - 1] + "…"


# ---------------------------------------------------------------- Hauptprogramm

class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"Aufruf falsch: {message}", file=sys.stderr)
        sys.exit(5)


def main(argv: list[str] | None = None) -> int:
    ap = Parser(description="Vorher/Nachher-Messung für kleine Modelle (siehe Kopf der Datei).")
    ap.add_argument("--test", required=True, type=Path)
    ap.add_argument("--vorher", required=True, help="Quelle Basismodell")
    ap.add_argument("--nachher", help="Quelle feingetuntes Modell")
    ap.add_argument("--name-vorher", default="vorher")
    ap.add_argument("--name-nachher", default="nachher")
    ap.add_argument("--groesse-vorher", type=Path, action="append")
    ap.add_argument("--groesse-nachher", type=Path, action="append")
    ap.add_argument("--eingabe-feld")
    ap.add_argument("--erwartung-feld")
    ap.add_argument("--vorhersage-feld")
    ap.add_argument("--schema", choices=("streng", "locker"), default="streng")
    ap.add_argument("--zeitlimit", type=float, default=60.0, help="Sekunden je Fall (befehl, http)")
    ap.add_argument("--system", type=Path, help="Systemtext für http-Quellen")
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--beispiele", type=int, default=5, help="Beispielfälle in der Tabelle (0 = keine)")
    ap.add_argument("--aus", type=Path, help="Ordner für messung.json, messung.md, faelle.jsonl")
    ap.add_argument("--json", action="store_true", help="JSON statt Markdown auf stdout")
    args = ap.parse_args(argv)
    try:
        if args.zeitlimit <= 0:
            raise Abbruch(5, "--zeitlimit muss größer 0 sein")
        if args.nachher and args.name_vorher == args.name_nachher:
            raise Abbruch(5, "--name-vorher und --name-nachher müssen verschieden sein")
        faelle = lade_test(args.test, args.eingabe_feld, args.erwartung_feld)
        seiten = []
        for name, spez, gpfad in ((args.name_vorher, args.vorher, args.groesse_vorher),
                                  (args.name_nachher, args.nachher, args.groesse_nachher)):
            if spez is None:
                continue
            t0 = time.perf_counter()
            antworten = lade_quelle(spez, faelle, args)
            s = auswerten(name, spez, faelle, antworten, args.schema, gpfad)
            s["laufzeit_s"] = round(time.perf_counter() - t0, 2)
            print(f"[messgeraet] {name}: {s['exakt_pct']} % exakt, {s['laufzeit_s']} s", file=sys.stderr)
            if s["status"]["zeit"] or s["status"]["blockiert"] or s["status"]["fehler"]:
                print(f"[messgeraet] WARNUNG {name}: {s['status']['zeit']} Zeitüberschreitung(en), "
                      f"{s['status']['blockiert']} blockiert (nicht gesendet), {s['status']['fehler']} Fehler "
                      f"— Zeitlimit oder Server prüfen", file=sys.stderr)
            seiten.append(s)
    except Abbruch as e:
        print(f"ABBRUCH ({e.code}): {e}", file=sys.stderr)
        return e.code
    erg = {
        "test": {"pfad": str(args.test), "n": len(faelle),
                 "sha256": hashlib.sha256(args.test.read_bytes()).hexdigest()},
        "schema": args.schema, "zeitlimit_s": args.zeitlimit,
        "zeitpunkt": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "quellen": seiten, "_faelle": faelle,
    }
    md = markdown(erg, args.beispiele)
    knapp = {k: v for k, v in erg.items() if k != "_faelle"}
    knapp["quellen"] = [{k: v for k, v in s.items() if k != "faelle"} for s in seiten]
    if args.aus:
        args.aus.mkdir(parents=True, exist_ok=True)
        (args.aus / "messung.json").write_text(json.dumps(knapp, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
        (args.aus / "messung.md").write_text(md, encoding="utf-8")
        with open(args.aus / "faelle.jsonl", "w", encoding="utf-8") as fh:
            for i, f in enumerate(faelle):
                zeile = {"id": f["id"], "erwartet": f["erwartet"]}
                for s in seiten:
                    zeile[s["name"]] = s["faelle"][i]
                fh.write(json.dumps(zeile, ensure_ascii=False) + "\n")
    print(json.dumps(knapp, ensure_ascii=False, indent=2) if args.json else md, end="" if not args.json else "\n")
    stumm = [s for s in seiten if s["status"]["ok"] == 0]
    if stumm:
        def grund(s):
            st = s["status"]
            if st["zeit"] + st["blockiert"] == s["n"]:
                return (f"{s['name']} (alle Fälle Zeitüberschreitung oder blockiert: Server zu langsam oder belegt, "
                        f"--zeitlimit prüfen)")
            if st["fehler"] == s["n"]:
                return f"{s['name']} (alle Fälle Fehler: Server nicht erreichbar, falscher Port, Pfad oder Modellname?)"
            return f"{s['name']} (gemischt: " + ", ".join(f"{k} {n}" for k, n in st.items() if n) + ")"
        print(f"ABBRUCH (4): Quelle ohne eine einzige Antwort: {'; '.join(grund(s) for s in stumm)} "
              f"— Status steht in der Tabelle", file=sys.stderr)
        return 4
    # bei http: ist ein Fehler nie eine falsche Modellantwort (die ist ok mit falschem Inhalt), sondern Server/Transport
    unvollstaendig = [f"{s['name']} ({s['status']['blockiert']} blockiert, {s['status']['fehler']} Fehler von {s['n']})"
                      for s in seiten if s["status"]["blockiert"]
                      or (s["quelle"].startswith("http:") and s["status"]["fehler"])]
    if unvollstaendig:
        print(f"ABBRUCH (6): Messung unvollständig (Fälle nie gesendet oder Server-Fehler): {'; '.join(unvollstaendig)} "
              f"— Ergebnis gilt nicht, Server prüfen und neu messen", file=sys.stderr)
        return 6
    return 0


if __name__ == "__main__":
    sys.exit(main())
