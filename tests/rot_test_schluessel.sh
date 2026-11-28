#!/usr/bin/env bash
# PRUEFLING: hackathon/bbh-geruest/tests/schluessel_suche.sh
# Rot-Test der Schlüssel-Suche, nur in mktemp mit umgeleitetem HOME. Fälle: sauberer Baum -> 0;
# bekanntes Format, lange Zuweisung, Wert der lokalen .env -> 1 (Wert nie in der Ausgabe);
# versionierte .env -> 1, nur lokale .env -> 0; .env außerhalb von Git -> 1; Verlauf mit später
# entferntem Schlüssel -> 1, sauberer Verlauf -> 0; falscher Pfad -> 3.
# Attrappen werden zur Laufzeit zusammengesetzt, damit die Suche diese Datei selbst nicht trifft.
# Aufruf: bash tests/rot_test_schluessel.sh   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")" && pwd)"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/bbh-schluessel-XXXXXX")"
trap 'rm -rf -- "${ATTR:?}"' EXIT
export HOME="$ATTR/home" GIT_CONFIG_NOSYSTEM=1; mkdir -p "$HOME"
printf '[user]\n\tname = Attrappe\n\temail = attrappe@example.invalid\n' > "$HOME/.gitconfig"
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }

# Prüfling in ein Attrappen-Repo kopieren: R/tests/schluessel_suche.sh, R/.env, R/app/
R="$ATTR/repo"; mkdir -p "$R/tests" "$R/app"
cp "$HIER/schluessel_suche.sh" "$R/tests/"
ENVWERT="Wq""4nB8kZ3sY6"            # 12 Zeichen, kein bekanntes Format
printf 'VONAGE_API_SECRET=%s\nKURZ=abc\n' "$ENVWERT" > "$R/.env"
printf 'print("hallo")\n' > "$R/app/main.py"
printf '.env\n' > "$R/.gitignore"
git -C "$R" init -q && git -C "$R" add -A && git -C "$R" commit -q -m eins
mkdir "$ATTR/tmp"
S() { TMPDIR="$ATTR/tmp" ENV_DATEI="$R/.env" bash "$R/tests/schluessel_suche.sh" "$@" > "$ATTR/aus" 2>&1; }

S; rc=$?
pruefe "sauberer Baum, .env nur lokal -> 0 (war $rc)" '[[ $rc -eq 0 ]]'
S --verlauf; rc=$?
pruefe "sauberer Verlauf -> 0 (war $rc)" '[[ $rc -eq 0 ]]'

fall() {  # $1 Name, $2 Inhalt
  printf '%s\n' "$2" > "$R/app/geheim.py"
  S; rc=$?
  pruefe "$1 -> 1 mit Fundort, ohne Wert (war $rc)" '[[ $rc -eq 1 ]] && grep -q "app/geheim.py:1" "$ATTR/aus" && ! grep -qF "$ENVWERT" "$ATTR/aus" && ! grep -q "8f3k2m9x" "$ATTR/aus"'
}
fall "tvly-Format" "X = \"tvly""-ATTRAPPE1234567890\""
fall "AIza-Format" "X = \"AI""za$(printf 'A%.0s' $(seq 1 30))\""
fall "Zuweisung GRADIUM_API_KEY" "GRADIUM_API""_KEY = \"gd_live_8f3k2m9x7q1w5e4r\""
fall "Wert der lokalen .env" "SECRET = \"$ENVWERT\""
printf 'GRADIUM_API''_KEY = "kurz"\n' > "$R/app/geheim.py"
S; rc=$?
pruefe "kurze Zuweisung (unter 16 Zeichen) -> 0 (war $rc)" '[[ $rc -eq 0 ]]'
printf 'X = 1\n' > "$R/app/geheim.py"

# Schlüssel kommt in den Verlauf und wird wieder entfernt -> Baum 0, Verlauf 1
printf 'K = "%s"\n' "$ENVWERT" > "$R/app/alt.py"
git -C "$R" add -A && git -C "$R" commit -q -m zwei
printf 'K = 0\n' > "$R/app/alt.py"
git -C "$R" add -A && git -C "$R" commit -q -m drei
S; rc=$?
pruefe "Baum nach Entfernen -> 0 (war $rc)" '[[ $rc -eq 0 ]]'
S --verlauf; rc=$?
pruefe "Verlauf mit entferntem Schlüssel -> 1, Commit genannt, ohne Wert (war $rc)" '[[ $rc -eq 1 ]] && grep -q "^Commit $(git -C "$R" rev-parse --short HEAD~1)" "$ATTR/aus" && ! grep -qF "$ENVWERT" "$ATTR/aus"'

# versionierte .env -> 1
git -C "$R" add -f .env && git -C "$R" commit -q -m vier
S; rc=$?
pruefe "versionierte .env -> 1 (war $rc)" '[[ $rc -eq 1 ]] && grep -q "versionierte .env" "$ATTR/aus"'

# außerhalb von Git: jede .env ist ein Fund, .env.beispiel nicht
O="$ATTR/ohne-git"; mkdir -p "$O"; printf 'A=1\n' > "$O/.env.beispiel"
S "$O"; rc=$?
pruefe "Ordner ohne Git, nur .env.beispiel -> 0 (war $rc)" '[[ $rc -eq 0 ]]'
printf 'A=1\n' > "$O/.env"
S "$O"; rc=$?
pruefe "Ordner ohne Git mit .env -> 1 (war $rc)" '[[ $rc -eq 1 ]] && grep -q ".env-Datei" "$ATTR/aus"'

