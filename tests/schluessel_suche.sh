#!/usr/bin/env bash
# Sucht Schlüssel in Dateien oder in der Git-Historie. Gibt nur Fundort aus, nie den Wert.
#   bash tests/schluessel_suche.sh [PFAD]          Dateibaum (Standard: Repo-Wurzel, ohne .git/.venv)
#   bash tests/schluessel_suche.sh --verlauf       ganze Git-Historie aller Zweige (git log -p --all)
# Gesucht wird:
#   (1) die Werte geheimer Namen aus der lokalen .env (Name enthält KEY, SECRET, TOKEN, PASS, AUTH,
#       CREDENTIAL, PRIVATE, CLIENT_ID oder NUMMER; Wert ab 8 Zeichen) als feste Zeichenkette.
#       Gelesen wie app/konfig.py: CRLF, "export ", Leerzeichen um "=", Anführungszeichen, " #"-Kommentar.
#       Rahmenwerte (PORT, HOST, LOG_LEVEL, APP_NAME …) zählen nie.
#   (2) bekannte Formate: tvly-…, AIza…, AIK_CLIENT_…, PEM-Privatschlüssel, "Bearer <16+ Zeichen>";
#   (3) Zuweisungen NAME_KEY/SECRET/TOKEN = langer Wert (≥ 16 Zeichen): großgeschrieben auch ohne
#       Anführungszeichen (Shell, .env), sonst jede Schreibweise mit Anführungszeichen (api_key="…").
# Exit: 0 = nichts gefunden · 1 = Fund (Fundorte auf stdout) · 3 = Aufruf/Umgebung falsch oder Suche
#       unvollständig (Datei nicht lesbar, git-Fehler): dann gilt NICHTS als geprüft.
set -uo pipefail
WURZEL="$(cd "$(dirname "$0")/.." && pwd)"
ENVD="${ENV_DATEI:-$WURZEL/.env}"
ARBEIT="$(mktemp -d "${TMPDIR:-/tmp}/schluessel-XXXXXX")" || exit 3
trap 'rm -rf -- "${ARBEIT:?}"' EXIT
abbruch() { echo "ABBRUCH: $1 — Suche unvollständig, nichts gilt als geprüft." >&2; exit 3; }

: > "$ARBEIT/werte"
if [[ -e "$ENVD" ]]; then
  python3 -I - "$ENVD" > "$ARBEIT/werte" <<'PY' || abbruch ".env nicht lesbar ($ENVD)"
import re, sys
GEHEIM = re.compile(r"KEY|SECRET|TOKEN|PASS|AUTH|CREDENTIAL|PRIVATE|CLIENT_ID|NUMMER")
for zeile in open(sys.argv[1], encoding="utf-8", errors="replace").read().splitlines():
    z = zeile.strip()
    if z.startswith("export "):
        z = z[7:].lstrip()
    if not z or z.startswith("#") or "=" not in z:
        continue
    name, wert = (t.strip() for t in z.split("=", 1))
    if len(wert) >= 2 and wert[0] == wert[-1] and wert[0] in "\"'":
        wert = wert[1:-1]
    elif " #" in wert:
        wert = wert.split(" #", 1)[0].rstrip()
    if GEHEIM.search(name.upper()) and len(wert) >= 8:
        print(wert)
PY
fi
Q="[\"']"
M_FORM="tvly-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{20,}|AIK_CLIENT_[A-Za-z0-9]{6,}|-----BEGIN [A-Z ]*PRIVATE KEY|Bearer [A-Za-z0-9._~+/=-]{16,}|[A-Z0-9_]*(KEY|SECRET|TOKEN)[A-Z0-9_]*$Q?[[:space:]]*[:=][[:space:]]*$Q?[A-Za-z0-9_./+=-]{16,}"
M_KLEIN="[a-z0-9_]*(key|secret|token)[a-z0-9_]*$Q?[[:space:]]*[:=][[:space:]]*$Q[A-Za-z0-9_./+=-]{16,}"

