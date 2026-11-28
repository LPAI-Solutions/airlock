"""Fälle der Baustein-Rot-Tests (aufgerufen von tests/rot_test_baustein_<partner>.sh, nie direkt nötig).

Aufruf: python3 tests/bausteine_faelle.py <partner>   -> je Fall OK/ROT, Ende "N ok / M rot", Exit 1 bei rot.
Läuft nur gegen die lokale Attrappe (127.0.0.1, freier Port); auch der "Echtmodus" zeigt per
<PARTNER>_BASIS auf die Attrappe, damit kein Fall das Netz verlässt. Reihenfolge: erst Fehlerfälle, dann Erfolg.
"""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.bausteine import _basis, attrappe  # noqa: E402

GEHEIM = "GEHEIM-schluessel-9c2e"
ok = rot = 0


def fall(name, bedingung):
    global ok, rot
    try:
        gut = bool(bedingung())
    except Exception as e:  # ein Fall, der unerwartet wirft, ist rot
        gut = False
        name += f" (Ausnahme {type(e).__name__}: {e})"
    if gut:
        ok += 1; print(f"OK   {name}")
    else:
        rot += 1; print(f"ROT: {name}")


def wirft(f, code=None, enthaelt=None, status=None):
    """Prüft, dass f() einen BausteinFehler mit code/status wirft, Meldung enthält `enthaelt`, nie GEHEIM."""
    try:
        f()
    except _basis.BausteinFehler as e:
        text = f"{e} {e!r} {e.meldung}"
        return ((code is None or e.code == code) and (status is None or e.http_status == status)
                and (enthaelt is None or enthaelt in text) and GEHEIM not in text)
    return False


def setze(**werte):
    for k, v in werte.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def aufrufe(z, partner):
    return sum(1 for p, _ in z.aufrufe if p == partner)


def echt_ohne_schluessel(z, url, partner, namen, aufruf):
    """Echtmodus, Schlüssel leer, Basis zeigt auf die Attrappe: Meldung nennt Variablen, kein Aufruf."""
    vorher = aufrufe(z, partner)
    setze(**{f"{partner.upper()}_MODUS": "echt", f"{partner.upper()}_BASIS": f"{url}/{partner}"},
          **{n: "" for n in namen})
    try:
        e = _fange(aufruf)
        text = f"{e} {e.meldung}"
        return (e.code == "schluessel-fehlt" and all(n in text for n in namen) and _basis.FUNDSTELLE in text
                and aufrufe(z, partner) == vorher)
    finally:
        setze(**{f"{partner.upper()}_MODUS": "attrappe"})


def echt_mit_falschem(partner, namen, aufruf, code, status):
    """Echtmodus mit (für die Attrappe falschem) Schlüssel: dokumentierter Fehler, Schlüssel nie im Text."""
    setze(**{f"{partner.upper()}_MODUS": "echt"}, **{n: GEHEIM for n in namen})
    try:
        return wirft(aufruf, code=code, status=status)
    finally:
        setze(**{f"{partner.upper()}_MODUS": "attrappe"}, **{n: None for n in namen})


def _klartext(wert):
    """Kopfwert plus dekodierter Basic-Teil (dort steht der Schlüssel base64-kodiert)."""
    if wert.startswith("Basic "):
        try:
            return wert + " " + base64.b64decode(wert[6:]).decode("utf-8", "replace")
        except Exception:
            return wert
    return wert


def attrappe_mit_echtem(z, partner, namen, aufruf, **mehr):
    """R1 Fund 1: Attrappenmodus, echte Schlüssel GEHEIM gesetzt -> Aufruf gelingt, GEHEIM erreicht die Attrappe nie
    (R2 Fund 1: gesucht in Pfad samt Query, jeder Kopfzeile und Body). R1 Fund 2: mit `mehr` (z. B. Proxy) derselbe Fall."""
    vorher = len(z.gesehen)
    setze(**{f"{partner.upper()}_MODUS": "attrappe"}, **{n: GEHEIM for n in namen}, **mehr)
    try:
        aufruf()
        neu = [w for p, _, w in z.gesehen[vorher:] if p == partner]
        return bool(neu) and not any(GEHEIM in _klartext(w) for w in neu)
    finally:
        setze(**{n: None for n in namen}, **{k: None for k in mehr})


