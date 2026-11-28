#!/usr/bin/env bash
# Probeaufruf Aikido Security REST API (nur lesen): Token holen, Code-Repos auflisten.
# Quelle (abgerufen 25.11.2026): https://apidocs.aikido.dev/reference/authorization.md
#   https://apidocs.aikido.dev/reference/getaccesstoken.md · https://apidocs.aikido.dev/reference/listcoderepos.md
# OAuth client_credentials: Basic base64(client_id:client_secret) an /api/oauth/token,
# dann Bearer an /api/public/v1/repositories/code (Scope repositories:read).
# Doku-Widerspruch: eine Seite nennt app.aikido.io statt .dev; überschreibbar mit AIKIDO_BASIS.
# Für den Repo-Scan selbst reicht GitHub verbinden (ohne API); diese Probe prüft nur den Schlüssel.
PROBE_NAME=aikido
source "$(dirname "$0")/_gemeinsam.sh"
braucht AIKIDO_CLIENT_ID AIKIDO_CLIENT_SECRET
BASIS="${AIKIDO_BASIS:-https://app.aikido.dev}"
BASIC="$(printf '%s:%s' "$AIKIDO_CLIENT_ID" "$AIKIDO_CLIENT_SECRET" | base64 | tr -d '\n')"
PROBE_KOPF="$(printf 'Authorization: Basic %s\nContent-Type: application/json\n' "$BASIC")"
PROBE_STILL=1 rufe POST "$BASIS/api/oauth/token" '{"grant_type":"client_credentials"}'   # Antwort = Token, nie ausgeben
TOKEN="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["access_token"])' "$PROBE_ANTWORT_DATEI")"
rm -f -- "${PROBE_ANTWORT_DATEI:?}"
echo "Token erhalten (${#TOKEN} Zeichen, nicht ausgegeben)."
PROBE_KOPF="$(printf 'Authorization: Bearer %s\n' "$TOKEN")"
rufe GET "$BASIS/api/public/v1/repositories/code?per_page=10"
