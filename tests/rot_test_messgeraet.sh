#!/usr/bin/env bash
# PRUEFLING: hackathon/bbh-geruest/messrahmen/messgeraet/messgeraet.py
# Rot-Test Messgerät vorher/nachher, nur Attrappen in mktemp (eigener Mini-Server auf 127.0.0.1):
# leere/kaputte Testmenge, fehlende Felder, kaputte/doppelte/fremde Vorhersagen, Zeitüberschreitung
# (befehl und http), Sollzahlen exakt/Feld/Typstrenge, Latenz Median/p95, Dateigröße, Aufruffehler.
# Aufruf: bash tests/rot_test_messgeraet.sh   (Ende: "N ok / M rot")
set -uo pipefail
GERUEST="$(cd "$(dirname "$0")/.." && pwd)"
M="$GERUEST/messrahmen/messgeraet/messgeraet.py"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/bbh-messgeraet-XXXXXX")"
SERVER_PID=""; SERVER1_PID=""
aufraeumen() { for p in $SERVER_PID $SERVER1_PID; do kill "$p" 2>/dev/null; done; rm -rf -- "${ATTR:?}"; }
trap aufraeumen EXIT
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
lauf() { python3 -I "$M" "$@" > "$ATTR/aus" 2> "$ATTR/err"; }
# json_wert <datei> <python-ausdruck über e> <soll>
json_wert() { python3 -I -c 'import json,sys; e=json.load(open(sys.argv[1])); v=eval(sys.argv[2]); sys.exit(0 if repr(v)==sys.argv[3] else (print("ist", repr(v), file=sys.stderr) or 1))' "$@"; }

# --- Attrappen
cat > "$ATTR/test.jsonl" <<'EOF'
{"id": 1, "satz": "a", "ziel": {"g": "lampe", "an": true}}
{"id": 2, "satz": "b", "ziel": {"g": "tuer", "an": false}}
{"id": 3, "satz": "c", "ziel": {"g": "fenster", "an": true}}
{"id": 4, "satz": "d", "ziel": {"g": "heizung", "an": true}}
{"id": 5, "satz": "e", "ziel": {"g": "radio", "an": false}}
EOF
# 1 exakt (in Prosa + Codezaun), 2 exakt, 3 Feld g falsch, 4 an=1 statt true (Typstrenge), 5 Zusatzschlüssel (streng: ungültig)
cat > "$ATTR/vorh.jsonl" <<'EOF'
{"id": 1, "roh": "Klar: ```json\n{\"g\": \"lampe\", \"an\": true}\n```", "sek": 0.010}
{"id": 2, "roh": "{\"an\": false, \"g\": \"tuer\"}", "sek": 0.020}
{"id": 3, "roh": "{\"g\": \"tor\", \"an\": true}", "sek": 0.030}
{"id": 4, "roh": "{\"g\": \"heizung\", \"an\": 1}", "sek": 0.040}
{"id": 5, "roh": "{\"g\": \"radio\", \"an\": false, \"x\": 0}", "sek": 0.050}
EOF
TF=(--test "$ATTR/test.jsonl" --eingabe-feld satz --erwartung-feld ziel)

