#!/usr/bin/env bash
# Startet den Web-Rahmen lokal.
#   ./start.sh [PORT]          Vordergrund; PORT aus Argument, sonst $PORT, sonst 8000.
#                              Belegter Port -> nächster freie (bis +20), Meldung welcher.
#                              PORT/HOST/LOG_LEVEL auch aus .env (gesetzte Umgebung gewinnt).
#   ./start.sh --pruefen [PORT] Startet im Hintergrund (Schalter und Port in beliebiger Reihenfolge), fragt /health ab, stoppt wieder.
#                              Exit 0 nur bei HTTP 200 und "status": "ok".
# Python: $PYTHON, sonst ./.venv/bin/python, sonst python3. Installiert NICHTS.
# Hosting: der Hoster startet denselben Befehl (siehe README "Deploy"), HOST=0.0.0.0, PORT vom Hoster.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-}"
if [[ -z "$PY" ]]; then
  if [[ -x .venv/bin/python ]]; then PY=.venv/bin/python; else PY=python3; fi
fi
if ! "$PY" -c 'import fastapi, uvicorn' 2>/dev/null; then
  echo "ABBRUCH: fastapi/uvicorn fehlen für $PY." >&2
  echo "  Einmalig (braucht Netz):  uv venv .venv && uv pip install -r requirements.txt" >&2
  echo "  oder:                     python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 3
fi

# PORT/HOST/LOG_LEVEL aus .env übernehmen (nur diese drei, gelesen, nie ausgeführt; gesetzte Umgebung gewinnt).
# Die App selbst liest .env für alles Übrige (app/konfig.py).
if [[ -f "${ENV_DATEI:-.env}" ]]; then
  while IFS= read -r zeile || [[ -n "$zeile" ]]; do
    if [[ "$zeile" =~ ^[[:space:]]*(PORT|HOST|LOG_LEVEL)=[\"\']?([^\"\']*)[\"\']?[[:space:]]*$ ]]; then
      name="${BASH_REMATCH[1]}"; [[ -n "${!name:-}" ]] || export "$name=${BASH_REMATCH[2]}"
    fi
  done < "${ENV_DATEI:-.env}"
fi

MODUS=vorne; ARG_PORT=""
for arg in "$@"; do
  case "$arg" in
    --pruefen) MODUS=pruefen ;;
    -h|--help) sed -n 2,8p "$0"; exit 0 ;;
    -*) echo "ABBRUCH: unbekannter Schalter '$arg'." >&2; exit 5 ;;
    *) [[ -z "$ARG_PORT" ]] || { echo "ABBRUCH: mehr als ein Port angegeben." >&2; exit 5; }; ARG_PORT="$arg" ;;
  esac
done
WUNSCH="${ARG_PORT:-${PORT:-8000}}"
[[ "$WUNSCH" =~ ^[0-9]+$ ]] && (( WUNSCH > 0 && WUNSCH < 65536 )) || { echo "ABBRUCH: Port '$WUNSCH' ungültig." >&2; exit 5; }
HOST="${HOST:-127.0.0.1}"

PORT_FREI="$("$PY" - "$HOST" "$WUNSCH" <<'PYEOF'
import socket, sys
host, p = sys.argv[1], int(sys.argv[2])
for k in range(p, min(p + 21, 65536)):
    s = socket.socket()
    try:
        s.bind((host, k)); print(k); break
    except OSError:
        pass
    finally:
        s.close()
PYEOF
)"
[[ -n "$PORT_FREI" ]] || { echo "ABBRUCH: kein freier Port in $WUNSCH..$((WUNSCH+20))." >&2; exit 6; }
[[ "$PORT_FREI" == "$WUNSCH" ]] || echo "Hinweis: Port $WUNSCH belegt, nehme $PORT_FREI." >&2

if [[ "$MODUS" == vorne ]]; then
  echo "Starte auf http://$HOST:$PORT_FREI  (API-Doku: /docs, Health: /health)" >&2
  exec "$PY" -m uvicorn app.main:app --host "$HOST" --port "$PORT_FREI" --log-level warning
fi

# --pruefen
LOGDATEI="$(mktemp "${TMPDIR:-/tmp}/geruest-start-XXXXXX.log")"
"$PY" -m uvicorn app.main:app --host "$HOST" --port "$PORT_FREI" --log-level warning > "$LOGDATEI" 2>&1 &
PID=$!
trap 'kill "$PID" 2>/dev/null || true; wait "$PID" 2>/dev/null || true; rm -f -- "${LOGDATEI:?}"' EXIT
ANTWORT=""
for _ in $(seq 1 50); do
  if ANTWORT="$(curl -s --max-time 1 "http://$HOST:$PORT_FREI/health")" && [[ -n "$ANTWORT" ]]; then break; fi
  kill -0 "$PID" 2>/dev/null || break
  sleep 0.2
done
if [[ "$ANTWORT" == *'"status":"ok"'* ]]; then
  echo "PRUEFEN OK: http://$HOST:$PORT_FREI/health -> $ANTWORT"
  exit 0
fi
echo "PRUEFEN ROT: keine gesunde Antwort von http://$HOST:$PORT_FREI/health (Antwort: '${ANTWORT}')" >&2
tail -20 "$LOGDATEI" >&2
exit 1