# .env = Vorlage mit einem gesetzten Schlüssel: Rahmenwerte (HOST, APP_NAME) zählen nie (R2-Nr. 1)
V="$ATTR/vorlage"; mkdir -p "$V/tests" "$V/app"; cp "$HIER/schluessel_suche.sh" "$V/tests/"
cp "$HIER/../.env.beispiel" "$V/.env.beispiel"
sed "s/^GEMINI_API_KEY=\$/GEMINI_API_KEY=$ENVWERT/" "$V/.env.beispiel" > "$V/.env"
printf 'HOST = "127.0.0.1"\nNAME = "Projektname"\n' > "$V/app/main.py"
printf '.env\n' > "$V/.gitignore"
git -C "$V" init -q && git -C "$V" add -A && git -C "$V" commit -q -m vorlage
# Standardpfad der .env (ohne ENV_DATEI), Baum und Verlauf
SV() { TMPDIR="$ATTR/tmp" bash "$V/tests/schluessel_suche.sh" "$@" > "$ATTR/aus" 2>&1; }
SV; rc=$?
pruefe "Vorlage-.env mit Schlüssel, Standardpfad: Baum 0 (war $rc)" '[[ $rc -eq 0 ]]'
SV --verlauf; rc=$?
pruefe "Vorlage-.env mit Schlüssel, Standardpfad: Verlauf 0 (war $rc)" '[[ $rc -eq 0 ]]'
printf 'k = "%s"\n' "$ENVWERT" > "$V/app/zz.py"
SV; rc=$?
pruefe "Schlüssel aus Standard-.env im Code -> 1 (war $rc)" '[[ $rc -eq 1 ]] && grep -q "app/zz.py:1" "$ATTR/aus"'
# Schlüssel nur auf einem nicht ausgecheckten Nebenzweig -> Verlauf 1 (git log --all)
git -C "$V" checkout -q -b neben && git -C "$V" add -A && git -C "$V" commit -q -m neben && git -C "$V" checkout -q -
SV --verlauf; rc=$?
pruefe "Schlüssel nur auf Nebenzweig -> Verlauf 1 (war $rc)" '[[ $rc -eq 1 ]]'

# .env-Schreibweisen wie app/konfig.py sie annimmt (R2-Nr. 2): je Schreibweise muss der Wert gefunden werden
printf 'k = "%s"\n' "$ENVWERT" > "$R/app/geheim.py"
envfall() {  # $1 Name, $2 .env-Zeile (printf-Format, %s = Wert)
  printf "$2" "$ENVWERT" > "$ATTR/env-fall"
  TMPDIR="$ATTR/tmp" ENV_DATEI="$ATTR/env-fall" bash "$R/tests/schluessel_suche.sh" "$R/app" > "$ATTR/aus" 2>&1; rc=$?
  pruefe ".env $1 -> 1 (war $rc)" '[[ $rc -eq 1 ]] && grep -q "geheim.py:1" "$ATTR/aus"'
}
envfall "CRLF" 'GEMINI_API_KEY=%s\r\n'
envfall "export davor" 'export GEMINI_API_KEY=%s\n'
envfall "Leerzeichen um =" 'GEMINI_API_KEY = %s\n'
envfall "Kommentar dahinter" 'GEMINI_API_KEY=%s  # vom 28.\n'
envfall "doppelte Anführungszeichen" 'GEMINI_API_KEY="%s"\n'
envfall "einfache Anführungszeichen" "GEMINI_API_KEY='%s'\n"
printf 'X = 1\n' > "$R/app/geheim.py"

# weitere Schreibweisen im Code ohne .env (R2-Nr. 2)
L="$ATTR/leer.env"; : > "$L"
codefall() {  # $1 Name, $2 Inhalt
  printf '%s\n' "$2" > "$R/app/geheim.py"
  TMPDIR="$ATTR/tmp" ENV_DATEI="$L" bash "$R/tests/schluessel_suche.sh" "$R/app" > "$ATTR/aus" 2>&1; rc=$?
  pruefe "Code $1 -> 1 (war $rc)" '[[ $rc -eq 1 ]] && ! grep -q "8f3k2m9x" "$ATTR/aus"'
}
G="gd_live_""8f3k2m9x7q1w5e4r6t"
codefall "api_key=\"…\" klein" "client = Gradium(api""_key=\"$G\")"
codefall "export ohne Anführungszeichen" "export GRADIUM_API""_KEY=$G"
codefall "Bearer-Header" "headers = {\"Authorization\": \"Bea""rer $G\"}"
printf 'X = 1\n' > "$R/app/geheim.py"

# nicht lesbare Datei: nie still "0 Funde" (R2-Nr. 3); nur prüfbar ohne root
U="$ATTR/unlesbar"; mkdir -p "$U"; printf 'X = "%s"\n' "tvly""-ATTRAPPE1234567890" > "$U/a.py"; printf 'x\n' > "$U/b.txt"; chmod 000 "$U/b.txt"
if [[ -r "$U/b.txt" ]]; then echo "HINWEIS: läuft als root, Lesefehler-Fall übersprungen"; else
  TMPDIR="$ATTR/tmp" ENV_DATEI="$L" bash "$R/tests/schluessel_suche.sh" "$U" > "$ATTR/aus" 2>&1; rc=$?
  pruefe "nicht lesbare Datei -> 3, nie 0 Funde (war $rc)" '[[ $rc -eq 3 ]] && ! grep -q "0 Funde" "$ATTR/aus"'
fi
chmod 644 "$U/b.txt"

# Aufruffehler
S "$ATTR/gibt-es-nicht"; rc=$?
pruefe "falscher Pfad -> 3 (war $rc)" '[[ $rc -eq 3 ]]'
pruefe "kein Arbeitsordner-Rest im TMPDIR" '[[ -z "$(ls -A "$ATTR/tmp")" ]]'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
