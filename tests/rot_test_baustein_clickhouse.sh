#!/usr/bin/env bash
# PRUEFLING: hackathon/bbh-geruest/app/bausteine/clickhouse.py
# PRUEFLING: hackathon/bbh-geruest/app/bausteine/_basis.py
# Rot-Test Baustein clickhouse gegen die lokale Attrappe (app/bausteine/attrappe.py, 127.0.0.1, freier Port).
# Fälle (tests/bausteine_faelle.py): Echtmodus ohne Schlüssel -> klare Meldung und KEIN Netzaufruf;
# falscher Schlüssel -> dokumentierter Fehlercode, Schlüssel nie im Text; dokumentierte Fehlerfälle; Erfolg.
# Läuft mit umgeleitetem HOME/TMPDIR in mktemp, ohne .env und ohne Partner-Variablen des Aufrufers.
# Aufruf: bash tests/rot_test_baustein_clickhouse.sh   (Ende: "N ok / M rot", Exit 1 bei rot)
set -uo pipefail
GERUEST="$(cd "$(dirname "$0")/.." && pwd)"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/bbh-baustein-clickhouse-XXXXXX")"
trap 'rm -rf -- "${ATTR:?}"' EXIT
mkdir -p "$ATTR/home" "$ATTR/tmp"
cd "$GERUEST" || exit 1
env -i PATH="$PATH" HOME="$ATTR/home" TMPDIR="$ATTR/tmp" PYTHONDONTWRITEBYTECODE=1 \
    ENV_DATEI="$ATTR/keine.env" python3 tests/bausteine_faelle.py clickhouse
