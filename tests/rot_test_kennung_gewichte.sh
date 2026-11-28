#!/usr/bin/env bash
# PRUEFLING: measure.py
# Rot-Test Zeilenidentitaet (Empfang 15:16): mlx_lm.server nennt unter GET /v1/models seinen Cache, nicht das
# geladene Modell (:8301 sagte "Qwen/Qwen3-1.7B", ps bewies Qwen/Qwen3-0.6B). Die Identitaet einer Zeile kommt
# daher aus --provenance <label>:weights=<sha256>, nie aus /v1/models; dessen Antwort steht getrennt als
# server_reported_ids. Ohne weights=: "<url> (UNVERIFIED: no weights sha256)" plus WARNING, Lauf geht weiter.
# Attrappe: eigener Mini-Server auf 127.0.0.1 (Zufallsport), /v1/models mit FALSCHER id. Invented data only.
# Aufruf: bash tests/rot_test_kennung_gewichte.sh   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
PY="$HIER/.venv/bin/python"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/airlock-kennung-XXXXXX")"
SERVER_PID=""
aufraeumen() { [[ -n "$SERVER_PID" ]] && kill "$SERVER_PID" 2>/dev/null; rm -rf -- "${ATTR:?}"; }
trap aufraeumen EXIT
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
# json_wert <datei> <python-ausdruck ueber r (Zeilen nach detector)> <soll als repr>
json_wert() { "$PY" -I -c 'import json,sys; d=json.load(open(sys.argv[1])); r={x["detector"]: x for x in d["results"]}
try: v=eval(sys.argv[2])
except Exception as e: v="FEHLER "+repr(e)
sys.exit(0 if repr(v)==sys.argv[3] else (print("ist", repr(v), file=sys.stderr) or 1))' "$@"; }

SHA="f666fa959311b31d8c44743d266e971b7b8333b8db4236c7cf21396575a55e57"   # kein Platzhalter (bau-7 R1 Fund 2)
FALSCH="Qwen/Qwen3-1.7B"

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
printf '%s\n' '{"id": "Z1", "raw": "{\"entscheidung\": \"frei\", \"spans\": []}"}' > "$ATTR/preds.jsonl"
FSHA="$(sha256sum "$ATTR/preds.jsonl" | cut -d' ' -f1)"
lauf() { "$PY" -I "$HIER/measure.py" --cases "$ATTR/cases.jsonl" --seed-version v1 --set-version v1 "$@" \
         > "$ATTR/aus" 2> "$ATTR/err"; }

# --- 1 HTTP-Detektor mit weights=: Identitaet = sha256, falsche Server-id nur als server_reported_ids
lauf --detector "base=$URL" --provenance "base:seed=none,weights=$SHA" --out "$ATTR/o1"; rc=$?
pruefe "Lauf mit weights= Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "model = weights sha256:<64 hex>" 'json_wert "$ATTR/o1/result.json" "r[\"base\"][\"model\"]" "'"'weights sha256:$SHA'"'"'
pruefe "falsche /v1/models-id steht nicht in model" 'json_wert "$ATTR/o1/result.json" "\"$FALSCH\" in r[\"base\"][\"model\"]" False'
pruefe "server_reported_ids = [falsche id] getrennt" 'json_wert "$ATTR/o1/result.json" "r[\"base\"][\"server_reported_ids\"]" "['"'$FALSCH'"']"'
pruefe "+net-Zeile erbt model und server_reported_ids" 'json_wert "$ATTR/o1/result.json" "(r[\"base+net\"][\"model\"], r[\"base+net\"][\"server_reported_ids\"]) == (r[\"base\"][\"model\"], r[\"base\"][\"server_reported_ids\"])" True'
pruefe "result.md: Identitaetszeile zeigt sha256 (gekuerzt)" 'grep -q "^| Model identity |.*weights sha256:${SHA:0:12}…" "$ATTR/o1/result.md"'
pruefe "result.md: Identitaetszeile ohne vollen sha256 (bau-7 R1 Fund 6, Mutant MA)" '! grep "^| Model identity |" "$ATTR/o1/result.md" | grep -q "$SHA"'
pruefe "result.md: Server-ids mit Vorbehalt beschriftet" 'grep -q "as reported by the server, not proof of the loaded model.*$FALSCH" "$ATTR/o1/result.md"'
pruefe "result.md: falsche id nicht in der Identitaetszeile" '! grep "^| Model identity |" "$ATTR/o1/result.md" | grep -q "$FALSCH"'
pruefe "keine UNVERIFIED-Warnung mit weights=" '! grep -q UNVERIFIED "$ATTR/err"'

# --- 2 HTTP-Detektor ohne weights=: UNVERIFIED + WARNING, kein harter Fehler
lauf --detector "base=$URL" --out "$ATTR/o2"; rc=$?
pruefe "Lauf ohne weights= Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "model = <url> (UNVERIFIED: no weights sha256)" 'json_wert "$ATTR/o2/result.json" "r[\"base\"][\"model\"]" "'"'$URL (UNVERIFIED: no weights sha256)'"'"'
pruefe "WARNING UNVERIFIED auf stderr" 'grep -q "WARNING.*base.*UNVERIFIED" "$ATTR/err"'
pruefe "server_reported_ids auch ohne weights=" 'json_wert "$ATTR/o2/result.json" "r[\"base\"][\"server_reported_ids\"]" "['"'$FALSCH'"']"'

# --- 3 Datei-Detektor mit weights=: Datei-Identitaet bleibt
lauf --detector "m=file:$ATTR/preds.jsonl" --provenance "m:weights=$SHA" --out "$ATTR/o3"; rc=$?
pruefe "Datei-Detektor Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "Datei-Detektor behaelt file:<name> sha256:<datei>" 'json_wert "$ATTR/o3/result.json" "r[\"m\"][\"model\"]" "'"'file:preds.jsonl sha256:$FSHA'"'"'
pruefe "weights-Feld unveraendert daneben" 'json_wert "$ATTR/o3/result.json" "r[\"m\"][\"weights\"]" "'"'$SHA'"'"'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
