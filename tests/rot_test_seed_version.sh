#!/usr/bin/env bash
# PRUEFLING: measure.py
# Rot-Test Seed-Version mit Buchstaben (fuenfter Lauf, seed v1b = seed v1 + v3-Zeilen 41-52): --seed-version und
# --provenance <label>:seed= nahmen nur v<Ziffern> oder none, v1b endete mit Exit 2. Neu: v<Ziffern> mit hoechstens
# einem kleinen Buchstaben dahinter (v\d+[a-z]?) oder none. Weiter abgelehnt (Exit 2): v, 1b, v1bb, V1, v1B.
# --set-version bleibt v<Ziffern> oder none (v1b dort weiter Exit 2).
# Attrappen: drei Faelle aus data/devtest.jsonl (erfunden), ein Vorhersage-File, kein Netz. Temp-Ordner bleibt stehen.
# Aufruf: bash tests/rot_test_seed_version.sh [<wurzel mit measure.py>]   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:-$HIER}"
PY="$HIER/.venv/bin/python"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/airlock-seedver-XXXXXX")"
echo "Temp: $ATTR"
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
json_wert() { "$PY" -I -c 'import json,sys; d=json.load(open(sys.argv[1])); r={x["detector"]: x for x in d["results"]}
try: v=eval(sys.argv[2])
except Exception as e: v="FEHLER "+repr(e)
sys.exit(0 if repr(v)==sys.argv[3] else (print("ist", repr(v), file=sys.stderr) or 1))' "$@" 2>/dev/null; }

head -3 "$HIER/data/devtest.jsonl" > "$ATTR/cases.jsonl"
"$PY" -I -c 'import json,sys
for z in open(sys.argv[1]):
    c = json.loads(z); print(json.dumps({"id": c["id"], "raw": json.dumps({"entscheidung": "bleibt", "merkmale": []})}))' \
    "$ATTR/cases.jsonl" > "$ATTR/preds.jsonl"
n=0
lauf() {  # lauf <seed-version> <set-version> [weitere Argumente]; setzt rc und OUT
    n=$((n+1)); OUT="$ATTR/out$n"
    (cd "$P" && "$PY" -I measure.py --cases "$ATTR/cases.jsonl" --detector "m=file:$ATTR/preds.jsonl" --no-net \
        --seed-version "$1" --set-version "$2" --out "$OUT" "${@:3}") > "$ATTR/aus$n" 2> "$ATTR/err$n"; rc=$?
}

# --- 1 --seed-version v1b wird angenommen und steht in result.json (oben und in der Modellzeile)
lauf v1b v1
pruefe "--seed-version v1b: rc 0 (war $rc: $(tail -1 "$ATTR/err$n"))" '[[ $rc -eq 0 ]]'
pruefe "--seed-version v1b: result.json seed_version v1b" 'json_wert "$OUT/result.json" "d[\"seed_version\"]" "'"'v1b'"'"'
pruefe "--seed-version v1b: Modellzeile erbt v1b" 'json_wert "$OUT/result.json" "r[\"m\"][\"seed_version\"]" "'"'v1b'"'"'

# --- 2 --provenance m:seed=v1b wird angenommen
lauf v1 v1 --provenance m:seed=v1b
pruefe "--provenance m:seed=v1b: rc 0 (war $rc: $(tail -1 "$ATTR/err$n"))" '[[ $rc -eq 0 ]]'
pruefe "--provenance m:seed=v1b: Modellzeile v1b" 'json_wert "$OUT/result.json" "r[\"m\"][\"seed_version\"]" "'"'v1b'"'"'

# --- 3 Bisheriges bleibt gruen: v1, v12, none
for s in v1 v12 none; do
    lauf "$s" v2
    pruefe "--seed-version $s: rc 0 (war $rc)" '[[ $rc -eq 0 ]]'
done

# --- 4 Weiter abgelehnt, in beiden Wegen: v, 1b, v1bb, V1, v1B, v1-b, leer
for s in v 1b v1bb V1 v1B v1-b ""; do
    lauf "$s" v1
    pruefe "--seed-version '$s' abgelehnt: rc 2 (war $rc)" '[[ $rc -eq 2 ]]'
    [[ -z "$s" ]] && continue
    lauf v1 v1 --provenance "m:seed=$s"
    pruefe "--provenance m:seed=$s abgelehnt: rc 2 (war $rc)" '[[ $rc -eq 2 ]]'
done

# --- 5 --set-version bleibt streng
lauf v1 v1b
pruefe "--set-version v1b abgelehnt: rc 2 (war $rc)" '[[ $rc -eq 2 ]]'

# --- 6 Hilfe nennt die neue Form
(cd "$P" && "$PY" -I measure.py --help) > "$ATTR/hilfe" 2>&1
pruefe "--help nennt v<digits>[a-z]" 'grep -q "v<digits>\[a-z\]" "$ATTR/hilfe"'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