def mit_proxy(z, partner, namen, aufruf):
    tot = "http://127.0.0.1:9"   # toter lokaler Port: wer den Proxy nimmt, scheitert
    return attrappe_mit_echtem(z, partner, namen, aufruf, http_proxy=tot, HTTP_PROXY=tot, no_proxy="", NO_PROXY="")


def zwei_faelle(z, partner, namen, aufruf):
    fall("Attrappenmodus mit echtem Schlüssel: gelingt, Schlüssel erreicht die Attrappe nicht",
         lambda: attrappe_mit_echtem(z, partner, namen, aufruf))
    fall("Attrappenmodus mit Proxy der Umgebung: gelingt (Proxy umgangen)",
         lambda: mit_proxy(z, partner, namen, aufruf))


def vonage(z, url):
    from app.bausteine import vonage as v
    n = v.NAMEN
    fall("echt ohne Schlüssel: klare Meldung, kein Netzaufruf",
         lambda: echt_ohne_schluessel(z, url, "vonage", n, lambda: v.starte("4915100000001")))
    fall("echt mit falschem Schlüssel: 401 unauthorized, Schlüssel nicht im Text",
         lambda: echt_mit_falschem("vonage", n, lambda: v.starte("4915100000001"), "unauthorized", 401))
    setze(VONAGE_MODUS="kaputt")
    fall("Modus unbekannt: Fehler 'modus'", lambda: wirft(lambda: v.starte("4915100000001"), code="modus"))
    setze(VONAGE_MODUS="attrappe")
    fall("Nummer ungültig: 422 invalid-params", lambda: wirft(lambda: v.starte("abc"), "invalid-params", status=422))
    fall("Ratenlimit: 429 mit Nachfrist", lambda: (lambda e: e.code == "rate-limit" and e.nachfrist_s == 1.0)(
        _fange(lambda: v.starte("49000000429"))))
    rid = v.starte("4915100000002")
    fall("zweiter Start an dieselbe Nummer: 409 concurrent",
         lambda: wirft(lambda: v.starte("4915100000002"), "concurrent", status=409))
    fall("falscher Code: 400 invalid-code", lambda: wirft(lambda: v.pruefe(rid, "0000"), "invalid-code", status=400))
    fall("zweiter falscher Code: weiter invalid-code", lambda: wirft(lambda: v.pruefe(rid, "0001"), "invalid-code"))
    fall("dritter falscher Code: 410 expired", lambda: wirft(lambda: v.pruefe(rid, "0002"), "expired", status=410))
    fall("nach expired: request-not-found", lambda: wirft(lambda: v.pruefe(rid, "1234"), "request-not-found"))
    rid2 = v.starte("4915100000003")
    v.abbrechen(rid2)
    fall("abbrechen, dann prüfen: request-not-found", lambda: wirft(lambda: v.pruefe(rid2, "1234"), "request-not-found"))
    rid3 = v.starte("4915100000004")
    fall("richtiger Code: completed -> True", lambda: v.pruefe(rid3, "1234") is True)
    fall("Code zweimal einlösen: request-not-found", lambda: wirft(lambda: v.pruefe(rid3, "1234"), "request-not-found"))
    rid4 = v.starte("4915100000005")
    fall("type vor Status: HTTP 400 mit type #expired -> expired",
         lambda: wirft(lambda: v.pruefe(rid4, "0410"), "expired", status=400))
    fall("Fehler ohne type: Rückfall über den Status, 410 -> expired",
         lambda: wirft(lambda: v.pruefe(v.starte("4915100000006"), "0411"), "expired", status=410))
    zwei_faelle(z, "vonage", n, lambda: v.abbrechen(v.starte(f"49151000001{len(z.aufrufe):02d}")))


