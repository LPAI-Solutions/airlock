"""ClickHouse Cloud über die HTTP-Schnittstelle — SQL schicken, JSON zurück.

Doku: https://clickhouse.com/docs/interfaces/http.md, get-started/setup/cloud.md (abgerufen 2026-11-26).
Port 8443, Basic-Anmeldung (Nutzer `default`), SQL im POST-Body. Fehler: HTTP 500 Klartext "Code: N. DB::Exception: …"
(Auth-Fehler 516 laut Wissensbank mit 403). Achtung: Fehler mitten im Stream können hinter HTTP 200 kommen.
Nicht die Cloud-Konsolen-API (Key ID/Secret) — die braucht man nur für Query Endpoints.
"""
from __future__ import annotations

import base64
import re

from . import _basis

PARTNER = "clickhouse"
NAMEN = ["CLICKHOUSE_HOST", "CLICKHOUSE_PASSWORD"]   # Host z. B. abc123.eu-central-1.aws.clickhouse.cloud
MELDUNG = {"516": "Anmeldung abgelehnt (CLICKHOUSE_USER / CLICKHOUSE_PASSWORD).", "62": "SQL-Syntaxfehler.",
           "60": "Tabelle unbekannt.", "81": "Datenbank unbekannt."}


LESEN = ("SELECT", "SHOW", "WITH", "DESCRIBE", "DESC", "EXPLAIN", "EXISTS")


def ohne_kommentar(sql: str) -> str:
    """Führende Kommentare (-- … und /* … */) entfernen, damit das Kopfwort erkannt wird."""
    while True:
        s = sql.lstrip()
        if s.startswith("--"):
            sql = s.split("\n", 1)[1] if "\n" in s else ""
        elif s.startswith("/*") and "*/" in s:
            sql = s.split("*/", 1)[1]
        else:
            return s


def kopf_wort(sql: str) -> str:
    """Erstes Wort nach führenden Kommentaren und Klammern, im Wechsel (R3 Fund 4: `SELECT(1)`, `(-- c SELECT 1)`)."""
    s = ohne_kommentar(sql)
    while s.startswith("("):
        s = ohne_kommentar(s[1:])
    t = re.match(r"[A-Za-z]+", s)
    return t.group(0).upper() if t else ""


def ohne_schluss(sql: str) -> str:
    """SQL bis zum letzten Zeichen außerhalb von Kommentaren; Strings ('…', "…", `…`) bleiben unangetastet (R3 Fund 2)."""
    i, n, ende = 0, len(sql), 0
    while i < n:
        if sql[i] in "'\"`":
            j = i + 1
            while j < n and sql[j] != sql[i]:
                j += 2 if sql[j] == "\\" else 1
            i = ende = min(j + 1, n)   # '' als Escape: zwei Strings hintereinander, gleiches Ende
        elif sql.startswith("--", i):
            j = sql.find("\n", i)
            i = n if j < 0 else j
        elif sql.startswith("/*", i):
            j = sql.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            if not sql[i].isspace():
                ende = i + 1
            i += 1
    return sql[:ende]


def url(host: str) -> str:
    """Host aus der Konsole darf mit https:// und :8443 eingefügt werden."""
    h = re.sub(r"^[a-z]+://", "", host.strip(), flags=re.I).split("/", 1)[0]
    h = re.sub(r":\d+$", "", h)
    return f"https://{h}:8443"


def abfrage(sql: str, nutzer: str | None = None) -> dict | None:
    """SELECT/SHOW/WITH/DESCRIBE/EXPLAIN/EXISTS -> dict mit meta, data, rows, statistics (FORMAT JSON wird angehängt).
    CREATE/INSERT -> None. Fehler -> BausteinFehler mit ClickHouse-Fehlercode (z. B. '516', '62')."""
    import os
    s = _basis.schluessel(PARTNER, NAMEN)
    nutzer = nutzer or os.environ.get("CLICKHOUSE_USER") or "default"
    lesen = kopf_wort(sql) in LESEN
    if lesen:
        # Schlusskommentare und ein Schluss-; außerhalb von Strings weg, sonst FORMAT doppelt oder zweite Anweisung (R3 Fund 3)
        sql = ohne_schluss(sql)
        if sql.endswith(";"):
            sql = ohne_schluss(sql[:-1])
        if not re.search(r"\bFORMAT\s+\w+$", sql, re.I):
            sql += "\nFORMAT JSON"
    ziel = _basis.basis(PARTNER, url(s["CLICKHOUSE_HOST"])) + "/"
    roh = f"{nutzer}:{s['CLICKHOUSE_PASSWORD']}".encode()
    a = _basis.rufe(PARTNER, "POST", ziel, {"Authorization": "Basic " + base64.b64encode(roh).decode(),
                                          "Content-Type": "text/plain; charset=UTF-8"}, sql)
    if a.status == 200:
        if not lesen:
            return None
        daten = a.json()
        if isinstance(daten, dict) and "data" in daten:
            return daten
        raise _basis.BausteinFehler(PARTNER, "antwort", "HTTP 200 ohne JSON-Daten (Fehler im Stream?)", 200)
    text = a.roh.decode("utf-8", "replace").strip()
    t = re.match(r"Code: (\d+)\.", text)
    code = a.kopf.get("x-clickhouse-exception-code") or (t.group(1) if t else str(a.status))
    raise _basis.BausteinFehler(PARTNER, code, f"{MELDUNG.get(code, 'ClickHouse-Fehler.')} {text[:200]}", a.status)
