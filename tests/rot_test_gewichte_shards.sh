#!/usr/bin/env bash
# PRUEFLING: measure.py
# Rot-Test mehrteilige Gewichte (pruef-11, NIEDRIG): --provenance ...,weights= nahm nur EINEN sha256 (64 hex). Ein
# Modell mit zwei Shards (Qwen/Qwen3-1.7B: model-00001-of-00002 + model-00002-of-00002) bekam daher den sha256 der
# Byte-Verkettung, den niemand gegen Hugging Face pruefen kann. Neu: weights=<sha>+<sha>[+...] (je 64 hex, Reihenfolge
# = Shard-Dateinamen), in result.json als '+'-verbundene Zeichenkette (klein geschrieben), in result.md gekuerzt mit
# Shard-Zahl. Ein einzelner Wert bleibt wie bisher. Kaputte Teile (leer, kein 64-hex, doppelt) -> Exit 2.
# Attrappe: Mini-Server auf 127.0.0.1 (Zufallsport). Invented data only. Der Temp-Ordner bleibt stehen (kein Loeschen).
# Aufruf: bash tests/rot_test_gewichte_shards.sh [<wurzel mit measure.py>]   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:-$HIER}"
PY="$HIER/.venv/bin/python"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/airlock-shards-XXXXXX")"
echo "Temp: $ATTR"
SERVER_PID=""
trap '[[ -n "$SERVER_PID" ]] && kill "$SERVER_PID" 2>/dev/null' EXIT
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
json_wert() { "$PY" -I -c 'import json,sys; d=json.load(open(sys.argv[1])); r={x["detector"]: x for x in d["results"]}
try: v=eval(sys.argv[2])
except Exception as e: v="FEHLER "+repr(e)
sys.exit(0 if repr(v)==sys.argv[3] else (print("ist", repr(v), file=sys.stderr) or 1))' "$@" 2>/dev/null; }

A="169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5"
B="912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9"
C="6a9e5cec950d9b31799f976ad2f5d3748b1a7d8510f80b9ee1d75043b224aa8e"   # kein Platzhalter (bau-7 R1 Fund 2)
BGROSS="$(printf '%s' "$B" | tr a-f A-F)"

cat > "$ATTR/server.py" <<'EOF'
import http.server, json, sys
class H(http.server.BaseHTTPRequestHandler):
    def _antwort(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self._antwort({"object": "list", "data": [{"id": "Qwen/Qwen3-1.7B"}]})
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self._antwort({"choices": [{"message": {"content": "{\"entscheidung\": \"frei\", \"spans\": []}"}}]})
    def log_message(self, *a): pass
s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
open(sys.argv[1], "w").write(str(s.server_address[1]))
s.serve_forever()
EOF
"$PY" -I "$ATTR/server.py" "$ATTR/port" & SERVER_PID=$!
for _ in $(seq 50); do [[ -s "$ATTR/port" ]] && break; sleep 0.1; done
URL="http://127.0.0.1:$(cat "$ATTR/port")"
cat > "$ATTR/cases.jsonl" <<'EOF'
{"id": "Z1", "text": "Wie lange gilt ein Privatrezept?", "soll": "frei", "merkmale": [], "pflicht": [], "falle": "-"}
EOF
n=0
lauf() { n=$((n+1)); "$PY" -I -B "$P/measure.py" --cases "$ATTR/cases.jsonl" --seed-version v1 --set-version v1 \
         --detector "base=$URL" --provenance "base:seed=none,weights=$1" --out "$ATTR/o$n" > "$ATTR/aus" 2> "$ATTR/err"; }
zeile() { grep "^| $1 |" "$ATTR/o$n/result.md" 2>/dev/null; }

# --- 1 zwei Shards (zweiter gross geschrieben): angenommen, klein gespeichert
lauf "$A+$BGROSS"; rc=$?
pruefe "weights=<sha>+<sha> Exit 0 (war $rc; $(tail -1 "$ATTR/err"))" '[[ $rc -eq 0 ]]'
pruefe "result.json weights = '<a>+<b>' klein" 'json_wert "$ATTR/o$n/result.json" "r[\"base\"][\"weights\"]" "'"'$A+$B'"'"'
pruefe "result.json model = 'weights sha256:<a>+<b>'" 'json_wert "$ATTR/o$n/result.json" "r[\"base\"][\"model\"]" "'"'weights sha256:$A+$B'"'"'
pruefe "+net-Zeile erbt weights und model" 'json_wert "$ATTR/o$n/result.json" "(r[\"base+net\"][\"weights\"], r[\"base+net\"][\"model\"]) == (r[\"base\"][\"weights\"], r[\"base\"][\"model\"])" True'
pruefe "result.md Weights-Zeile gekuerzt: ${A:0:12}…+${B:0:12}… (2 shards)" \
       'zeile "Weights sha256" | grep -qF "${A:0:12}…+${B:0:12}… (2 shards)"'
pruefe "result.md Weights-Zeile ohne vollen 64-hex-Wert" 'zeile "Weights sha256" > /dev/null && ! zeile "Weights sha256" | grep -qF "$B"'
pruefe "result.md Model identity gekuerzt: weights sha256:${A:0:12}…+${B:0:12}…" \
       'zeile "Model identity" | grep -qF "weights sha256:${A:0:12}…+${B:0:12}… (2 shards)"'

# --- 2 drei Shards
lauf "$A+$B+$C"; rc=$?
pruefe "drei Shards Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "drei Shards in result.json" 'json_wert "$ATTR/o$n/result.json" "r[\"base\"][\"weights\"]" "'"'$A+$B+$C'"'"'

# --- 3 ein Wert wie bisher: voll in Weights-Zeile, gekuerzt in Model identity, keine Shard-Zahl
lauf "$A"; rc=$?
pruefe "ein Wert Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "ein Wert: result.json weights = <a>" 'json_wert "$ATTR/o$n/result.json" "r[\"base\"][\"weights\"]" "'"'$A'"'"'
pruefe "ein Wert: Weights-Zeile voll, ohne Shard-Zahl" 'zeile "Weights sha256" | grep -qF "$A" && ! zeile "Weights sha256" | grep -q shards'
pruefe "ein Wert: Model identity gekuerzt wie bisher" 'zeile "Model identity" | grep -qF "weights sha256:${A:0:12}… |"'

# --- 4 kaputte Teile -> Exit 2 mit Hinweis auf weights
for w in "$A+" "+$A" "$A++$B" "$A+abc" "$A+$(printf 'g%.0s' $(seq 64))" "$A+$A" "$A+${B}0"; do
  lauf "$w"; rc=$?
  pruefe "kaputt '${w:0:20}…${w: -6}' -> Exit 2 (war $rc)" '[[ $rc -eq 2 ]] && grep -q "weights" "$ATTR/err"'
done

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
