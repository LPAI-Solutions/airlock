#!/usr/bin/env bash
# PRUEFLING: hackathon/bbh-geruest/proben/_gemeinsam.sh
# Rot-Test der sechs Probeaufrufe, komplett mit Attrappen (kein Netz):
#  A  ohne Schlüssel (keine .env)          -> Exit 2, Meldung "ABBRUCH … fehlt", curl NIE aufgerufen
#  B  .env aus .env.beispiel (leere Werte) -> Exit 2, curl nie aufgerufen
#  C  Attrappen-Schlüssel, curl-Attrappe   -> Exit 0, curl genau erreicht, Schlüssel NICHT in argv, aber im Header
#  D  .env mit $(…)                        -> wird nicht ausgeführt
#  E  Abbruch per TERM/INT während curl    -> Exit 143/130, keine Datei mit Schlüssel bleibt im TMPDIR
#  F  HTTP-Fehler                          -> Exit 4, Antwortanfang auf stderr; Aikido-Token nie in der Ausgabe
# Aufruf: bash tests/rot_test_proben.sh   (Ende: "N ok / M rot", Exit 1 bei rot)
set -uo pipefail
GERUEST="$(cd "$(dirname "$0")/.." && pwd)"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/bbh-proben-XXXXXX")"
trap 'rm -rf -- "${ATTR:?}"' EXIT
mkdir -p "$ATTR/bin" "$ATTR/home"
SCHLUESSEL="ATTRAPPE-SCHLUESSEL-7f3a"

# curl-Attrappe: protokolliert argv, prüft Header-Datei, schreibt Fake-Antwort, meldet 200.
cat > "$ATTR/bin/curl" <<'STUB'
#!/usr/bin/env bash
printf 'ARGV %s\n' "$*" >> "$CURL_LOG"
url="${*: -1}"; aus=""; while [[ $# -gt 0 ]]; do
  case "$1" in
    -o) aus="$2"; shift ;;
    -H) if [[ "$2" == @* ]]; then grep -q "$PRUEF_SCHLUESSEL" "${2#@}" && echo "KOPF-MIT-SCHLUESSEL" >> "$CURL_LOG"; fi; shift ;;
  esac; shift
done
[[ -n "${CURL_SCHLAF:-}" ]] && sleep "$CURL_SCHLAF"
if [[ -n "$aus" ]]; then
  case "$url" in */oauth/token) printf '{"access_token":"attrappe-token","fehlertext":"attrappe-fehlerdetail"}' ;;
                 *) printf '{"daten":"attrappe-liste","fehlertext":"attrappe-fehlerdetail"}' ;; esac > "$aus"
fi
printf '%s' "${CURL_CODE:-200}"
STUB
chmod +x "$ATTR/bin/curl"

ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }

PROBEN=(gemini tavily gradium distil vonage aikido)
lauf() { # lauf NAME ENVDATEI [VAR=WERT…]
  local name="$1" envd="$2"; shift 2
  : > "$ATTR/curl.log"
  env -i PATH="$ATTR/bin:/usr/bin:/bin" HOME="$ATTR/home" TMPDIR="$ATTR" \
      CURL_LOG="$ATTR/curl.log" PRUEF_SCHLUESSEL="$SCHLUESSEL" ENV_DATEI="$envd" "$@" \
      bash "$GERUEST/proben/$name.sh" > "$ATTR/aus" 2> "$ATTR/err"
}

# A: keine .env
for p in "${PROBEN[@]}"; do
  lauf "$p" "$ATTR/gibt-es-nicht"; rc=$?
  pruefe "A $p Exit 2 (war $rc)" '[[ $rc -eq 2 ]]'
  pruefe "A $p Meldung" 'grep -q "ABBRUCH $p: Umgebungsvariable .* fehlt" "$ATTR/err"'
  pruefe "A $p kein curl" '[[ ! -s "$ATTR/curl.log" ]]'
done

# B: .env aus der Vorlage (alle Werte leer)
for p in "${PROBEN[@]}"; do
  lauf "$p" "$GERUEST/.env.beispiel"; rc=$?
  pruefe "B $p Exit 2 (war $rc)" '[[ $rc -eq 2 ]]'
  pruefe "B $p kein curl" '[[ ! -s "$ATTR/curl.log" ]]'
done

# C: Attrappen-Schlüssel für alle Variablen
cat > "$ATTR/env.voll" <<EOF
GEMINI_API_KEY=$SCHLUESSEL
TAVILY_API_KEY=$SCHLUESSEL
GRADIUM_API_KEY=$SCHLUESSEL
DISTIL_ACCESS_TOKEN=$SCHLUESSEL
VONAGE_API_KEY=$SCHLUESSEL
VONAGE_API_SECRET=geheim
AIKIDO_CLIENT_ID=$SCHLUESSEL
AIKIDO_CLIENT_SECRET=geheim
EOF
for p in "${PROBEN[@]}"; do
  lauf "$p" "$ATTR/env.voll"; rc=$?
  pruefe "C $p Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
  pruefe "C $p curl erreicht" 'grep -q "^ARGV" "$ATTR/curl.log"'
  pruefe "C $p Schlüssel nicht in argv" '! grep "^ARGV" "$ATTR/curl.log" | grep -q "$SCHLUESSEL"'
  pruefe "C $p Schlüssel nicht in Ausgabe" '! grep -q "$SCHLUESSEL" "$ATTR/aus" "$ATTR/err"'
  case "$p" in vonage|aikido) ;; *) pruefe "C $p Header trägt Schlüssel" 'grep -q KOPF-MIT-SCHLUESSEL "$ATTR/curl.log"';; esac
