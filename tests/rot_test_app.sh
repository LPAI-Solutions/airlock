#!/usr/bin/env bash
# PRUEFLING: hackathon/bbh-geruest/app/main.py
# Rot-Test Web-Rahmen + start.sh mit Attrappen (nur localhost, kein Netz nach außen).
# Braucht ein Python mit fastapi+uvicorn: $PYTHON, sonst ./.venv/bin/python; fehlt es -> Exit 77 (übersprungen).
# Aufruf: PYTHON=/pfad/zur/venv/bin/python bash tests/rot_test_app.sh   (Ende: "N ok / M rot")
set -uo pipefail
GERUEST="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-$GERUEST/.venv/bin/python}"
if ! "$PY" -c 'import fastapi, uvicorn' 2>/dev/null; then echo "UEBERSPRUNGEN: kein Python mit fastapi ($PY)"; exit 77; fi
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/bbh-app-XXXXXX")"
PIDS=()
aufraeumen() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; wait "$p" 2>/dev/null || true; done; rm -rf -- "${ATTR:?}"; }
trap aufraeumen EXIT
export TMPDIR="$ATTR" HOME="$ATTR"
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
# Zeitdeckel ohne GNU timeout (macOS): Kommando nach 30 s beenden, Exit 124 wie bei timeout.
mit_deckel() {
  "$@" & local p=$!
  ( sleep 30; kill "$p" 2>/dev/null ) & local w=$!
  wait "$p"; local r=$?
  if kill -0 "$w" 2>/dev/null; then kill "$w" 2>/dev/null; wait "$w" 2>/dev/null; else r=124; fi
  return $r
}
freier_port() { "$PY" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()'; }

# 1 start.sh --pruefen grün
mit_deckel env PYTHON="$PY" bash "$GERUEST/start.sh" --pruefen "$(freier_port)" > "$ATTR/s1" 2>&1; rc=$?
pruefe "start --pruefen Exit 0 (war $rc)" '[[ $rc -eq 0 ]] && grep -q "PRUEFEN OK" "$ATTR/s1"'

# 2 ohne fastapi: sauberer Abbruch mit Installationshinweis, Exit 3
printf '#!/bin/sh\nexit 1\n' > "$ATTR/py-ohne"; chmod +x "$ATTR/py-ohne"
mit_deckel env PYTHON="$ATTR/py-ohne" bash "$GERUEST/start.sh" --pruefen 8000 > "$ATTR/s2" 2>&1; rc=$?
pruefe "ohne fastapi Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "uv pip install -r requirements.txt" "$ATTR/s2"'

# 3 ungültiger Port
mit_deckel env PYTHON="$PY" bash "$GERUEST/start.sh" --pruefen 99999 > "$ATTR/s3" 2>&1; rc=$?
pruefe "Port 99999 Exit 5 (war $rc)" '[[ $rc -eq 5 ]]'

# 4 belegter Port -> nächster freier
BELEGT="$(freier_port)"
"$PY" -c 'import socket,sys,time; s=socket.socket(); s.bind(("127.0.0.1",int(sys.argv[1]))); s.listen(); time.sleep(30)' "$BELEGT" & PIDS+=($!)
sleep 0.3
mit_deckel env PYTHON="$PY" bash "$GERUEST/start.sh" --pruefen "$BELEGT" > "$ATTR/s4" 2>&1; rc=$?
pruefe "belegter Port weicht aus (rc $rc)" '[[ $rc -eq 0 ]] && grep -q "Port $BELEGT belegt" "$ATTR/s4"'

# 5 Server direkt, mit Attrappen-.env
SCHL="ATTRAPPE-APP-SCHLUESSEL-91c2"
printf 'GEMINI_API_KEY=%s\nAPP_NAME=Attrappe\n' "$SCHL" > "$ATTR/env"
P="$(freier_port)"
( cd "$GERUEST" && env -u GEMINI_API_KEY ENV_DATEI="$ATTR/env" "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "$P" --log-level warning ) > "$ATTR/log" 2>&1 & PIDS+=($!)
for _ in $(seq 1 50); do curl -s --max-time 1 "http://127.0.0.1:$P/health" >/dev/null && break; sleep 0.2; done
code() { curl -s -o "$ATTR/body" -w '%{http_code}' --max-time 3 "http://127.0.0.1:$P$1"; }
pruefe "/health 200"        '[[ $(code /health) == 200 ]] && grep -q "\"status\":\"ok\"" "$ATTR/body"'
pruefe "/api/info Schlüssel nur ja/nein" '[[ $(code /api/info) == 200 ]] && grep -q "\"GEMINI_API_KEY\":true" "$ATTR/body" && grep -q "\"TAVILY_API_KEY\":false" "$ATTR/body" && ! grep -q "$SCHL" "$ATTR/body"'
pruefe "/api/info App-Name aus .env" 'grep -q "\"app\":\"Attrappe\"" "$ATTR/body"'
pruefe "/ Platzhalter-Seite" '[[ $(code /) == 200 ]] && grep -q "data-projekt=\"name\"" "$ATTR/body"'
pruefe "/design/kit/tokens.css 200" '[[ $(code /design/kit/tokens.css) == 200 ]]'
pruefe "/design/projekt.js 200" '[[ $(code /design/projekt.js) == 200 ]]'
pruefe "/docs 200" '[[ $(code /docs) == 200 ]]'
pruefe "/openapi.json listet /health" '[[ $(code /openapi.json) == 200 ]] && grep -q "\"/health\"" "$ATTR/body"'
pruefe "unbekannter Pfad 404" '[[ $(code /gibt-es-nicht) == 404 ]]'
pruefe "x-request-id gespiegelt" 'curl -s -D - -o /dev/null -H "x-request-id: rid-attrappe" "http://127.0.0.1:$P/health" | grep -qi "^x-request-id: rid-attrappe"'
sleep 0.3
pruefe "Log: JSON-Zeile je Anfrage" '"$PY" -c "import json,sys; z=[json.loads(l) for l in open(sys.argv[1]) if l.startswith(\"{\")]; a=[x for x in z if x.get(\"text\")==\"anfrage\" and x.get(\"pfad\")==\"/health\" and x.get(\"status\")==200 and \"ms\" in x]; sys.exit(0 if a else 1)" "$ATTR/log"'
pruefe "Log: Schlüssel nie im Log" '! grep -q "$SCHL" "$ATTR/log"'

# 6 PORT aus .env, Schalter hinter dem Port, unbekannter Schalter
PE="$(freier_port)"; printf 'PORT="%s"\n' "$PE" > "$ATTR/env.port"
mit_deckel env -u PORT ENV_DATEI="$ATTR/env.port" PYTHON="$PY" bash "$GERUEST/start.sh" --pruefen > "$ATTR/s6" 2>&1; rc=$?
pruefe "PORT aus .env wirkt (rc $rc)" '[[ $rc -eq 0 ]] && grep -q ":$PE/health" "$ATTR/s6"'
PE2="$(freier_port)"
mit_deckel env PYTHON="$PY" bash "$GERUEST/start.sh" "$PE2" --pruefen > "$ATTR/s7" 2>&1; rc=$?
pruefe "Port vor --pruefen (rc $rc)" '[[ $rc -eq 0 ]] && grep -q ":$PE2/health" "$ATTR/s7"'
mit_deckel env PYTHON="$PY" bash "$GERUEST/start.sh" --pruefn > /dev/null 2>&1; rc=$?
pruefe "Tippfehler im Schalter Exit 5 (war $rc)" '[[ $rc -eq 5 ]]'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
