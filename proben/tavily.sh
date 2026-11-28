#!/usr/bin/env bash
# Probeaufruf Tavily Search API. Kostet laut Doku 1 API-Credit (Free: 1.000 je Monat).
# Quelle (abgerufen 25.11.2026): https://docs.tavily.com/documentation/api-reference/endpoint/search
#   https://docs.tavily.com/documentation/api-credits
# Endpunkt: POST https://api.tavily.com/search, Header Authorization: Bearer tvly-…
# Variablenname: Doku nennt keinen, das Gerüst nutzt TAVILY_API_KEY.
PROBE_NAME=tavily
source "$(dirname "$0")/_gemeinsam.sh"
braucht TAVILY_API_KEY
PROBE_KOPF="$(printf 'Authorization: Bearer %s\nContent-Type: application/json\n' "$TAVILY_API_KEY")"
rufe POST "https://api.tavily.com/search" '{"query": "hello world", "max_results": 1}'