def tavily(z, url):
    from app.bausteine import tavily as t
    n = t.NAMEN
    fall("echt ohne Schlüssel: klare Meldung, kein Netzaufruf",
         lambda: echt_ohne_schluessel(z, url, "tavily", n, lambda: t.suche("x")))
    fall("echt mit falschem Schlüssel: 401, Schlüssel nicht im Text",
         lambda: echt_mit_falschem("tavily", n, lambda: t.suche("x"), "401", 401))
    fall("leere Suche: 400", lambda: wirft(lambda: t.suche("  "), "400", status=400))
    fall("Ratenlimit: 429 mit Retry-After 2",
         lambda: (lambda e: e.code == "429" and e.nachfrist_s == 2.0)(_fange(lambda: t.suche("attrappe-429"))))
    fall("Planlimit: 432 mit Doku-Text", lambda: wirft(lambda: t.suche("attrappe-432"), "432", enthaelt="usage limit"))
    fall("max_results keine Zahl: 400 statt Verbindungsabbruch",
         lambda: wirft(lambda: t.suche("x", max_results="viele"), "400", status=400))
    fall("Attrappe: interne Ausnahme wird HTTP 500, kein Abbruch",
         lambda: _basis.rufe("tavily", "POST", f"{url}/tavily/search",
                             {"Authorization": "Bearer" + " attrappe-tavily_api_key",
                              "Content-Type": "application/json"}, "[1]").status == 500)
    setze(TAVILY_MODUS="echt", TAVILY_BASIS=f"{url}/tavily", TAVILY_API_KEY=GEHEIM + "\nX")
    vorher = aufrufe(z, "tavily")
    fall("echt, Schlüssel mit Zeilenumbruch: schluessel-ungueltig, kein Aufruf, Schlüssel nicht im Text",
         lambda: wirft(lambda: t.suche("x"), "schluessel-ungueltig", enthaelt="TAVILY_API_KEY")
         and aufrufe(z, "tavily") == vorher)
    setze(TAVILY_MODUS="attrappe", TAVILY_BASIS=None, TAVILY_API_KEY=None)
    fall("Kopfwert mit Steuerzeichen: BausteinFehler 'anfrage', Wert nicht im Text",
         lambda: wirft(lambda: _basis.rufe("tavily", "GET", f"{url}/tavily/x", {"X-Probe": GEHEIM + "\nY"}),
                       "anfrage"))
    fall("Netzfehler: Meldung nennt Pfad, nie den Host",
         lambda: (lambda e: e.code == "netz" and "/tavily/search" in e.meldung and "127.0.0.1" not in str(e))(
             _fange(lambda: _basis.rufe("tavily", "POST", "http://127.0.0.1:9/tavily/search", None, {}))))
    r = t.suche("Big Berlin Hack", max_results=3, include_answer=True, include_usage=True)
    fall("Erfolg: 3 Treffer, Quellen-URLs, answer gesetzt, usage mit include_usage",
         lambda: len(t.quellen(r)) == 3 and r["answer"] and r["usage"]["credits"] == 1)
    fall("ohne include_usage: kein usage-Feld (Karte [T8])", lambda: "usage" not in t.suche("x"))
    zwei_faelle(z, "tavily", n, lambda: t.suche("x"))


def gradium(z, url):
    from app.bausteine import gradium as g
    n = g.NAMEN
    fall("echt ohne Schlüssel: klare Meldung, kein Netzaufruf",
         lambda: echt_ohne_schluessel(z, url, "gradium", n, lambda: g.sprich("Hallo")))
    fall("echt mit falschem Schlüssel: 1008 aus HTTP-500-Klartext, Schlüssel nicht im Text",
         lambda: echt_mit_falschem("gradium", n, lambda: g.guthaben(), "1008", 500))
    lang = "Wort " * 400   # 2.000 Zeichen
    fall("Text über 1.500 Zeichen: 1008 Planlimit", lambda: wirft(lambda: g.sprich(lang), "1008", enthaelt="limit"))
    stuecke = g.teile(lang)
    fall("teile(): Stücke <= 1.500 Zeichen, kein Wort zerteilt, nichts verloren",
         lambda: len(stuecke) == 2 and all(len(s) <= 1500 for s in stuecke)
         and " ".join(stuecke).split() == lang.split())
    fall("Serverfehler: 1011", lambda: wirft(lambda: g.sprich("attrappe-500"), "1011", status=500))
    fall("Streamfehler hinter HTTP 200 (JSON): stream, kein Audio",
         lambda: wirft(lambda: g.sprich("attrappe-stream"), "stream", status=200, enthaelt="stream aborted"))
    fall("leerer Text: 1008", lambda: wirft(lambda: g.sprich(""), "1008"))
    audio = g.sprich("Hallo Welt")
    fall("Erfolg: WAV-Bytes (RIFF/WAVE)", lambda: audio[:4] == b"RIFF" and audio[8:12] == b"WAVE")
    fall("Erfolg auch mit Content-Type application/octet-stream (Kopf nicht belegt)",
         lambda: g.sprich("attrappe-octet")[:4] == b"RIFF")
    fall("HTTP 200 mit leerem Body: antwort, kein Audio",
         lambda: wirft(lambda: g.sprich("attrappe-leer"), "antwort", status=200))
    fall("HTTP 200 mit HTML statt WAV: antwort",
         lambda: wirft(lambda: g.sprich("attrappe-html"), "antwort", status=200))
    fall("HTTP 200 mit HTML bei pcm (Format ohne Kopf): antwort",
         lambda: wirft(lambda: g.sprich("attrappe-html", output_format="pcm"), "antwort", status=200))
    fall("pcm: Bytes ohne Textform gelten als Audio",
         lambda: len(g.sprich("Hallo", output_format="pcm")) > 0)
    fall("Guthaben: remaining_credits ganzzahlig", lambda: isinstance(g.guthaben()["remaining_credits"], int))
    zwei_faelle(z, "gradium", n, lambda: g.sprich("Hallo"))


