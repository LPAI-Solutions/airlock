#!/usr/bin/env bash
# Probeaufruf Distil Labs (nur lesen: Datasets auflisten).
# Quelle (abgerufen 25.11.2026): https://www.distillabs.ai/docs/getting-started/authentication/
#   https://www.distillabs.ai/docs/reference/api/ · https://www.distillabs.ai/pricing
# Distil Labs hat laut Doku KEINEN festen API-Schlüssel: die CLI hält eine Sitzung
# (distil auth), "distil access-token" gibt ein kurzlebiges Token aus. Vor der Probe:
#   export DISTIL_ACCESS_TOKEN="$(distil access-token)"
# Basis https://api.distillabs.ai (überschreibbar mit DL_PLATFORM_URL, wie in der Doku).
PROBE_NAME=distil
source "$(dirname "$0")/_gemeinsam.sh"
braucht DISTIL_ACCESS_TOKEN
BASIS="${DL_PLATFORM_URL:-https://api.distillabs.ai}"
PROBE_KOPF="$(printf 'Authorization: Bearer %s\n' "$DISTIL_ACCESS_TOKEN")"
rufe GET "$BASIS/datasets"
