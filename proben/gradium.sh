#!/usr/bin/env bash
# Probeaufruf Gradium (Stimme). Standard: Guthaben lesen (kein TTS-Verbrauch).
# Mit --tts: kurzer Sprachtest, schreibt ergebnisse/gradium-probe.wav (1 Credit je Zeichen).
# Quelle (abgerufen 25.11.2026): https://docs.gradium.ai/api-reference/introduction.md
#   https://docs.gradium.ai/api-reference/endpoint/get-credits.md
#   https://docs.gradium.ai/api-reference/endpoint/tts-post.md · https://docs.gradium.ai/guides/installation.md
# Basis https://api.gradium.ai/api, Header x-api-key, Variable GRADIUM_API_KEY (SDK-Doku).
PROBE_NAME=gradium
source "$(dirname "$0")/_gemeinsam.sh"
case "${1-}" in ""|--tts) ;; *) echo "Aufruf: $0 [--tts]" >&2; exit 5;; esac
braucht GRADIUM_API_KEY
if [[ "${1-}" == "--tts" ]]; then
  PROBE_KOPF="$(printf 'x-api-key: %s\nContent-Type: application/json\n' "$GRADIUM_API_KEY")"
  PROBE_STILL=1 rufe POST "https://api.gradium.ai/api/speech/tts" \
      '{"text":"Hallo Welt","voice_id":"Bla6SbVMczYnOhfK","output_format":"wav","only_audio":true}'
  mkdir -p "$PROBE_WURZEL/ergebnisse"
  mv "$PROBE_ANTWORT_DATEI" "$PROBE_WURZEL/ergebnisse/gradium-probe.wav"
  echo "OK: ergebnisse/gradium-probe.wav ($(wc -c < "$PROBE_WURZEL/ergebnisse/gradium-probe.wav") Byte)"
else
  PROBE_KOPF="$(printf 'x-api-key: %s\n' "$GRADIUM_API_KEY")"
  rufe GET "https://api.gradium.ai/api/usages/credits"
fi
