# PRUEFLING: static/airlock.html, static/kit/kit.js
"""Rot-Test Pruefbericht 4 Fund 26: nach Release zeigte die Seite immer "Released ✓ / sent", auch bei
gesendet:false (Messlatte, kein Schluessel). Nur ein Stellen-Test: das Repo hat keinen JS-Lauf, geprueft
wird der Quelltext an den Stellen, die die Anzeige entscheiden."""
from __future__ import annotations

import re
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
SEITE = (WURZEL / "static" / "airlock.html").read_text(encoding="utf-8")
KIT = (WURZEL / "static" / "kit" / "kit.js").read_text(encoding="utf-8")


def _freigabe_block() -> str:
    m = re.search(r'addEventListener\("airlock:freigabe".*?\n\}\);', SEITE, re.S)
    assert m, "Freigabe-Handler nicht gefunden"
    return m.group(0)


def test_seite_setzt_freigegeben_nur_bei_gesendet():
    block = _freigabe_block()
    assert "freigegeben: true" not in block
    assert "freigegeben: a.gesendet === true" in block


def test_stimme_sagt_released_nur_bei_gesendet():
    block = _freigabe_block()
    assert "sprich(true)" not in block
    assert "sprich(a.gesendet === true)" in block


def test_kit_explizites_false_schlaegt_den_klick():
    # Der Klick merkt sich letzteFreigabe; ohne diesen Vorrang zeigte ein Neuzeichnen mit freigegeben:false
    # weiter "Released ✓", weil der Text gleich blieb.
    zeile = next(z for z in KIT.splitlines() if z.strip().startswith("var frei = gibtAus"))
    assert 'd.freigegeben !== false' in zeile, zeile


def test_kit_sagt_ehrlich_nichts_gesendet():
    assert "Release did not go through: nothing was sent." in KIT
