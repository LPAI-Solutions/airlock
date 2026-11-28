"""Tavily Search — Websuche mit Quellen-URLs.

Doku: https://docs.tavily.com/documentation/api-reference/endpoint/search (abgerufen 2026-11-26).
Anmeldung Bearer. Fehler-Hülle {"detail": {"error": "…"}}; 401, 400, 429 (Retry-After), 432 Planlimit,
433 Pay-as-you-go-Limit, 500. Ein Aufruf kostet 1 Credit (basic) bzw. 2 (advanced).
"""
from __future__ import annotations

from . import _basis

PARTNER = "tavily"
NAMEN = ["TAVILY_API_KEY"]
ECHT = "https://api.tavily.com"
MELDUNG = {400: "Suchanfrage ungültig.", 401: "Tavily-Schlüssel fehlt oder ist ungültig (TAVILY_API_KEY).",
           429: "Zu viele Anfragen — Retry-After abwarten.", 432: "Tavily-Planlimit erreicht (Credits leer).",
           433: "Pay-as-you-go-Limit erreicht.", 500: "Tavily-Serverfehler."}


def suche(frage: str, max_results: int = 5, **weitere) -> dict:
    """Liefert die Tavily-Antwort (query, answer, results[...], usage …). Weitere Felder laut Doku,
    z. B. search_depth='basic', include_answer=True, include_domains=[...]."""
    s = _basis.schluessel(PARTNER, NAMEN)
    a = _basis.rufe(PARTNER, "POST", _basis.basis(PARTNER, ECHT) + "/search",
                    {"Authorization": f"Bearer {s['TAVILY_API_KEY']}"},
                    {"query": frage, "max_results": max_results, **weitere})
    daten = a.json()
    if a.status == 200 and isinstance(daten, dict) and isinstance(daten.get("results"), list):
        return daten
    detail = ((daten or {}).get("detail") or {}) if isinstance(daten, dict) else {}
    text = MELDUNG.get(a.status, f"Tavily meldet HTTP {a.status}")
    if isinstance(detail, dict) and detail.get("error"):
        text += f" ({detail['error']})"
    code = str(a.status) if a.status != 200 else "antwort"
    raise _basis.BausteinFehler(PARTNER, code, text, a.status, _basis.nachfrist(a))


def quellen(antwort: dict) -> list[str]:
    """URLs der Treffer, in Reihenfolge — für die Quellenzeile der Oberfläche."""
    return [t["url"] for t in antwort.get("results", []) if t.get("url")]
