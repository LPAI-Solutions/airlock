#!/usr/bin/env bash
# Probeaufruf Vonage. Standard: Kontostand lesen (kostenlos, keine SMS).
# Mit --verify-senden: startet Verify v2 per SMS an VONAGE_TEST_NUMMER. KOSTET Guthaben
# und verschickt eine echte SMS; nur bewusst aufrufen.
# Quelle (abgerufen 25.11.2026): https://developer.vonage.com/en/api/account
#   https://developer.vonage.com/en/api/verify.v2
# Auth: Basic base64(api_key:api_secret). Variablennamen: Doku nennt keine, das Gerüst nutzt
# VONAGE_API_KEY / VONAGE_API_SECRET. Nummer im E.164-Format ohne + oder 00.
PROBE_NAME=vonage
source "$(dirname "$0")/_gemeinsam.sh"
case "${1-}" in ""|--verify-senden) ;; *) echo "Aufruf: $0 [--verify-senden]" >&2; exit 5;; esac
if [[ "${1-}" == "--verify-senden" ]]; then braucht VONAGE_API_KEY VONAGE_API_SECRET VONAGE_TEST_NUMMER
else braucht VONAGE_API_KEY VONAGE_API_SECRET; fi
BASIC="$(printf '%s:%s' "$VONAGE_API_KEY" "$VONAGE_API_SECRET" | base64 | tr -d '\n')"
if [[ "${1-}" == "--verify-senden" ]]; then
  [[ "$VONAGE_TEST_NUMMER" =~ ^[1-9][0-9]{6,14}$ ]] || { echo "ABBRUCH vonage: VONAGE_TEST_NUMMER nicht E.164 ohne +." >&2; exit 5; }
  PROBE_KOPF="$(printf 'Authorization: Basic %s\nContent-Type: application/json\n' "$BASIC")"
  rufe POST "https://api.nexmo.com/v2/verify/" \
      "{\"brand\":\"Probe\",\"workflow\":[{\"channel\":\"sms\",\"to\":\"$VONAGE_TEST_NUMMER\"}]}"
else
  PROBE_KOPF="$(printf 'Authorization: Basic %s\n' "$BASIC")"
  rufe GET "https://rest.nexmo.com/account/get-balance"
fi
