"""Aikido Security REST — Token holen, Repos lesen, Fundzahlen für den Vorher/Nachher-Beleg im README.

Doku: https://apidocs.aikido.dev/reference/getaccesstoken.md, listcoderepos.md, getissuecounts.md
(abgerufen 2026-11-26). Token: POST /api/oauth/token, Basic client_id:client_secret, Body
grant_type=client_credentials (Formular), falsche Zugangsdaten = HTTP 400 invalid_request.
Für den Side-Preis reicht der Repo-Scan in der Oberfläche; die API ist Zugabe (ob im Gratisplan: unbelegt).
"""
from __future__ import annotations

import base64
import time

from . import _basis

PARTNER = "aikido"
NAMEN = ["AIKIDO_CLIENT_ID", "AIKIDO_CLIENT_SECRET"]
ECHT = "https://app.aikido.dev"   # eine Doku-Seite nennt app.aikido.io -> AIKIDO_BASIS
_TOKEN: dict[str, object] = {}


def _fehler(a: _basis.Antwort, was: str) -> _basis.BausteinFehler:
    daten = a.json() if isinstance(a.json(), dict) else {}
    code = str(daten.get("error") or a.status)
    hinweis = {"invalid_request": "Client-ID oder Secret falsch (AIKIDO_CLIENT_ID / AIKIDO_CLIENT_SECRET)",
               "invalid_client": "Client unbekannt", "unsupported_grant_type": "grant_type falsch"}.get(code, "")
    return _basis.BausteinFehler(PARTNER, code, f"Aikido {was}: HTTP {a.status} {hinweis}".strip(), a.status)


def token() -> str:
    """Zugangstoken (gültig expires_in Sekunden, wird bis 60 s vor Ablauf wiederverwendet). Nie ausgeben."""
    s = _basis.schluessel(PARTNER, NAMEN)
    schluessel_id = (_basis.modus(PARTNER), s["AIKIDO_CLIENT_ID"])
    if _TOKEN.get("fuer") == schluessel_id and float(_TOKEN.get("bis", 0)) > time.time() + 60:
        return str(_TOKEN["wert"])
    roh = f"{s['AIKIDO_CLIENT_ID']}:{s['AIKIDO_CLIENT_SECRET']}".encode()
    a = _basis.rufe(PARTNER, "POST", _basis.basis(PARTNER, ECHT) + "/api/oauth/token",
                    {"Authorization": "Basic " + base64.b64encode(roh).decode(),
                     "Content-Type": "application/x-www-form-urlencoded"}, b"grant_type=client_credentials")
    daten = a.json()
    if a.status != 200 or not isinstance(daten, dict) or not daten.get("access_token"):
        raise _fehler(a, "Token")
    _TOKEN.update(fuer=schluessel_id, wert=daten["access_token"], bis=time.time() + float(daten.get("expires_in", 0)))
    return daten["access_token"]


def _lies(pfad: str):
    a = _basis.rufe(PARTNER, "GET", _basis.basis(PARTNER, ECHT) + "/api/public/v1" + pfad,
                    {"Authorization": f"Bearer {token()}"})
    if a.status != 200 or a.json() is None:
        raise _fehler(a, pfad)
    return a.json()


def repos() -> list[dict]:
    daten = _lies("/repositories/code?page=0&per_page=20")
    return daten if isinstance(daten, list) else [daten]   # Doku: Liste, Schema zeigt Einzelobjekt


def fund_zahlen(repo_id: int | None = None) -> dict:
    """{'issue_groups': {critical, high, medium, low, all}, 'issues': {...}} — für die README-Tabelle."""
    return _lies("/issues/counts" + (f"?filter_code_repo_id={int(repo_id)}" if repo_id is not None else ""))


def readme_zeile(vorher: dict, nachher: dict, datum: str) -> str:
    """Markdown-Zeile Fundart | vorher | nachher | Datum aus zwei fund_zahlen()-Antworten (issue_groups)."""
    v, n = vorher["issue_groups"], nachher["issue_groups"]
    return " | ".join(["Aikido-Funde (krit/hoch/mittel/niedrig)",
                       "/".join(str(v[k]) for k in ("critical", "high", "medium", "low")),
                       "/".join(str(n[k]) for k in ("critical", "high", "medium", "low")), datum])
