"""Gemeinsamer Unterbau der Partner-Bausteine (nur Standardbibliothek).

Schalter (Umgebung, gesetzte Umgebung gewinnt über .env):
  BBH_MODUS=attrappe|echt        für alle Partner (Standard: attrappe — nichts verlässt die Box)
  <PARTNER>_MODUS=attrappe|echt  je Partner, gewinnt über BBH_MODUS (z. B. VONAGE_MODUS=echt)
  BBH_ATTRAPPE_URL               Adresse der lokalen Attrappe (Standard http://127.0.0.1:8799)
  <PARTNER>_BASIS                echte Basis-URL überschreiben (nur Echtmodus)

Regeln: (1) Echtmodus ohne Schlüssel -> SchluesselFehlt VOR jedem Netzaufruf, Meldung nennt Variable
und Fundstelle. (2) Im Attrappenmodus wird kein echter Schlüssel gelesen, gesendet wird ein fester
Attrappen-Schlüssel. (3) Kein Schlüssel in Ausnahme, Log oder repr.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import urllib.parse
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from ..konfig import WURZEL, lade_env_datei

# .env lesen (nie ausführen; gesetzte Umgebung gewinnt), auch wenn ein Baustein ohne die App läuft.
lade_env_datei(Path(os.environ.get("ENV_DATEI", WURZEL / ".env")))

ATTRAPPE_STANDARD = "http://127.0.0.1:8799"
MODI = ("attrappe", "echt")
FUNDSTELLE = "docs/konten-und-schluessel.md"


class BausteinFehler(Exception):
    """Fehler eines Partner-Aufrufs. `code` ist der dokumentierte Fehlercode des Partners
    (z. B. 'invalid-code', '401', '432') oder ein eigener ('netz', 'modus', 'antwort')."""

    def __init__(self, partner: str, code: str, meldung: str, http_status: int | None = None,
                 nachfrist_s: float | None = None):
        self.partner, self.code, self.meldung = partner, code, meldung
        self.http_status, self.nachfrist_s = http_status, nachfrist_s
        super().__init__(f"{partner}: {meldung} (code={code}, http={http_status})")


class SchluesselFehlt(BausteinFehler):
    def __init__(self, partner: str, namen: list[str]):
        super().__init__(partner, "schluessel-fehlt",
                         f"Echtmodus braucht {', '.join(namen)} — leer oder nicht gesetzt. "
                         f"Eintragen in .env (Vorlage .env.beispiel), woher: {FUNDSTELLE}; "
                         f"ohne Schlüssel: {partner.upper()}_MODUS=attrappe. Kein Netzaufruf erfolgt.")
        self.namen = namen


@dataclass
class Antwort:
    status: int
    kopf: dict[str, str]
    roh: bytes = field(repr=False)

    def json(self):
        try:
            return json.loads(self.roh.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None


def modus(partner: str) -> str:
    wert = (os.environ.get(f"{partner.upper()}_MODUS") or os.environ.get("BBH_MODUS") or "attrappe").strip().lower()
    if wert not in MODI:
        raise BausteinFehler(partner, "modus", f"Modus '{wert}' unbekannt, erlaubt: {', '.join(MODI)}")
    return wert


def schluessel(partner: str, namen: list[str]) -> dict[str, str]:
    """Liefert die Schlüssel des Partners. Attrappe: feste Werte, echte bleiben ungelesen."""
    if modus(partner) == "attrappe":
        return {n: ("attrappe" if n.endswith("_HOST") else f"attrappe-{n.lower()}") for n in namen}
    werte = {n: os.environ.get(n, "").strip() for n in namen}
    fehlend = [n for n, w in werte.items() if not w]
    if fehlend:
        raise SchluesselFehlt(partner, fehlend)
    kaputt = [n for n, w in werte.items() if re.search(r"[\x00-\x1f\x7f]", w)]
    if kaputt:   # Steuerzeichen (z. B. Zeilenumbruch) -> http.client würde den Wert in seiner Meldung zitieren
        raise BausteinFehler(partner, "schluessel-ungueltig",
                             f"{', '.join(kaputt)} enthält Steuerzeichen (Zeilenumbruch?) — Wert neu eintragen.")
    return werte


def basis(partner: str, echt: str) -> str:
    if modus(partner) == "attrappe":
        return os.environ.get("BBH_ATTRAPPE_URL", ATTRAPPE_STANDARD).rstrip("/") + "/" + partner
    return os.environ.get(f"{partner.upper()}_BASIS", echt).rstrip("/")


def rufe(partner: str, methode: str, url: str, kopf: dict[str, str] | None = None,
         body: bytes | dict | str | None = None, zeitdeckel_s: float = 20.0) -> Antwort:
    """HTTP-Aufruf; liefert jede Antwort (auch 4xx/5xx) als Antwort, nur Netzfehler werfen."""
    kopf = dict(kopf or {})
    if isinstance(body, dict):
        body = json.dumps(body).encode("utf-8")
        kopf.setdefault("Content-Type", "application/json")
    elif isinstance(body, str):
        body = body.encode("utf-8")
    anfrage = urllib.request.Request(url, data=body, method=methode, headers=kopf)
    # Attrappe: Proxy der Umgebung umgehen (sonst landet 127.0.0.1 beim Proxy).
    handler = [urllib.request.ProxyHandler({})] if modus(partner) == "attrappe" else []
    oeffner = urllib.request.build_opener(*handler)
    try:
        with oeffner.open(anfrage, timeout=zeitdeckel_s) as r:
            return Antwort(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        return Antwort(e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, e.read() or b"")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        grund = getattr(e, "reason", e)
        pfad = urllib.parse.urlsplit(url).path or "/"   # Host nicht in die Meldung (Konfig-Wert)
        raise BausteinFehler(partner, "netz", f"Netzaufruf gescheitert ({methode} {pfad}): {grund}") from None
    except (ValueError, http.client.HTTPException) as e:   # Meldung kann Kopfwerte zitieren -> nie weiterreichen
        raise BausteinFehler(partner, "anfrage", f"Anfrage nicht sendbar ({type(e).__name__}, Kopfzeilen nicht ausgegeben)") from None


def nachfrist(antwort: Antwort) -> float | None:
    try:
        return float(antwort.kopf.get("retry-after", ""))
    except ValueError:
        return None
