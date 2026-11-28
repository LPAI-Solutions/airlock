# PRUEFLING: tests/readme_pruefen.py
"""Rot-Test Pruefbericht 4 Fund 25: die README-Pruefung meldete "0 Funde" fuer ein README, das nur noch
aus der Disclosure bestand. Sie muss die Pflichtabschnitte zaehlen; fehlende sind Funde."""
from __future__ import annotations

import importlib.util
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
README = WURZEL / "README.md"
_spec = importlib.util.spec_from_file_location("readme_pruefen", WURZEL / "tests" / "readme_pruefen.py")
rp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rp)

CREDITS = "Voice: Malika, synthesised with Gradium"


def _schreibe(ordner: Path, text: str) -> Path:
    p = ordner / "README.md"
    p.write_text(text, encoding="utf-8")
    return p


def test_nur_disclosure_meldet_fehlende_abschnitte(tmp_path):
    zeilen = README.read_text(encoding="utf-8").splitlines()
    start = zeilen.index("## 8. Disclosure")
    ende = zeilen.index("## Team")
    funde = rp.pruefe(_schreibe(tmp_path, "\n".join(zeilen[start:ende]) + "\n"))
    fehlend = [f for f in funde if "Pflichtabschnitt fehlt" in f]
    assert any("## 1. What it is" in f for f in fehlend), funde
    assert any("## 9. Credits" in f for f in fehlend), funde
    assert any("## Team" in f for f in fehlend), funde
    assert len(fehlend) == 9, funde          # alle ausser "## 8. Disclosure"


def test_ohne_credits_zeile_ein_fund(tmp_path):
    text = README.read_text(encoding="utf-8")
    assert CREDITS in text
    voll = rp.pruefe(_schreibe(tmp_path, text))
    ohne = rp.pruefe(_schreibe(tmp_path, text.replace(CREDITS + "\n", "")))
    neu = [f for f in ohne if f not in voll]
    assert len(neu) == 1 and CREDITS in neu[0], neu


def test_abschnitt_im_code_block_zaehlt_nicht(tmp_path):
    text = README.read_text(encoding="utf-8").replace("## 6. Known limits\n", "```\n## 6. Known limits\n```\n")
    funde = rp.pruefe(_schreibe(tmp_path, text))
    assert any("Pflichtabschnitt fehlt: ## 6. Known limits" in f for f in funde), funde


def test_heutiges_readme_null_funde():
    assert rp.pruefe(README) == []
