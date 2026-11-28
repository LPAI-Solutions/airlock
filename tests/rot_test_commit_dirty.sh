#!/usr/bin/env bash
# PRUEFLING: measure.py
# Rot-Test commit() (pruef-11, NIEDRIG): "-dirty" kam auch von UNVERFOLGTEN Dateien (`git status --porcelain`),
# z.B. vom Ausgabeordner eines frueheren Laufs im Mac-Checkout ("4f7f42a-dirty" bei sauberem Code). Neu zaehlen nur
# verfolgte Aenderungen (`--untracked-files=no`): unverfolgte Datei -> sauber, geaenderte oder gestagte Datei -> -dirty.
# Aufbau: Kopie von measure.py + core/ in ein frisches git-Repo (mktemp -d), echter Aufruf von commit() und von
# measure.py main (result.json "commit"). Invented data only. Der Temp-Ordner bleibt stehen (kein Loeschen).
# Aufruf: bash tests/rot_test_commit_dirty.sh [<wurzel mit measure.py>]   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:-$HIER}"
PY="$HIER/.venv/bin/python"
T="$(mktemp -d "${TMPDIR:-/tmp}/airlock-dirty-XXXXXX")"
echo "Temp: $T"
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
g() { git -C "$T/repo" -c user.name=rot -c user.email=rot@example.invalid -c commit.gpgsign=false \
          -c core.hooksPath=/dev/null "$@"; }
# commit() aus der Kopie, -B: kein __pycache__ (der waere selbst eine unverfolgte Datei)
c() { "$PY" -I -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import measure; print(measure.commit())' "$T/repo"; }

mkdir -p "$T/repo"
cp "$P/measure.py" "$T/repo/" && cp -r "$P/core" "$T/repo/"
g init -q && g add measure.py core && g commit -qm basis
H="$(g rev-parse --short HEAD)"
cat > "$T/cases.jsonl" <<'EOF'
{"id": "Z1", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [], "falle": "-"}
EOF

# --- 1 sauberer Baum
pruefe "sauber -> $H (ist $(c))" '[[ "$(c)" == "$H" ]]'

# --- 2 unverfolgte Datei und unverfolgter Ordner (wie messung/<lauf>/ im Mac-Checkout)
mkdir -p "$T/repo/messung/lauf1" && echo '{}' > "$T/repo/messung/lauf1/result.json" && echo x > "$T/repo/notiz.txt"
pruefe "nur unverfolgte Dateien -> $H ohne -dirty (ist $(c))" '[[ "$(c)" == "$H" ]]'
"$PY" -I -B "$T/repo/measure.py" --cases "$T/cases.jsonl" --detector regex --seed-version v1 --set-version v1 \
      --no-net --out "$T/repo/messung/lauf2" > "$T/aus" 2>&1; rc=$?
pruefe "echter measure.py-Lauf Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
ist() { "$PY" -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["commit"])' "$1" 2>/dev/null; }
pruefe "result.json commit = $H bei unverfolgtem Ausgabeordner (ist $(ist "$T/repo/messung/lauf2/result.json"))" \
       '[[ "$(ist "$T/repo/messung/lauf2/result.json")" == "$H" ]]'

# --- 3 geaenderte verfolgte Datei -> weiter -dirty
echo "# geaendert" >> "$T/repo/core/__init__.py" 2>/dev/null || echo "# geaendert" >> "$T/repo/measure.py"
pruefe "geaenderte verfolgte Datei -> $H-dirty (ist $(c))" '[[ "$(c)" == "$H-dirty" ]]'
"$PY" -I -B "$T/repo/measure.py" --cases "$T/cases.jsonl" --detector regex --seed-version v1 --set-version v1 \
      --no-net --out "$T/repo/messung/lauf3" > "$T/aus" 2>&1
pruefe "result.json commit = $H-dirty bei geaenderter Datei (ist $(ist "$T/repo/messung/lauf3/result.json"))" \
       '[[ "$(ist "$T/repo/messung/lauf3/result.json")" == "$H-dirty" ]]'
g checkout -q -- .

# --- 4 neue Datei gestagt (git add, nicht committed) -> -dirty
pruefe "nach checkout wieder sauber -> $H (ist $(c))" '[[ "$(c)" == "$H" ]]'
echo x > "$T/repo/neu.py" && g add neu.py
pruefe "gestagte neue Datei -> $H-dirty (ist $(c))" '[[ "$(c)" == "$H-dirty" ]]'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