# --- 1 Sollzahlen Dateiquelle
lauf "${TF[@]}" --vorher "datei:$ATTR/vorh.jsonl" --aus "$ATTR/m1"; rc=$?
pruefe "Dateiquelle rc 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "exakt 2/5 = 40.0 %" 'json_wert "$ATTR/m1/messung.json" "e[\"quellen\"][0][\"exakt_pct\"]" 40.0'
pruefe "Feld g 3/5 = 60.0 % (ungültiger Fall 5 zählt falsch)" 'json_wert "$ATTR/m1/messung.json" "e[\"quellen\"][0][\"felder_pct\"][\"g\"]" 60.0'
pruefe "Feld an 3/5 = 60.0 % (1 ist nicht true, Fall 5 ungültig)" 'json_wert "$ATTR/m1/messung.json" "e[\"quellen\"][0][\"felder_pct\"][\"an\"]" 60.0'
pruefe "streng: Zusatzschlüssel = 1 ungültig" 'json_wert "$ATTR/m1/messung.json" "e[\"quellen\"][0][\"ungueltig\"]" 1'
pruefe "Latenz Median 30.0 ms aus sek" 'json_wert "$ATTR/m1/messung.json" "e[\"quellen\"][0][\"latenz_median_ms\"]" 30.0'
pruefe "Markdown + faelle.jsonl geschrieben" 'grep -q "exakt %" "$ATTR/m1/messung.md" && [[ $(wc -l < "$ATTR/m1/faelle.jsonl") -eq 5 ]]'
lauf "${TF[@]}" --vorher "datei:$ATTR/vorh.jsonl" --schema locker --json; rc=$?
pruefe "locker: Fall 5 zählt exakt nicht, Felder ja (Feld g 80.0)" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"exakt_pct\"],q[\"felder_pct\"][\"g\"],q[\"ungueltig\"])==(40.0,80.0,0) else 1)" "$ATTR/aus"'

# --- 2 p95 nach Rangmethode: 20 Fälle mit 1..20 ms -> Median 10.5, p95 19
python3 -I -c '
import json,sys
with open(sys.argv[1],"w") as t, open(sys.argv[2],"w") as v:
    for i in range(1,21):
        t.write(json.dumps({"id":i,"eingabe":"x","erwartet":"y"})+"\n")
        v.write(json.dumps({"id":i,"roh":"y","ms":i})+"\n")' "$ATTR/t20.jsonl" "$ATTR/v20.jsonl"
lauf --test "$ATTR/t20.jsonl" --vorher "datei:$ATTR/v20.jsonl" --json; rc=$?
pruefe "p95 = 19.0, Median 10.5, Text exakt 100.0" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"latenz_p95_ms\"],q[\"latenz_median_ms\"],q[\"exakt_pct\"])==(19.0,10.5,100.0) else 1)" "$ATTR/aus"'

# Median bei schiefer Verteilung (1,2,3,100 ms: Median 2.5, Mittel 26.5), Feld gesamt, Δ-Vorzeichen
python3 -I -c '
import json,sys
with open(sys.argv[1],"w") as v:
    for i,ms in zip(range(1,6),(1,2,3,100,None)):
        z={"id":i,"roh":"{\"g\": \"x\", \"an\": true}"}
        if ms: z["ms"]=ms
        v.write(json.dumps(z)+"\n")' "$ATTR/vschief.jsonl"
lauf "${TF[@]}" --vorher "datei:$ATTR/vorh.jsonl" --nachher "datei:$ATTR/vschief.jsonl" --aus "$ATTR/m2"; rc=$?
pruefe "Median schief = 2.5 (nicht Mittel 26.5), Latenz aus 4 Fällen" '[[ $rc -eq 0 ]] && json_wert "$ATTR/m2/messung.json" "(e[\"quellen\"][1][\"latenz_median_ms\"], e[\"quellen\"][1][\"latenz_n\"])" "(2.5, 4)"'
pruefe "Feld gesamt vorher 6/10 = 60.0" 'json_wert "$ATTR/m2/messung.json" "e[\"quellen\"][0][\"feld_gesamt_pct\"]" 60.0'
pruefe "Δ-Spalte: exakt 40.0 -> 0.0 heißt -40.0, Latenz 30.0 -> 2.5 heißt -27.5" 'grep -qF "| exakt % | 40.0 | 0.0 | -40.0 |" "$ATTR/m2/messung.md" && grep -qF "| Latenz Median ms | 30.0 | 2.5 | -27.5 |" "$ATTR/m2/messung.md"'

# --- 3 leere / kaputte Testmenge, fehlende Felder
: > "$ATTR/leer.jsonl"; lauf --test "$ATTR/leer.jsonl" --vorher "datei:$ATTR/vorh.jsonl"; rc=$?
pruefe "leere Testmenge Exit 2 (war $rc)" '[[ $rc -eq 2 ]] && grep -q "leer" "$ATTR/err"'
printf '\n  \n' > "$ATTR/fast.jsonl"; lauf --test "$ATTR/fast.jsonl" --vorher "datei:$ATTR/vorh.jsonl"; rc=$?
pruefe "nur Leerzeilen Exit 2 (war $rc)" '[[ $rc -eq 2 ]]'
printf '{"id":1,"eingabe":"a","erwartet":"b"}\n{kaputt\n' > "$ATTR/kaputt.jsonl"; lauf --test "$ATTR/kaputt.jsonl" --vorher "datei:$ATTR/vorh.jsonl"; rc=$?
pruefe "kaputtes JSON Testmenge Exit 3 mit Zeile 2 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "Zeile 2" "$ATTR/err"'
printf '{"id":1,"eingabe":"a"}\n' > "$ATTR/ohne.jsonl"; lauf --test "$ATTR/ohne.jsonl" --vorher "datei:$ATTR/vorh.jsonl"; rc=$?
pruefe "fehlende Erwartung Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "Erwartung fehlt" "$ATTR/err"'
lauf --test "$ATTR/test.jsonl" --eingabe-feld frage --vorher "datei:$ATTR/vorh.jsonl"; rc=$?
pruefe "falsches --eingabe-feld Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "Eingabe fehlt" "$ATTR/err"'

# --- 4 kaputte Vorhersagedateien
printf '{"id": 1, "roh": "x"}\nnicht json\n' > "$ATTR/vk.jsonl"; lauf "${TF[@]}" --vorher "datei:$ATTR/vk.jsonl"; rc=$?
pruefe "kaputtes JSON Vorhersage Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "Zeile 2" "$ATTR/err"'
printf '{"id": 1, "text": "x"}\n' > "$ATTR/vf.jsonl"; lauf "${TF[@]}" --vorher "datei:$ATTR/vf.jsonl"; rc=$?
pruefe "Vorhersage ohne Ausgabefeld Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "Ausgabe fehlt" "$ATTR/err"'
printf '{"id": 1, "roh": "x"}\n{"id": 1, "roh": "y"}\n' > "$ATTR/vd.jsonl"; lauf "${TF[@]}" --vorher "datei:$ATTR/vd.jsonl"; rc=$?
pruefe "doppelte id Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "doppelt" "$ATTR/err"'
printf '{"id": 99, "roh": "x"}\n' > "$ATTR/vx.jsonl"; lauf "${TF[@]}" --vorher "datei:$ATTR/vx.jsonl"; rc=$?
pruefe "fremde id Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "nicht in der Testmenge" "$ATTR/err"'
head -3 "$ATTR/vorh.jsonl" > "$ATTR/v3.jsonl"; lauf "${TF[@]}" --vorher "datei:$ATTR/v3.jsonl" --json; rc=$?
pruefe "fehlende Vorhersagen zählen falsch (fehlt 2, exakt 40.0)" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"fehlt\"],q[\"exakt_pct\"],q[\"ungueltig\"])==(2,40.0,2) else 1)" "$ATTR/aus"'

# --- 5 Befehlsquelle: Echo = 100 %, Zeitüberschreitung, Fehler-Exit
printf '{"id":1,"eingabe":"ja","erwartet":"ja"}\n{"id":2,"eingabe":"nein","erwartet":"nein"}\n' > "$ATTR/echo.jsonl"
cat > "$ATTR/echo.py" <<'EOF'
import os, subprocess, sys, time
t = sys.stdin.read()
if t == "langsam":
    enkel = subprocess.Popen(["sleep", "30"])
    open(os.environ["ENKEL_PID"], "w").write(str(enkel.pid))
    time.sleep(10)
if t == "binaer": sys.stdout.buffer.write(b"ja\xff\xfe"); sys.exit(0)
if t == "kaputt": sys.exit(3)
print(t)
EOF
lauf --test "$ATTR/echo.jsonl" --vorher "befehl:python3 -I $ATTR/echo.py" --json; rc=$?
pruefe "Befehl Echo exakt 100.0, Latenz gemessen" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if q[\"exakt_pct\"]==100.0 and q[\"latenz_n\"]==2 and q[\"latenz_median_ms\"]>0 else 1)" "$ATTR/aus"'
# langsamer Fall in der MITTE: Folgefall muss sauber bleiben, Enkelprozess muss beendet sein
printf '{"id":1,"eingabe":"ja","erwartet":"ja"}\n{"id":2,"eingabe":"langsam","erwartet":"langsam"}\n{"id":3,"eingabe":"kaputt","erwartet":"kaputt"}\n{"id":4,"eingabe":"ja","erwartet":"ja"}\n' > "$ATTR/zeit.jsonl"
export ENKEL_PID="$ATTR/enkel.pid"
s=$SECONDS; lauf --test "$ATTR/zeit.jsonl" --vorher "befehl:python3 -I $ATTR/echo.py" --zeitlimit 1 --json; rc=$?; dauer=$((SECONDS-s))
pruefe "Befehl Zeitüberschreitung in der Mitte: zeit 1, fehler 1, exakt 2/4, Lauf unter 6 s (war ${dauer} s)" '[[ $rc -eq 0 && $dauer -lt 6 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; f={x[\"id\"]:x for x in q[\"faelle\"]} if \"faelle\" in q else {}; sys.exit(0 if (q[\"status\"][\"zeit\"],q[\"status\"][\"fehler\"],q[\"exakt\"],q[\"latenz_n\"])==(1,1,2,2) else 1)" "$ATTR/aus"'
pruefe "Enkelprozess nach Zeitüberschreitung beendet" '[[ -s "$ENKEL_PID" ]] && ! kill -0 "$(cat "$ENKEL_PID")" 2>/dev/null'
printf '{"id":1,"eingabe":"binaer","erwartet":"ja\ufffd\ufffd"}\n{"id":2,"eingabe":"ja","erwartet":"ja"}\n' > "$ATTR/bin.jsonl"
lauf --test "$ATTR/bin.jsonl" --vorher "befehl:python3 -I $ATTR/echo.py" --json; rc=$?
pruefe "kaputte Bytes in der Ausgabe: kein Abbruch, beide Fälle bewertet (war $rc)" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"ok\"],q[\"exakt\"])==(2,2) else 1)" "$ATTR/aus"'

# --- 6 HTTP-Quelle (OpenAI-kompatibel) gegen Attrappen-Server auf 127.0.0.1
cat > "$ATTR/server.py" <<'EOF'
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        frage = d["messages"][-1]["content"]
        if self.path != "/v1/chat/completions" or d.get("model") != "klein":
            self.send_response(404); self.end_headers(); return
        if frage == "langsam": time.sleep(5)
        antwort = "SYS:" + d["messages"][0]["content"] if frage == "system?" else frage
        b = json.dumps({"choices": [{"message": {"content": antwort}}]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers()
        if frage == "tropf":  # je Byte 0,1 s: kein einzelner Lesevorgang überschreitet 1 s, der Fall schon
            for i in range(len(b)): self.wfile.write(b[i:i+1]); self.wfile.flush(); time.sleep(0.1)
        else: self.wfile.write(b)
s = ThreadingHTTPServer(("127.0.0.1", 0), H)
open(sys.argv[1], "w").write(str(s.server_port))
s.serve_forever()
EOF
python3 -I "$ATTR/server.py" "$ATTR/port" 2>/dev/null & SERVER_PID=$!
for _ in $(seq 50); do [[ -s "$ATTR/port" ]] && break; sleep 0.1; done
PORT="$(cat "$ATTR/port" 2>/dev/null)"
printf 'regel' > "$ATTR/sys.txt"
printf '{"id":1,"eingabe":"ja","erwartet":"ja"}\n{"id":2,"eingabe":"system?","erwartet":"SYS:regel"}\n{"id":3,"eingabe":"langsam","erwartet":"langsam"}\n' > "$ATTR/http.jsonl"
s=$SECONDS; lauf --test "$ATTR/http.jsonl" --vorher "http:http://127.0.0.1:$PORT/v1#klein" --system "$ATTR/sys.txt" --zeitlimit 1 --json; rc=$?; dauer=$((SECONDS-s))
pruefe "HTTP: 2 exakt (inkl. Systemtext), 1 Zeitüberschreitung, unter 5 s (war ${dauer} s, rc $rc)" '[[ $rc -eq 0 && $dauer -lt 5 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"exakt\"],q[\"status\"][\"zeit\"],q[\"latenz_n\"])==(2,1,2) else 1)" "$ATTR/aus"'
lauf --test "$ATTR/echo.jsonl" --vorher "http:http://127.0.0.1:$PORT/v1#falsch" --json; rc=$?
pruefe "HTTP 404 zählt als fehler, keine einzige Antwort -> Exit 4 mit Tabelle (war $rc)" '[[ $rc -eq 4 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"fehler\"],q[\"exakt\"])==(2,0) else 1)" "$ATTR/aus"'

printf '{"id":1,"eingabe":"tropf","erwartet":"tropf"}\n{"id":2,"eingabe":"ja","erwartet":"ja"}\n' > "$ATTR/tropf.jsonl"
lauf --test "$ATTR/tropf.jsonl" --vorher "http:http://127.0.0.1:$PORT/v1#klein" --zeitlimit 1 --json; rc=$?
pruefe "HTTP tröpfchenweise über Zeitlimit = zeit, nicht ok (war $rc)" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"zeit\"],q[\"exakt\"])==(1,1) else 1)" "$ATTR/aus"'
FREI="$(python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')"
lauf --test "$ATTR/echo.jsonl" --vorher "http:http://127.0.0.1:$FREI/v1#klein" --json; rc=$?
pruefe "Server nicht erreichbar -> Exit 4, nicht 0 (war $rc)" '[[ $rc -eq 4 ]] && grep -q "keine einzige Antwort\|ohne eine einzige Antwort" "$ATTR/err"'
pruefe "Exit-4-Text bei nicht erreichbarem Server nennt nicht erreichbar" 'grep -q "nicht erreichbar" "$ATTR/err" && ! grep -q "alle Fälle Zeitüberschreitung" "$ATTR/err"'

# --- 6b Einzelfaden-Server (wie mlx_lm.server): abgebrochener Fall rechnet weiter und blockiert die Folgefälle
cat > "$ATTR/server1.py" <<'EOF'
import json, os, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def handle_error(self, *a): pass
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        frage = d["messages"][-1]["content"]
        if frage == "langsam": time.sleep(3)
        if frage == "haengt": time.sleep(30)
        if frage == "kurz":  # Content-Length 500, nur 11 Byte, dann zu (abstürzender Server)
            self.send_response(200); self.send_header("Content-Length", "500"); self.end_headers()
            self.wfile.write(b'{"choices":'); self.wfile.flush(); self.close_connection = True; return
        if frage == "stirb":  # wie kurz, danach stirbt der Server (Absturz mitten im Lauf)
            self.send_response(200); self.send_header("Content-Length", "500"); self.end_headers()
            self.wfile.write(b'{"choices":'); self.wfile.flush(); os._exit(0)
        b = json.dumps({"choices": [{"message": {"content": frage}}]}).encode()
        try:
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        except OSError: pass
class S(HTTPServer):
    def handle_error(self, *a): pass
s = S(("127.0.0.1", 0), H)
open(sys.argv[1], "w").write(str(s.server_port))
s.serve_forever()
EOF
python3 -I "$ATTR/server1.py" "$ATTR/port1" 2>/dev/null & SERVER1_PID=$!
for _ in $(seq 50); do [[ -s "$ATTR/port1" ]] && break; sleep 0.1; done
PORT1="$(cat "$ATTR/port1" 2>/dev/null)"
printf '{"id":1,"eingabe":"langsam","erwartet":"langsam"}\n{"id":2,"eingabe":"ja","erwartet":"ja"}\n{"id":3,"eingabe":"nein","erwartet":"nein"}\n' > "$ATTR/einzel.jsonl"
s=$SECONDS; lauf --test "$ATTR/einzel.jsonl" --vorher "http:http://127.0.0.1:$PORT1/v1#m" --zeitlimit 1 --json; rc=$?; dauer=$((SECONDS-s))
pruefe "Einzelfaden: langsamer Fall zuerst -> zeit 1, exakt 2, rc 0, unter 8 s (war rc $rc, ${dauer} s)" '[[ $rc -eq 0 && $dauer -lt 8 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"zeit\"],q[\"exakt\"],q[\"latenz_n\"])==(1,2,2) else 1)" "$ATTR/aus"'
pruefe "Einzelfaden: Warnzeile Zeitüberschreitung auf stderr" 'grep -q "WARNUNG.*Zeitüberschreitung" "$ATTR/err"'
printf '{"id":1,"eingabe":"haengt","erwartet":"haengt"}\n{"id":2,"eingabe":"ja","erwartet":"ja"}\n{"id":3,"eingabe":"nein","erwartet":"nein"}\n' > "$ATTR/haengt.jsonl"
s=$SECONDS; lauf --test "$ATTR/haengt.jsonl" --vorher "http:http://127.0.0.1:$PORT1/v1#m" --zeitlimit 1 --json; rc=$?; dauer=$((SECONDS-s))
pruefe "Einzelfaden blockiert: zeit 1, Rest blockiert 2 (nicht gesendet), Exit 4, unter 12 s (war rc $rc, ${dauer} s)" '[[ $rc -eq 4 && $dauer -lt 12 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"zeit\"],q[\"status\"][\"blockiert\"],q[\"exakt\"])==(1,2,0) else 1)" "$ATTR/aus"'
pruefe "Exit-4-Text unterscheidet: alle Fälle Zeitüberschreitung, nicht nicht erreichbar" 'grep -q "alle Fälle Zeitüberschreitung" "$ATTR/err" && ! grep -q "nicht erreichbar" "$ATTR/err"'
kill "$SERVER1_PID" 2>/dev/null
# frische Instanz: hängender Fall MITTEN im Lauf (ein Fall antwortete) -> Exit 6 unvollständig, Tabelle trotzdem
python3 -I "$ATTR/server1.py" "$ATTR/port2" 2>/dev/null & SERVER1_PID=$!
for _ in $(seq 50); do [[ -s "$ATTR/port2" ]] && break; sleep 0.1; done
PORT2="$(cat "$ATTR/port2" 2>/dev/null)"
printf '{"id":1,"eingabe":"ja","erwartet":"ja"}\n{"id":2,"eingabe":"haengt","erwartet":"haengt"}\n{"id":3,"eingabe":"nein","erwartet":"nein"}\n' > "$ATTR/mitte.jsonl"
lauf --test "$ATTR/mitte.jsonl" --vorher "http:http://127.0.0.1:$PORT2/v1#m" --zeitlimit 1 --aus "$ATTR/m6" --json; rc=$?
pruefe "blockiert nach einer Antwort: Exit 6 (nicht 0), ok 1, blockiert 1, messung.json geschrieben (war rc $rc)" '[[ $rc -eq 6 && -s "$ATTR/m6/messung.json" ]] && grep -q "unvollständig" "$ATTR/err" && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"ok\"],q[\"status\"][\"blockiert\"])==(1,1) else 1)" "$ATTR/aus"'
kill "$SERVER1_PID" 2>/dev/null
python3 -I "$ATTR/server1.py" "$ATTR/port3" 2>/dev/null & SERVER1_PID=$!
for _ in $(seq 50); do [[ -s "$ATTR/port3" ]] && break; sleep 0.1; done
PORT3="$(cat "$ATTR/port3" 2>/dev/null)"
printf '{"id":1,"eingabe":"ja","erwartet":"ja"}\n{"id":2,"eingabe":"kurz","erwartet":"kurz"}\n{"id":3,"eingabe":"nein","erwartet":"nein"}\n' > "$ATTR/kurz.jsonl"
lauf --test "$ATTR/kurz.jsonl" --vorher "http:http://127.0.0.1:$PORT3/v1#m" --zeitlimit 2 --json; rc=$?
pruefe "abgebrochene Antwort (IncompleteRead) = fehler 1, exakt 2, Exit 6, kein Traceback (war rc $rc)" '[[ $rc -eq 6 ]] && ! grep -q Traceback "$ATTR/err" && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if (q[\"status\"][\"fehler\"],q[\"exakt\"])==(1,2) else 1)" "$ATTR/aus"'
kill "$SERVER1_PID" 2>/dev/null
python3 -I "$ATTR/server1.py" "$ATTR/port4" 2>/dev/null & SERVER1_PID=$!
for _ in $(seq 50); do [[ -s "$ATTR/port4" ]] && break; sleep 0.1; done
PORT4="$(cat "$ATTR/port4" 2>/dev/null)"
printf '{"id":1,"eingabe":"ja","erwartet":"ja"}\n{"id":2,"eingabe":"nein","erwartet":"nein"}\n{"id":3,"eingabe":"stirb","erwartet":"stirb"}\n{"id":4,"eingabe":"ja","erwartet":"ja"}\n{"id":5,"eingabe":"nein","erwartet":"nein"}\n' > "$ATTR/stirb.jsonl"
lauf --test "$ATTR/stirb.jsonl" --vorher "http:http://127.0.0.1:$PORT4/v1#m" --zeitlimit 2 --json; rc=$?
pruefe "Server stirbt mitten im Lauf: Exit 6 (nicht 0), WARNUNG nennt Fehler, ok 2 (war rc $rc)" '[[ $rc -eq 6 ]] && grep -q "WARNUNG.*Fehler" "$ATTR/err" && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"][0]; sys.exit(0 if q[\"status\"][\"ok\"]==2 else 1)" "$ATTR/aus"'
kill "$SERVER1_PID" 2>/dev/null

# --- 7 Dateigröße: Ordner mit Hardlink-/Symlink-Dublette zählt jede Datei einmal
mkdir -p "$ATTR/modell/sub"; head -c 1000 /dev/zero > "$ATTR/modell/a.bin"; head -c 234 /dev/zero > "$ATTR/modell/sub/b.bin"
ln -s ../a.bin "$ATTR/modell/sub/zeiger.bin"
lauf --test "$ATTR/echo.jsonl" --vorher "befehl:python3 -I $ATTR/echo.py" --nachher "befehl:python3 -I $ATTR/echo.py" --groesse-nachher "$ATTR/modell" --groesse-vorher "$ATTR/modell/a.bin" --json; rc=$?
pruefe "Größe Ordner 1234 Byte / 2 Dateien, Datei 1000 Byte" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; q=json.load(open(sys.argv[1]))[\"quellen\"]; sys.exit(0 if (q[1][\"modell\"][\"byte\"],q[1][\"modell\"][\"dateien\"],q[0][\"modell\"][\"byte\"])==(1234,2,1000) else 1)" "$ATTR/aus"'

lauf --test "$ATTR/echo.jsonl" --vorher "befehl:python3 -I $ATTR/echo.py" --groesse-vorher "$ATTR/modell/a.bin" --groesse-vorher "$ATTR/modell/sub/b.bin" --groesse-vorher "$ATTR/modell/a.bin" --json; rc=$?
pruefe "mehrere Größenpfade summiert (Basis + Adapter), Dublette einmal: 1234 Byte" '[[ $rc -eq 0 ]] && python3 -I -c "import json,sys; m=json.load(open(sys.argv[1]))[\"quellen\"][0][\"modell\"]; sys.exit(0 if (m[\"byte\"],m[\"dateien\"])==(1234,2) else 1)" "$ATTR/aus"'

# --- 8 Aufruffehler
lauf "${TF[@]}" --vorher "ftp:irgendwas"; rc=$?
pruefe "unbekannte Quelle Exit 5 (war $rc)" '[[ $rc -eq 5 ]]'
lauf "${TF[@]}" --vorher "datei:$ATTR/fehlt.jsonl"; rc=$?
pruefe "fehlende Vorhersagedatei Exit 5 (war $rc)" '[[ $rc -eq 5 ]]'
lauf "${TF[@]}" --vorher "datei:$ATTR/vorh.jsonl" --groesse-vorher "$ATTR/gibtsnicht"; rc=$?
pruefe "fehlender Modellpfad Exit 5 (war $rc)" '[[ $rc -eq 5 ]]'
lauf --test "$ATTR/test.jsonl"; rc=$?
pruefe "fehlendes --vorher Exit 5, nicht 2 (war $rc)" '[[ $rc -eq 5 ]]'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
