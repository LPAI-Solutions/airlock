#!/usr/bin/env bash
# PRUEFLING: hackathon/bbh-geruest/messrahmen/vergleich.py
# Rot-Test Messrahmen mit Attrappen in mktemp: leere/kaputte Fallliste, doppelte ID,
# fehlende Datei, falsche Variante, Fehler in Variante, Sollzahlen des Beispiels.
# Aufruf: bash tests/rot_test_messrahmen.sh   (Ende: "N ok / M rot")
set -uo pipefail
GERUEST="$(cd "$(dirname "$0")/.." && pwd)"
V="$GERUEST/messrahmen/vergleich.py"
B="$GERUEST/messrahmen/beispiel"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/bbh-mess-XXXXXX")"
trap 'rm -rf -- "${ATTR:?}"' EXIT
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
lauf() { python3 "$V" --pfad "$B" --basis varianten:basis --loesung varianten:loesung "$@" > "$ATTR/aus" 2> "$ATTR/err"; }

: > "$ATTR/leer.jsonl";                        lauf --faelle "$ATTR/leer.jsonl"; rc=$?
pruefe "leere Datei Exit 2 (war $rc)" '[[ $rc -eq 2 ]] && grep -q "leer" "$ATTR/err"'
printf '\n\n// nur Kommentar\n' > "$ATTR/fast.jsonl"; lauf --faelle "$ATTR/fast.jsonl"; rc=$?
pruefe "nur Leerzeilen Exit 2 (war $rc)" '[[ $rc -eq 2 ]]'
echo '[]' > "$ATTR/leer.json";                 lauf --faelle "$ATTR/leer.json"; rc=$?
pruefe "leere JSON-Liste Exit 2 (war $rc)" '[[ $rc -eq 2 ]]'
printf '{"id":"a","eingabe":"x"}\n{kaputt\n' > "$ATTR/kaputt.jsonl"; lauf --faelle "$ATTR/kaputt.jsonl"; rc=$?
pruefe "kaputte Zeile Exit 3 mit Zeilennummer (war $rc)" '[[ $rc -eq 3 ]] && grep -q "Zeile 2" "$ATTR/err"'
printf '[{"eingabe": 1},' > "$ATTR/kaputt.json"; lauf --faelle "$ATTR/kaputt.json"; rc=$?
pruefe "kaputte JSON-Liste Exit 3 (war $rc)" '[[ $rc -eq 3 ]]'
printf '{"id":"a","eingabe":"x"}\n{"id":"a","eingabe":"y"}\n' > "$ATTR/doppelt.jsonl"; lauf --faelle "$ATTR/doppelt.jsonl"; rc=$?
pruefe "doppelte ID Exit 3 (war $rc)" '[[ $rc -eq 3 ]] && grep -q "doppelt" "$ATTR/err"'
printf '{"id":"a"}\n' > "$ATTR/ohne.jsonl";     lauf --faelle "$ATTR/ohne.jsonl"; rc=$?
pruefe "Fall ohne eingabe Exit 3 (war $rc)" '[[ $rc -eq 3 ]]'
printf '"text"\n' > "$ATTR/skalar.jsonl";       lauf --faelle "$ATTR/skalar.jsonl"; rc=$?
pruefe "Fall kein Objekt Exit 3 (war $rc)" '[[ $rc -eq 3 ]]'
lauf --faelle "$ATTR/gibt-es-nicht.jsonl"; rc=$?
pruefe "fehlende Datei Exit 3 (war $rc)" '[[ $rc -eq 3 ]]'
python3 "$V" --faelle "$B/faelle.jsonl" --pfad "$B" --basis varianten:gibtsnicht --loesung varianten:loesung > /dev/null 2> "$ATTR/err"; rc=$?
pruefe "unbekannte Funktion Exit 4 (war $rc)" '[[ $rc -eq 4 ]]'
python3 "$V" --faelle "$B/faelle.jsonl" --pfad "$B" --basis ohne_doppelpunkt --loesung varianten:loesung > /dev/null 2> "$ATTR/err"; rc=$?
pruefe "Spezifikation ohne Doppelpunkt Exit 5 (war $rc)" '[[ $rc -eq 5 ]]'

# Beispiel: Sollzahlen (Basis 1 von 6, ein Fehler in Basis; Lösung 6 von 6)
lauf --faelle "$B/faelle.jsonl" --aus "$ATTR/erg"; rc=$?
pruefe "Beispiel Exit 0 (war $rc)" '[[ $rc -eq 0 ]]'
pruefe "ergebnis.json + .md geschrieben" '[[ -s "$ATTR/erg/ergebnis.json" && -s "$ATTR/erg/ergebnis.md" ]]'
soll() { python3 -c "import json,sys; e=json.load(open(sys.argv[1])); sys.exit(0 if eval(sys.argv[2]) else 1)" "$ATTR/erg/ergebnis.json" "$1"; }
pruefe "Basis 1.0 Punkte"     'soll "e[\"basis\"][\"summe\"][\"punkte\"]==1.0"'
pruefe "Lösung 6.0 Punkte"    'soll "e[\"loesung\"][\"summe\"][\"punkte\"]==6.0"'
pruefe "Basis 1 Fehler, Lauf nicht abgebrochen" 'soll "e[\"basis\"][\"summe\"][\"fehler\"]==1 and e[\"basis\"][\"summe\"][\"faelle\"]==6"'
pruefe "paarweise 5 besser / 0 schlechter / 1 gleich" 'soll "e[\"paarweise\"]=={\"besser\":5,\"schlechter\":0,\"gleich\":1}"'
pruefe "sha256 der Fallliste stimmt" 'soll "e[\"meta\"][\"faelle_sha256\"]==\"$(python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],\"rb\").read()).hexdigest())" "$B/faelle.jsonl")\""'
pruefe "Tabelle: Quote +83.3 Pp" 'grep -q "+83.3 Pp" "$ATTR/erg/ergebnis.md"'
pruefe "Tabelle: 6 Fallzeilen" '[[ $(grep -c "^| f[0-9]" "$ATTR/erg/ergebnis.md") -eq 6 ]]'
# Bewertung "enthaelt" und Fälle ohne erwartet
printf '{"id":"x","eingabe":"Hallo Welt","erwartet":"welt"}\n{"id":"y","eingabe":"ohne Soll"}\n' > "$ATTR/e.jsonl"
python3 "$V" --faelle "$ATTR/e.jsonl" --pfad "$B" --basis builtins:str --loesung builtins:str --bewertung enthaelt --aus "$ATTR/e" > /dev/null 2>&1; rc=$?
pruefe "enthaelt: 1 bewertet, 1 nur gemessen" '[[ $rc -eq 0 ]] && python3 -c "import json,sys; e=json.load(open(sys.argv[1])); s=e[\"loesung\"][\"summe\"]; sys.exit(0 if (s[\"bewertet\"],s[\"punkte\"],s[\"faelle\"])==(1,1.0,2) else 1)" "$ATTR/e/ergebnis.json"'

python3 "$V" --faelle "$B/faelle.jsonl" > /dev/null 2>&1; rc=$?
pruefe "fehlende Pflichtargumente Exit 5, nicht 2 (war $rc)" '[[ $rc -eq 5 ]]'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