done
# Basic-Auth-Proben: Header trägt base64(key:secret)
SCHLUESSEL_B64="$(printf '%s:geheim' "$SCHLUESSEL" | base64 | tr -d '\n')"
for p in vonage aikido; do
  lauf "$p" "$ATTR/env.voll" PRUEF_SCHLUESSEL="$SCHLUESSEL_B64"; rc=$?
  pruefe "C $p Basic-Header trägt key:secret" 'grep -q KOPF-MIT-SCHLUESSEL "$ATTR/curl.log"'
done
# C2: Vonage-Verify ohne Testnummer bricht vor dem Netz ab
: > "$ATTR/curl.log"
env -i PATH="$ATTR/bin:/usr/bin:/bin" HOME="$ATTR/home" CURL_LOG="$ATTR/curl.log" PRUEF_SCHLUESSEL=x \
  ENV_DATEI="$ATTR/env.voll" bash "$GERUEST/proben/vonage.sh" --verify-senden > /dev/null 2> "$ATTR/err"; rc=$?
pruefe "C2 vonage --verify-senden ohne Nummer Exit 2 (war $rc)" '[[ $rc -eq 2 ]]'
pruefe "C2 vonage --verify-senden ohne Nummer kein curl" '[[ ! -s "$ATTR/curl.log" ]]'

# C3: Aikido-Token (Antwort des Token-Aufrufs) nie in der Ausgabe
lauf aikido "$ATTR/env.voll"
pruefe "C3 aikido Token nicht in Ausgabe" '! grep -q attrappe-token "$ATTR/aus" "$ATTR/err"'

# E: Abbruch während curl läuft -> temporäre Dateien weg
abbruch() { # abbruch SIGNAL ERWARTETER_EXIT
  rm -rf -- "${ATTR:?}/tmpE"; mkdir -p "$ATTR/tmpE"; : > "$ATTR/curl.log"
  env -i PATH="$ATTR/bin:/usr/bin:/bin" HOME="$ATTR/home" TMPDIR="$ATTR/tmpE" CURL_SCHLAF=2 \
      CURL_LOG="$ATTR/curl.log" PRUEF_SCHLUESSEL="$SCHLUESSEL" ENV_DATEI="$ATTR/env.voll" \
      bash "$GERUEST/proben/gemini.sh" > /dev/null 2>&1 &
  local pid=$! erw="$2"
  for _ in $(seq 1 40); do grep -q '^ARGV' "$ATTR/curl.log" 2>/dev/null && break; sleep 0.1; done
  kill -"$1" "$pid"; wait "$pid"; rc=$?
  pruefe "E $1: Exit $erw (war $rc)" '[[ $rc -eq $erw ]]'
  pruefe "E $1: kein Schlüssel im TMPDIR" '! grep -rqF "$SCHLUESSEL" "$ATTR/tmpE"'
  pruefe "E $1: TMPDIR leer" '[[ -z "$(ls -A "$ATTR/tmpE")" ]]'
}
abbruch TERM 143
# INT: nicht-interaktive bash startet Hintergrundjobs mit ignoriertem SIGINT; mit set -m bekommt
# der Job eine eigene Prozessgruppe und SIGINT wird zugestellt (wie Ctrl-C im Vordergrund).
set -m; abbruch INT 130; set +m

# F: HTTP-Fehler
lauf tavily "$ATTR/env.voll" CURL_CODE=401; rc=$?
pruefe "F HTTP 401 Exit 4 (war $rc)" '[[ $rc -eq 4 ]]'
pruefe "F Fehlertext auf stderr" 'grep -q attrappe-fehlerdetail "$ATTR/err" && grep -q "HTTP 401" "$ATTR/err"'
lauf aikido "$ATTR/env.voll" CURL_CODE=401; rc=$?
pruefe "F aikido 401 Exit 4 mit Fehlertext (war $rc)" '[[ $rc -eq 4 ]] && grep -q attrappe-fehlerdetail "$ATTR/err"'

# D: .env wird gelesen, nicht ausgeführt
printf 'GEMINI_API_KEY=$(touch %s/ausgefuehrt)\n' "$ATTR" > "$ATTR/env.boese"
lauf gemini "$ATTR/env.boese"
pruefe "D .env nicht ausgeführt" '[[ ! -e "$ATTR/ausgefuehrt" ]]'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
