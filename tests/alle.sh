#!/usr/bin/env bash
# Alle Rot-Tests des Gerüsts. Exit 0 nur, wenn keiner rot ist (übersprungen = Exit 77 zählt nicht als rot).
# Web-Rahmen braucht PYTHON mit fastapi (sonst ./.venv/bin/python, sonst übersprungen).
set -uo pipefail
cd "$(dirname "$0")/.."
gesamt=0; zahl=0; sprung=0
for t in */rot_test_*.sh; do   # jeder Rot-Test eine Ebene tief, der gerade vorhanden ist
  [[ -f "$t" ]] || continue
  zahl=$((zahl+1))
  ausgabe="$(bash "$t" 2>&1)"; rc=$?
  printf '%-34s rc=%-3s %s\n' "$t" "$rc" "$(tail -1 <<<"$ausgabe")"
  [[ $rc -eq 77 ]] && sprung=$((sprung+1))
  if [[ $rc -ne 0 && $rc -ne 77 ]]; then gesamt=1; grep '^ROT' <<<"$ausgabe" | head -10; fi
done
if [[ $zahl -eq 0 ]]; then echo "ROT: keinen Rot-Test gefunden (*/rot_test_*.sh)"; exit 1; fi
echo "Rot-Tests gefunden: $zahl, gelaufen: $((zahl-sprung)), uebersprungen: $sprung"   # R3 Fund 5
exit $gesamt
