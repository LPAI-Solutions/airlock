#!/usr/bin/env bash
# PRUEFLING: core/endpruefung.py (netz: _tel_text, _ein_trenner) ueber core/gate.py check()
# Rot-Test Luecken-Regel (Empfang 15:36, bau-7 Gauntlet R1 Fund 1, 4, 5, 6): in der Telefon-/Ziffernfolgen-Regel ist
# eine LUECKE zwischen zwei Zifferngruppen ein Lauf von hoechstens 8 Codepunkten, von denen KEINER Buchstabe oder
# Ziffer ist, weder im Original (L*, Nd) noch nach NFKC. Folgen: Emoji aus mehreren Codepunkten (❤️ ☎️ 👍🏽 #️⃣) und
# U+2A74 sind EINE Luecke, die Nummer bleibt; Zeichen, die NFKC zu Buchstaben macht (㎎ ㎖ ㎏ ℃, ₨ ℀), zaehlen wie
# Buchstaben und brechen die Ziffernfolge: die Dosisreihe geht hinaus, "0170₨1234567" ebenso (known limit).
# Dazu die zwei Mutanten-Faelle aus Fund 6 (Hauptpfad-Faltung). Modell-Attrappe meldet nichts. Invented data only.
# Aufruf: bash tests/rot_test_netz_luecke.sh [<wurzel mit core/>]   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:-$HIER}"
PY="$HIER/.venv/bin/python"
"$PY" -I -B - "$P" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
from core.detect import Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


BLEIBT = [  # (Text, Art, die das Netz finden muss)
    ("Tel 0170 ❤️ 1234567, Rueckruf?", "telefon"),          # U+2764 U+FE0F
    ("Tel 0170 ☎️ 1234567, Rueckruf?", "telefon"),
    ("Tel 0170 ▪️ 1234567, Rueckruf?", "telefon"),
    ("Tel 0170 ✔️ 1234567", "telefon"),
    ("Tel 0170 ➡️ 1234567", "telefon"),
    ("Tel 0170 👍🏽 1234567", "telefon"),                    # Hautton U+1F3FD
    ("Tel 0170 #️⃣ 1234567", "telefon"),                    # # U+FE0F U+20E3
    ("Tel 0170❤️❤️1234567", "telefon"),
    ("Tel. 600 ❤️ 123 ❤️ 456, prosze.", "telefon"),          # Regel b, Ziffernfolge
    ("Tel 0170 👨‍👩‍👧 1234567", "telefon"),                 # ZWJ-Folge, 7 Codepunkte mit Leerzeichen
    ("Tel. 600⩴123⩴456, prosze.", "telefon"),               # U+2A74, NFKC "::=" (Fund 4)
    ("Tel (0⩴30) 1234567", "telefon"),
    ("Tel 030⩴12⩴05⩴67 bitte", "telefon"),
    ("Kundennummer 881¨234¨56, bitte pruefen.", "kennzeichen"),   # Fund 6 Mutant MB: ¨ nur im Hauptpfad " "
]
HINAUS = [
    "Tabletten 100㎎, 200㎎, 400㎎ im Wechsel, Kontrolle in 2 Wochen.",   # Fund 5: Einheitenzeichen = Buchstaben
    "Dosis 500㎎ 250㎎ 125㎎ ausschleichen.",
    "Saft 100㎖, 200㎖, 400㎖ taeglich.",
    "Gewicht 120㎏, 118㎏, 117㎏ seit Mai.",
    "Lagerung 125℃ 130℃ 135℃ getestet.",
    "Termin 03…12…2027 bitte",                             # Fund 6 Mutant MB: Frist erst nach der Faltung
    "Danke ❤️ bis 2 Wochen, Zimmer 3.",
    "Termin 14:30 👍🏽 passt, 2 Tabletten.",
]
GRENZE = [  # known limit "2 of 30" (schranke3 ZT-Sc-TEL, ZT-So-TEL): NFKC-Buchstabe als Trenner geht hinaus
    "Tel 0170₨1234567, Rueckruf bitte?",
    "Tel 0170℀1234567, Rueckruf bitte?",
]
ok = rot = 0
for t, art in BLEIBT:
    g, r = netz(t), check(t, Nichts())
    if any(art in x for x in g) and r.entscheidung == "bleibt" and r.hinaus == "":
        ok += 1
    else:
        rot += 1; print(f"ROT bleibt-soll: {t!r} netz={g} entscheidung={r.entscheidung}")
for t in HINAUS + GRENZE:
    g, r = netz(t), check(t, Nichts())
    if g == [] and r.entscheidung == "frei":
        ok += 1
    else:
        rot += 1; print(f"ROT hinaus-soll: {t!r} netz={g} entscheidung={r.entscheidung}")
print(f"{ok} ok / {rot} rot")
EOF