fund=0
# such AUSGABE grep-Argumente…: 0 = Treffer (fund=1), 1 = keiner, sonst Abbruch (nie still durchwinken)
such() { local aus="$1"; shift; grep "$@" > "$aus"; local g=$?
  case $g in 0) fund=1; return 0;; 1) return 1;; *) abbruch "grep rc $g";; esac; }

if [[ "${1-}" == "--verlauf" ]]; then
  git -C "$WURZEL" rev-parse --git-dir >/dev/null 2>&1 || { echo "ABBRUCH: kein Git-Repo" >&2; exit 3; }
  git -C "$WURZEL" log -p --all --format='commit %h' > "$ARBEIT/verlauf" || abbruch "git log fehlgeschlagen"
  # ein Durchlauf über den Verlauf, gleich wie viele Treffer (Treffer-Datei = Zeilennummern vor dem ersten ":")
  zeige() { awk -F: 'NR==FNR{w[$1]=1; next} /^commit /{c=substr($0, 8)} (FNR in w){print "Commit " c ", Zeile " FNR " der Historie"}' - "$ARBEIT/verlauf"; }
  if [[ -s "$ARBEIT/werte" ]] && such "$ARBEIT/t1" -anF -f "$ARBEIT/werte" "$ARBEIT/verlauf"; then zeige < "$ARBEIT/t1"; fi
  if such "$ARBEIT/t2" -anE -e "$M_FORM" "$ARBEIT/verlauf"; then zeige < "$ARBEIT/t2"; fi
  if such "$ARBEIT/t3" -aniE -e "$M_KLEIN" "$ARBEIT/verlauf"; then zeige < "$ARBEIT/t3"; fi
else
  ZIEL="${1:-$WURZEL}"
  [[ -d "$ZIEL" ]] || { echo "ABBRUCH: $ZIEL ist kein Ordner" >&2; exit 3; }
  AUSS=(--exclude-dir=.git --exclude-dir=.venv --exclude-dir=__pycache__ --exclude=.env)
  if [[ -s "$ARBEIT/werte" ]] && such "$ARBEIT/t1" -rnIF "${AUSS[@]}" -f "$ARBEIT/werte" "$ZIEL"; then cut -d: -f1,2 "$ARBEIT/t1"; fi
  if such "$ARBEIT/t2" -rnIE "${AUSS[@]}" -e "$M_FORM" "$ZIEL"; then cut -d: -f1,2 "$ARBEIT/t2"; fi
  if such "$ARBEIT/t3" -rniIE "${AUSS[@]}" -e "$M_KLEIN" "$ZIEL"; then cut -d: -f1,2 "$ARBEIT/t3"; fi
  # .env: im Git-Repo nur ein Fund, wenn sie versioniert ist (lokal ist sie gewollt);
  # außerhalb von Git (z. B. Export-Staging) ist jede .env ein Fund.
  if git -C "$ZIEL" rev-parse --git-dir >/dev/null 2>&1; then
    git -C "$ZIEL" ls-files > "$ARBEIT/dateien" || abbruch "git ls-files fehlgeschlagen"
    if grep -E '(^|/)\.env(\.[^/]*)?$' "$ARBEIT/dateien" | grep -vE '(^|/)\.env\.(beispiel|example)$' > "$ARBEIT/t4"; then
      sed 's/^/versionierte .env: /' "$ARBEIT/t4"; fund=1
    fi
  else
    find "$ZIEL" \( -name .git -o -name .venv \) -prune -o \( -name '.env' -o -name '.env.*' \) ! -name '.env.beispiel' ! -name '.env.example' -print > "$ARBEIT/t4" ||
      abbruch "find fehlgeschlagen"
    if [[ -s "$ARBEIT/t4" ]]; then sed 's/^/.env-Datei: /' "$ARBEIT/t4"; fund=1; fi
  fi
fi
if (( fund )); then echo "SCHLUESSEL-FUND: siehe Fundorte oben (Wert nicht ausgegeben)."; exit 1; fi
echo "Schlüssel-Suche: 0 Funde."
exit 0