def aikido(z, url):
    from app.bausteine import aikido as a
    n = a.NAMEN
    fall("echt ohne Schlüssel: klare Meldung, kein Netzaufruf",
         lambda: echt_ohne_schluessel(z, url, "aikido", n, lambda: a.repos()))
    fall("echt mit falschen Zugangsdaten: 400 invalid_request, Secret nicht im Text",
         lambda: echt_mit_falschem("aikido", n, lambda: a.token(), "invalid_request", 400))
    vorher = sum(1 for p, w in z.aufrufe if p == "aikido" and w.endswith("/api/oauth/token"))
    liste = a.repos(); zahlen = a.fund_zahlen(liste[0]["id"])
    token_rufe = sum(1 for p, w in z.aufrufe if p == "aikido" and w.endswith("/api/oauth/token")) - vorher
    fall("Erfolg: Repo-Liste und Fundzahlen", lambda: liste[0]["name"] == "attrappe-repo"
         and zahlen["issue_groups"]["all"] == 10)
    fall("Token wird wiederverwendet: 1 Token-Aufruf für 2 Lesungen", lambda: token_rufe == 1)
    a._TOKEN["bis"] = 0   # Token abgelaufen
    vorher = sum(1 for p, w in z.aufrufe if p == "aikido" and w.endswith("/api/oauth/token"))
    a.repos()
    fall("Token abgelaufen: neuer Token-Aufruf",
         lambda: sum(1 for p, w in z.aufrufe if p == "aikido" and w.endswith("/api/oauth/token")) - vorher == 1)
    a._TOKEN.clear()   # sonst nimmt der Schlüsselfall den gespeicherten Token
    zwei_faelle(z, "aikido", n, lambda: (a._TOKEN.clear(), a.repos()))
    fall("README-Zeile vorher/nachher",
         lambda: a.readme_zeile(zahlen, {"issue_groups": {"critical": 0, "high": 0, "medium": 1, "low": 4}},
                                "2026-11-29").endswith("1/2/3/4 | 0/0/1/4 | 2026-11-29"))


