#!/usr/bin/env bash
# Probeaufruf Google Gemini API (Hallo Welt). Gerüst, keine Fachlogik.
# Quelle (abgerufen 25.11.2026): https://aistudio.google.com/docs/get-started
#   https://aistudio.google.com/docs/text-generation · https://aistudio.google.com/docs/pricing
# Endpunkt laut Doku: POST https://generativelanguage.googleapis.com/v1beta/interactions
#   Header x-goog-api-key, Api-Revision 2026-05-20. Free Tier: Eingaben dienen der
#   Produktverbesserung, deshalb nur synthetische Daten senden.
# Aufruf: bash proben/gemini.sh   (Modell über GEMINI_MODELL, Standard gemini-4-hydrogen)
PROBE_NAME=gemini
source "$(dirname "$0")/_gemeinsam.sh"
braucht GEMINI_API_KEY
MODELL="${GEMINI_MODELL:-gemini-4-hydrogen}"
PROBE_KOPF="$(printf 'x-goog-api-key: %s\nContent-Type: application/json\nApi-Revision: 2026-05-20\n' "$GEMINI_API_KEY")"
rufe POST "https://generativelanguage.googleapis.com/v1beta/interactions" \
    "{\"model\": \"$MODELL\", \"input\": \"Antworte nur mit: Hallo Welt\"}"
