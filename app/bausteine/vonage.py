"""Vonage Verify v2 — Zwei-Faktor-Schritt: starte() schickt den Code, pruefe() prüft ihn.

Doku: https://developer.vonage.com/en/api/verify.v2 (abgerufen 2026-11-26). Anmeldung Basic api_key:api_secret
(synchron erlaubt; für Callbacks JWT). Fehlercodes laut api-errors/verify.v2: invalid-code, expired,
request-not-found, concurrent, no-code. Die Zuordnung zum HTTP-Status ist dort nicht belegt -> Rückfall über
den Status (Vonage-Blog). Attrappe: richtiger Code 1234, zweiter Start an dieselbe Nummer = concurrent.
"""
from __future__ import annotations

import base64

from . import _basis

PARTNER = "vonage"
NAMEN = ["VONAGE_API_KEY", "VONAGE_API_SECRET"]
ECHT = "https://api.nexmo.com"
CODES = ("invalid-code", "expired", "request-not-found", "concurrent", "no-code")
STATUS_CODE = {400: "invalid-code", 401: "unauthorized", 402: "kein-guthaben", 404: "request-not-found",
               409: "concurrent", 410: "expired", 422: "invalid-params", 429: "rate-limit"}
MELDUNG = {"invalid-code": "Code falsch — bitte erneut eingeben.",
           "expired": "Zu viele falsche Codes oder abgelaufen — bitte neu anfordern.",
           "request-not-found": "Prüfung unbekannt oder schon abgeschlossen — bitte neu anfordern.",
           "concurrent": "Für diese Nummer läuft schon eine Prüfung — bitte den Code von vorhin eingeben.",
           "unauthorized": "Vonage-Zugangsdaten falsch (VONAGE_API_KEY / VONAGE_API_SECRET).",
           "kein-guthaben": "Vonage-Guthaben leer.",
           "invalid-params": "Nummer oder Absender ungültig (Nummer in E.164 ohne +, z. B. 4915…).",
           "rate-limit": "Zu viele Anfragen — kurz warten."}


def _kopf() -> dict[str, str]:
    s = _basis.schluessel(PARTNER, NAMEN)
    roh = f"{s['VONAGE_API_KEY']}:{s['VONAGE_API_SECRET']}".encode()
    return {"Authorization": "Basic " + base64.b64encode(roh).decode()}


def _fehler(a: _basis.Antwort) -> _basis.BausteinFehler:
    daten = a.json() if isinstance(a.json(), dict) else {}
    typ = str(daten.get("type", "")).rstrip("/").rsplit("#", 1)[-1].rsplit("/", 1)[-1]
    code = typ if typ in CODES else STATUS_CODE.get(a.status, str(a.status))
    text = MELDUNG.get(code, f"Vonage meldet HTTP {a.status}: {daten.get('detail') or daten.get('title') or ''}".strip())
    return _basis.BausteinFehler(PARTNER, code, text, a.status, _basis.nachfrist(a))


def starte(nummer: str, brand: str = "BBH Demo", kanal: str = "sms") -> str:
    """Schickt den Code an `nummer` (E.164 ohne +). Liefert die request_id."""
    kopf = _kopf()
    a = _basis.rufe(PARTNER, "POST", _basis.basis(PARTNER, ECHT) + "/v2/verify", kopf,
                    {"brand": brand, "workflow": [{"channel": kanal, "to": nummer}]})
    if a.status != 202:
        raise _fehler(a)
    rid = (a.json() or {}).get("request_id")
    if not rid:
        raise _basis.BausteinFehler(PARTNER, "antwort", "Antwort ohne request_id", a.status)
    return rid


def pruefe(request_id: str, code: str) -> bool:
    """True, wenn der Code stimmt; sonst BausteinFehler mit Vonage-Code (invalid-code, expired …)."""
    kopf = _kopf()
    a = _basis.rufe(PARTNER, "POST", _basis.basis(PARTNER, ECHT) + f"/v2/verify/{request_id}", kopf, {"code": code})
    if a.status == 200 and (a.json() or {}).get("status") == "completed":
        return True
    raise _fehler(a)


def abbrechen(request_id: str) -> None:
    """Bricht die Prüfung ab (echt erst 30 s nach dem Start möglich, Doku)."""
    kopf = _kopf()
    a = _basis.rufe(PARTNER, "DELETE", _basis.basis(PARTNER, ECHT) + f"/v2/verify/{request_id}", kopf)
    if a.status != 204:
        raise _fehler(a)
