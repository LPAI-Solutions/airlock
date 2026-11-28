# shellcheck shell=bash
# Gemeinsamer Teil aller Probeaufrufe. Wird per `source` geladen, nie direkt.
# Regeln: (1) ohne Schlüssel KEIN Netzaufruf, Abbruch mit Meldung und Exit 2;
# (2) Schlüssel nie auf der Kommandozeile von curl (Header kommen aus einer
# temporären Datei mit Modus 600), nie in der Ausgabe.
# Exit-Codes: 0 = HTTP 2xx · 2 = Schlüssel fehlt · 3 = curl fehlt · 4 = Netz/HTTP-Fehler · 5 = Aufruf falsch
#             130/143 = mit Ctrl-C/TERM abgebrochen (temporäre Dateien sind dann schon weg)
set -euo pipefail

PROBE_WURZEL="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROBE_NAME="${PROBE_NAME:-$(basename "${0}")}"

# .env lesen OHNE sie auszuführen: nur Zeilen NAME=wert, gesetzte Umgebung gewinnt.
lade_env() {
  local datei="${ENV_DATEI:-$PROBE_WURZEL/.env}" zeile name wert
  [[ -f "$datei" ]] || return 0
  while IFS= read -r zeile || [[ -n "$zeile" ]]; do
    [[ "$zeile" =~ ^[[:space:]]*([A-Z_][A-Z0-9_]*)=(.*)$ ]] || continue
    name="${BASH_REMATCH[1]}"; wert="${BASH_REMATCH[2]}"
    wert="${wert%\"}"; wert="${wert#\"}"; wert="${wert%\'}"; wert="${wert#\'}"
    [[ -n "${!name:-}" ]] || export "$name=$wert"
  done < "$datei"
}

braucht() {
  local v fehlt=0
  for v in "$@"; do
    if [[ -z "${!v:-}" ]]; then
      echo "ABBRUCH $PROBE_NAME: Umgebungsvariable $v fehlt oder ist leer — kein Netzaufruf." >&2
      fehlt=1
    fi
  done
  if (( fehlt )); then
    echo "  Eintragen in $PROBE_WURZEL/.env (Vorlage .env.beispiel); woher: docs/konten-und-schluessel.md" >&2
    exit 2
  fi
  command -v curl >/dev/null 2>&1 || { echo "ABBRUCH $PROBE_NAME: curl nicht gefunden." >&2; exit 3; }
}

# rufe METHODE URL [BODY]  — Header als Zeilen in $PROBE_KOPF (kein Pipe: rufe muss in
# der aufrufenden Shell laufen, sonst geht $PROBE_ANTWORT_DATEI verloren).
# Gibt HTTP-Status und höchstens 600 Byte der Antwort aus; mit PROBE_STILL=1 bei Erfolg
# nur den Status (für Antworten, die selbst ein Geheimnis tragen, z. B. ein Token).
# Bei HTTP-Fehler geht der Antwortanfang immer auf stderr. Die Antwort bleibt in
# $PROBE_ANTWORT_DATEI liegen; Header- und Antwortdatei räumt der Trap ab, auch bei Ctrl-C.
PROBE_KOPF_DATEI=""
PROBE_ANTWORT_DATEI=""
rufe() {
  local methode="$1" url="$2" body="${3-}" code
  PROBE_KOPF_DATEI="$(mktemp)"; PROBE_ANTWORT_DATEI="$(mktemp)"
  chmod 600 "$PROBE_KOPF_DATEI" "$PROBE_ANTWORT_DATEI"
  printf "%s\n" "${PROBE_KOPF:?rufe ohne PROBE_KOPF}" > "$PROBE_KOPF_DATEI"
  local args=(-sS --max-time "${PROBE_ZEITDECKEL:-20}" -X "$methode" -H "@$PROBE_KOPF_DATEI" -o "$PROBE_ANTWORT_DATEI" -w '%{http_code}')
  if [[ -n "$body" ]]; then args+=(--data-binary "$body"); fi
  if ! code="$(curl "${args[@]}" "$url")"; then
    raeume_kopf
    echo "FEHLER $PROBE_NAME: Netzaufruf gescheitert ($url)." >&2
    exit 4
  fi
  raeume_kopf
  echo "HTTP $code  $methode $url"
  if [[ "$code" =~ ^2 ]]; then
    if [[ "${PROBE_STILL:-0}" != 1 ]]; then head -c 600 "$PROBE_ANTWORT_DATEI"; echo; fi
    return 0
  fi
  { head -c 600 "$PROBE_ANTWORT_DATEI"; echo; echo "FEHLER $PROBE_NAME: HTTP $code."; } >&2
  exit 4
}

raeume_kopf() {
  if [[ -n "${PROBE_KOPF_DATEI:-}" && -f "$PROBE_KOPF_DATEI" ]]; then rm -f -- "${PROBE_KOPF_DATEI:?}"; fi
  PROBE_KOPF_DATEI=""
}
raeume_alles() {
  raeume_kopf
  if [[ -n "${PROBE_ANTWORT_DATEI:-}" && -f "$PROBE_ANTWORT_DATEI" ]]; then rm -f -- "${PROBE_ANTWORT_DATEI:?}"; fi
}
trap raeume_alles EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

lade_env
