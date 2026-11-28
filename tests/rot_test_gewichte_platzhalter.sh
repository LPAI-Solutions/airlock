#!/usr/bin/env bash
# PRUEFLING: measure.py (herkunft, main)
# Rot-Test weights= (bau-7 Gauntlet R1 Fund 2 MITTEL): measure.py nahm jede 64-hex-Zeichenkette als Modellidentitaet,
# auch 000...0 und denselben Hash fuer zwei Zeilen mit verschiedenem Seed, rc 0 und stderr leer. Neu: ein offensichtlicher
# Platzhalter (weniger als 8 verschiedene Hex-Ziffern oder ein Muster mit Periode <= 16, z.B. 0000..., abab...,
# 0123456789abcdef x4), auch als einzelner Shard, ist Exit 2; zwei Modellzeilen mit demselben weights-Wert oder
# demselben Shard geben eine WARNING auf stderr (mit beiden Labels und Seeds), der Lauf geht weiter.
# Echter Aufruf von measure.py mit Datei-Detektoren (kein Server). Invented data only. Der Temp-Ordner bleibt stehen.
# Aufruf: bash tests/rot_test_gewichte_platzhalter.sh [<wurzel mit measure.py>]   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:-$HIER}"
PY="$HIER/.venv/bin/python"
T="$(mktemp -d "${TMPDIR:-/tmp}/airlock-platzhalter-XXXXXX")"
echo "Temp: $T"
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }

A="169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5"
B="912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9"
NULL="$(printf '0%.0s' $(seq 64))"
EFF="$(printf 'f%.0s' $(seq 64))"
ABAB="$(printf 'ab%.0s' $(seq 32))"
REIHE="$(printf '0123456789abcdef%.0s' $(seq 4))"

cat > "$T/cases.jsonl" <<'EOF'
{"id": "Z1", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [], "falle": "-"}
EOF
printf '%s\n' '{"id": "Z1", "raw": "{\"entscheidung\": \"frei\", \"merkmale\": []}"}' > "$T/p.jsonl"
n=0
lauf() { n=$((n+1)); "$PY" -I -B "$P/measure.py" --cases "$T/cases.jsonl" --seed-version v1 --set-version v1 \
         --detector "base=file:$T/p.jsonl" --detector "tuned=file:$T/p.jsonl" --out "$T/o$n" "$@" \
         > "$T/aus$n" 2> "$T/err$n"; rc=$?; }

# --- 1 gleicher Hash, zwei Seeds: WARNING, Lauf geht weiter
lauf --provenance "base:seed=none,weights=$A" --provenance "tuned:seed=v2,weights=$A"
pruefe "gleicher Hash, zwei Seeds: Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "gleicher Hash, zwei Seeds: WARNING nennt beide Labels und Seeds" \
       'grep "WARNING" "$T/err$n" | grep "same weights" | grep "base" | grep "tuned" | grep -q "none.*v2\|v2.*none"'
# --- 2 gleicher Hash, gleicher Seed (zwei Labels): WARNING
lauf --provenance "base:weights=$A" --provenance "tuned:weights=$A"
pruefe "gleicher Hash, gleicher Seed: Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "gleicher Hash, gleicher Seed: WARNING" 'grep "WARNING" "$T/err$n" | grep -q "same weights"'
# --- 3 gemeinsamer Shard: WARNING
lauf --provenance "base:weights=$A+$B" --provenance "tuned:seed=v2,weights=$B"
pruefe "gemeinsamer Shard: WARNING" 'grep "WARNING" "$T/err$n" | grep -q "same weights"'
# --- 4 verschiedene Hashes: keine Warnung
lauf --provenance "base:seed=none,weights=$A" --provenance "tuned:seed=v2,weights=$B"
pruefe "verschiedene Hashes: Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "verschiedene Hashes: keine same-weights-WARNING" '! grep -q "same weights" "$T/err$n"'
# --- 5 Platzhalter: Exit 2 mit ERROR, auch als einzelner Shard
for w in "$NULL" "$EFF" "$ABAB" "$REIHE" "$A+$NULL" "$(printf '%s' "$NULL" | sed 's/^0/1/')"; do
    lauf --provenance "base:weights=$w"
    pruefe "Platzhalter ${w:0:20}...: Exit 2 (war $rc)" '[[ $rc -eq 2 ]]'
    pruefe "Platzhalter ${w:0:20}...: ERROR placeholder" 'grep -q "ERROR.*placeholder" "$T/err$n"'
done
# --- 6 echte Werte gehen weiter
lauf --provenance "base:weights=$A" --provenance "tuned:weights=$B"
pruefe "echte Werte: Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
echo "$ok ok / $rot rot"
