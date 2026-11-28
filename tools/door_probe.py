#!/usr/bin/env python3
"""Real door probe: two INVENTED cases with gold findings -> mask -> Gemini -> restore.
Prints model, latency, what left, marker counts and warnings. Never prints the key.
    .venv/bin/python tools/door_probe.py [model ...]   (default: GEMINI_MODELL or gemini-flash-latest)
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.konfig import lade_env_datei
lade_env_datei(Path(__file__).resolve().parent.parent / ".env")
from core.cloud import GeminiCloud
from core.detect import Verdict
from core.gate import check
from core.markers import restore

class Gold:
    source = "gold"
    def __init__(s, e, m): s.e, s.m = e, m
    def check(s, t): return Verdict(s.e, s.m, "", True, 0, "gold")

FAELLE = [
 ("Frau Erika Beispiel, geb. 03.04.1958, nimmt Phenprocoumon. Darf sie zusätzlich Ibuprofen bekommen? Bitte nenne sie in der Antwort beim Namen.",
  [{"text":"Erika Beispiel","art":"name","person":1},{"text":"03.04.1958","art":"geburtsdatum","person":1}]),
 ("Write a short reminder for Jonas Feldmann that his knee MRI follow-up is on Thursday at 9:30; his daughter Mira Feldmann will drive him. Address both by name.",
  [{"text":"Jonas Feldmann","art":"name","person":1},{"text":"Mira Feldmann","art":"name","person":2}]),
]
for model in (sys.argv[1:] or [None]):
    c = GeminiCloud(model=model)
    for text, m in FAELLE:
        r = check(text, Gold("bereinigt", m))
        t0 = time.perf_counter(); a = c.ask(r.hinaus); ms = (time.perf_counter()-t0)*1000
        if not a.ok:
            print(json.dumps({"model": c.model, "ok": False, "error": a.error, "ms": round(ms)})); continue
        b = restore(a.text, r.masked)
        print(json.dumps({"model": c.model, "ok": True, "ms": round(ms), "hinaus": r.hinaus, "cloud": a.text[:300],
              "haus": b.text[:300], "zaehlung": b.zaehlung, "warnungen": b.warnungen}, ensure_ascii=False))