def clickhouse(z, url):
    from app.bausteine import clickhouse as c
    n = c.NAMEN
    fall("echt ohne Host/Passwort: klare Meldung, kein Netzaufruf",
         lambda: echt_ohne_schluessel(z, url, "clickhouse", n, lambda: c.abfrage("SELECT 1")))
    fall("echt mit falschem Passwort: 516 (HTTP 403), Passwort nicht im Text",
         lambda: echt_mit_falschem("clickhouse", n, lambda: c.abfrage("SELECT 1"), "516", 403))
    fall("Syntaxfehler: 62", lambda: wirft(lambda: c.abfrage("SELEC 1"), "62", status=500))
    fall("unbekannte Tabelle: 60", lambda: wirft(lambda: c.abfrage("SELECT * FROM fehlt"), "60"))
    r = c.abfrage("SELECT 1")
    fall("Erfolg: FORMAT JSON angehängt, rows 1", lambda: r["rows"] == 1 and r["data"] == [{"1": 1}])
    fall("INSERT: None ohne Fehler", lambda: c.abfrage("INSERT INTO t VALUES (1)") is None)
    fall("HTTP 200 mit Klartext trotz FORMAT JSON: antwort",
         lambda: wirft(lambda: c.abfrage("SELECT 'attrappe-klartext'"), "antwort", status=200))
    for sql in ("WITH 1 AS x SELECT x", "-- Kommentar\nSELECT 1", "/* k */ SELECT 1", "DESCRIBE TABLE t",
                "SELECT 1 -- Schluss", "SELECT 1; -- Ende", "(SELECT 1)"):
        fall(f"Lesen {sql.splitlines()[0][:14]!r}: FORMAT JSON angehängt, Daten zurück",
             lambda sql=sql: (c.abfrage(sql) or {}).get("rows") == 1)
    def gesendet():
        return [w for p, art, w in z.gesehen if p == "clickhouse" and art == "body"][-1]
    for sql in ("SELECT 1; /* ende */", "SELECT 1;\n-- a\n-- b", "SELECT 1 FORMAT JSON; -- k", "SELECT '--' FORMAT JSON",
                "SELECT(1)", "(\n-- c\nSELECT 1)"):
        fall(f"R3 {sql!r}: eine Anweisung, ein FORMAT, Daten zurück",
             lambda sql=sql: (c.abfrage(sql) or {}).get("rows") == 1 and gesendet().upper().count("FORMAT") == 1)
    fall("String 'a;--b' am Ende wird unverändert gesendet (R3 Fund 2)",
         lambda: (c.abfrage("SELECT * FROM t WHERE n = 'a;--b'") or {}).get("rows") == 1
         and gesendet().startswith("SELECT * FROM t WHERE n = 'a;--b'"))
    fall("FORMAT CSV vor Schlusskommentar: kein zweites FORMAT, Fehler antwort (kein JSON)",
         lambda: wirft(lambda: c.abfrage("SELECT 1 FORMAT CSV -- k"), "antwort")
         and gesendet().upper().count("FORMAT") == 1)
    fall("zwei Anweisungen: 62 aus der Attrappe", lambda: wirft(lambda: c.abfrage("SELECT 1; SELECT 2"), "62", status=500))
    fall("Host mit https:// und Port: eine saubere URL",
         lambda: c.url("https://abc.eu.clickhouse.cloud:8443") == "https://abc.eu.clickhouse.cloud:8443"
         == c.url(" abc.eu.clickhouse.cloud:8443/ ") == c.url("abc.eu.clickhouse.cloud"))
    setze(CLICKHOUSE_USER="leser")
    vorher = len(z.ch_nutzer)
    fall("CLICKHOUSE_USER=leser gilt auch in der Attrappe",
         lambda: c.abfrage("SELECT 1")["rows"] == 1 and z.ch_nutzer[vorher:] == ["leser"])
    setze(CLICKHOUSE_USER=None)
    fall("ohne CLICKHOUSE_USER: Nutzer default",
         lambda: c.abfrage("SELECT 1") and z.ch_nutzer[-1] == "default")
    zwei_faelle(z, "clickhouse", n, lambda: c.abfrage("SELECT 1"))


def _fange(f):
    try:
        f()
    except _basis.BausteinFehler as e:
        return e
    return _basis.BausteinFehler("-", "kein-fehler", "kein Fehler geworfen")


FAELLE = {"vonage": vonage, "tavily": tavily, "gradium": gradium, "aikido": aikido, "clickhouse": clickhouse}

if __name__ == "__main__":
    partner = sys.argv[1] if len(sys.argv) > 1 else ""
    if partner not in FAELLE:
        print(f"Aufruf: {sys.argv[0]} {'|'.join(FAELLE)}"); sys.exit(5)
    for name in list(os.environ):   # Umgebung des Aufrufers nie benutzen
        if name.startswith(partner.upper()) or name.startswith("BBH_"):
            del os.environ[name]
    with attrappe.laeuft() as (url, zustand):
        setze(BBH_ATTRAPPE_URL=url, BBH_MODUS="attrappe")
        FAELLE[partner](zustand, url)
        fremd = [w for p, w in zustand.aufrufe if p != partner]
        fall("keine Aufrufe an fremde Partner", lambda: not fremd)
    print(f"{ok} ok / {rot} rot")
    sys.exit(1 if rot or not ok else 0)
