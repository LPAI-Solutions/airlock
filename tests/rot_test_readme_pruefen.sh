#!/usr/bin/env bash
# PRUEFLING: hackathon/bbh-geruest/tests/readme_pruefen.py
# Rot-Test der README-Pruefung vor der Abgabe: Restplatzhalter und fehlende lokale Link-Ziele, mit Attrappen. Ende: "N ok / M rot".
set -uo pipefail
GERUEST="$(cd "$(dirname "$0")/.." && pwd)"
PRUEF="$GERUEST/tests/readme_pruefen.py"
ATTR="$(mktemp -d "${TMPDIR:-/tmp}/bbh-readme-XXXXXX")"
trap 'rm -rf -- "${ATTR:?}"' EXIT
export GIT_CEILING_DIRECTORIES="$(dirname "$ATTR")"   # liegt TMPDIR in einem git-Baum, gilt der nicht fuer die Attrappen (R3 Fund 3)
ok=0; rot=0
pruefe() { if eval "$2"; then ok=$((ok+1)); else rot=$((rot+1)); echo "ROT: $1"; fi; }
lauf() { python3 "$PRUEF" --ohne-pflicht "$@" > "$ATTR/aus" 2>&1; echo $? > "$ATTR/rc"; }
rc() { cat "$ATTR/rc"; }

# 1 sauberes README: Exit 0, 0 Funde
mkdir -p "$ATTR/gut/docs"; : > "$ATTR/gut/docs/bild.png"
cat > "$ATTR/gut/README.md" <<'MD'
# Speichenwerk
Siehe [Doku](https://example.invalid) und ![Bild](docs/bild.png), Anker [oben](#speichenwerk).
- [x] erledigt
- [ ] offen ist kein Platzhalter
Start mit `./start.sh [PORT]` (Klammer im Inline-Code zaehlt nicht).
MD
lauf "$ATTR/gut/README.md"; pruefe "sauber -> Exit 0" '[[ $(rc) == 0 ]]'
pruefe "sauber -> 0 Funde" 'grep -q "^README-Pruefung: 0 Funde" "$ATTR/aus"'

# 2 Restplatzhalter in Ueberschrift, Tabelle und Code-Block (Klon-Zeile!)
mkdir -p "$ATTR/rest"
cat > "$ATTR/rest/README.md" <<'MD'
# [Projektname]
| Was | Link |
|---|---|
| [Partnertechnik 1] | [Link] |
```bash
git clone https://github.com/[konto]/[repo].git
```
MD
lauf "$ATTR/rest/README.md"; pruefe "Rest -> Exit 1" '[[ $(rc) == 1 ]]'
pruefe "Rest -> 5 Funde" 'grep -q "^README-Pruefung: 5 Funde" "$ATTR/aus"'
pruefe "Klon-Zeile im Code-Block gefunden" 'grep -q "Zeile 6: Platzhalter \[konto\]" "$ATTR/aus"'
pruefe "Ueberschrift gefunden" 'grep -q "Zeile 1: Platzhalter \[Projektname\]" "$ATTR/aus"'

# 3 fehlendes lokales Ziel (Screenshot nie gemacht), vorhandenes Ziel ohne Fund
mkdir -p "$ATTR/bild/docs"; : > "$ATTR/bild/docs/da.md"
printf '# X\n![Screenshot](docs/screenshot.png)\nMehr in [da](docs/da.md#teil) und [weg](docs/weg.md#teil), Post an [uns](mailto:team@example.invalid).\n' > "$ATTR/bild/README.md"
lauf "$ATTR/bild/README.md"; pruefe "Ziel fehlt -> Exit 1" '[[ $(rc) == 1 ]]'
pruefe "Screenshot fehlt gemeldet" 'grep -q "Zeile 2: Ziel fehlt docs/screenshot.png" "$ATTR/aus"'
pruefe "Anker abgetrennt, weg.md gemeldet" 'grep -qx "Zeile 3: Ziel fehlt docs/weg.md" "$ATTR/aus"'
pruefe "vorhandenes Ziel mit Anker und mailto nicht gemeldet" '! grep -qE "da.md|mailto|example" "$ATTR/aus" && grep -q "^README-Pruefung: 2 Funde" "$ATTR/aus"'

# 4 Rand: README fehlt -> Exit 3; ohne Argument nimmt es README.md neben tests/ (Kopie des Werkzeugs, nie das echte README:
#   ein fertig ausgefuelltes Projekt-README darf alle.sh nicht rot machen, Gauntlet R1 Fund 1)
lauf "$ATTR/gibtsnicht/README.md"; pruefe "fehlt -> Exit 3" '[[ $(rc) == 3 ]]'
mkdir -p "$ATTR/kopie/tests"; cp "$PRUEF" "$ATTR/kopie/tests/"; printf '# [Projektname]\n' > "$ATTR/kopie/README.md"
( cd "$ATTR" && python3 "$ATTR/kopie/tests/readme_pruefen.py" > "$ATTR/aus2" 2>&1 ); r=$?
pruefe "Standard = README neben tests/ -> Exit 1 mit [Projektname]" '[[ $r == 1 ]] && grep -qx "Zeile 1: Platzhalter \[Projektname\]" "$ATTR/aus2"'

# 5 keine Fehlalarme: %20, <spitz>, /Wurzelpfad, \[, Referenz-Link, Fussnote, nummerierte Aufgabe, ~~~-Block ohne Rest
mkdir -p "$ATTR/fein/docs"; : > "$ATTR/fein/docs/Bild 1.png"
cat > "$ATTR/fein/README.md" <<'MD'
# Fein
![a](docs/Bild%201.png) ![b](<docs/Bild 1.png> "Titel") ![c](/docs/Bild%201.png)
Absichtlich \[eckig\], siehe [Doku][d] und Fussnote[^1].
1. [ ] nummeriert offen
2. [x] nummeriert erledigt
~~~
kein Rest hier
~~~
[d]: docs/Bild%201.png
[^1]: Fussnotentext
MD
lauf "$ATTR/fein/README.md"; pruefe "fein -> Exit 0, 0 Funde" '[[ $(rc) == 0 ]] && grep -q "^README-Pruefung: 0 Funde" "$ATTR/aus"'
# 6 Referenz-Definition mit fehlendem Ziel, Platzhalter im ~~~-Block, Haken mitten im Satz ist Platzhalter
printf '# Y\nSiehe [Bild][s].\n[s]: docs/fehlt.png\n~~~\ngit clone https://x.invalid/[konto].git\n~~~\nText [ ] mitten\n' > "$ATTR/fein/README2.md"
lauf "$ATTR/fein/README2.md"
pruefe "Ref-Definition Ziel fehlt" 'grep -qx "Zeile 3: Ziel fehlt docs/fehlt.png" "$ATTR/aus"'
pruefe "~~~-Block geprueft" 'grep -qx "Zeile 5: Platzhalter \[konto\]" "$ATTR/aus"'
pruefe "Haken mitten im Satz = Platzhalter" 'grep -qx "Zeile 7: Platzhalter \[ \]" "$ATTR/aus" && grep -q "^README-Pruefung: 3 Funde" "$ATTR/aus"'

# 7 im git-Repo zaehlt nur, was GitHub zeigt (Gauntlet R2 Fund 1): Screenshot ohne git add, gitignorierter
#   Ordner, <img src> auf fehlende Datei. Getrackte Datei, getrackter Ordner und <img> auf getrackte Datei ohne Fund.
G="$ATTR/repo"; mkdir -p "$G/docs" "$G/ergebnisse"
: > "$G/docs/da.png"; : > "$G/docs/nur.png"; : > "$G/ergebnisse/vergleich.md"; printf 'ergebnisse/\n' > "$G/.gitignore"
cat > "$G/README.md" <<'MD'
# Repo
![Da](docs/da.png) und [Ordner](docs/) und <img src="docs/da.png" width="600">
![Vergessen](docs/nur.png)
Ergebnis: [Tabelle](ergebnisse/vergleich.md)
<img src="docs/fehlt.png" width="600">
<img src='docs/nur.png' width='600'>
MD
GIT_CONFIG_GLOBAL=/dev/null git -C "$G" init -q && git -C "$G" add .gitignore README.md docs/da.png
lauf "$G/README.md"
pruefe "git: nicht getrackter Screenshot gemeldet" 'grep -qx "Zeile 3: Ziel nicht in git docs/nur.png" "$ATTR/aus"'
pruefe "git: gitignoriertes Ziel gemeldet" 'grep -qx "Zeile 4: Ziel nicht in git ergebnisse/vergleich.md" "$ATTR/aus"'
pruefe "<img src> auf fehlende Datei gemeldet" 'grep -qx "Zeile 5: Ziel fehlt docs/fehlt.png" "$ATTR/aus"'
pruefe "src mit einfachen Anfuehrungszeichen geprueft" 'grep -qx "Zeile 6: Ziel nicht in git docs/nur.png" "$ATTR/aus"'
pruefe "git: getrackt ohne Fund, genau 4 Funde" '! grep -q "Zeile 2:" "$ATTR/aus" && grep -q "^README-Pruefung: 4 Funde" "$ATTR/aus"'

# 8 Code-Bloecke: echter Code mit eckigen Klammern ist kein Platzhalter, Wort-Platzhalter bleiben (Gauntlet R2 Fund 2)
cat > "$ATTR/code.md" <<'MD'
# Code
```bash
curl -s localhost:8000/api/tagesliste -d '{"meldungen": ["a", "b"]}'
python3 -c "import sys; print(sys.argv[1])"
if [ -z "$X" ]; then echo leer; fi
if [[ -n "$X" ]]; then echo voll; fi
```
```python
erste = faelle[0]
paar = [a, b]
```
```bash
git clone https://github.com/[konto]/[repo].git
bash proben/[partner].sh --basis [modul:funktion]
```
MD
lauf "$ATTR/code.md"
pruefe "Code im Block: keine Funde in Zeilen 3-10" '! grep -qE "^Zeile ([3-9]|10):" "$ATTR/aus"'
pruefe "Klon-Zeile und Wort-Platzhalter im Block: 4 Funde" 'grep -qx "Zeile 13: Platzhalter \[konto\]" "$ATTR/aus" && grep -qx "Zeile 14: Platzhalter \[modul:funktion\]" "$ATTR/aus" && grep -q "^README-Pruefung: 4 Funde" "$ATTR/aus"'

# 9 Referenz-Links nur mit Definition (Gauntlet R2 Fund 3): [a][b] ohne Definition = Rest, Kurzform [Doku] mit Definition = Link
cat > "$ATTR/fein/ref.md" <<'MD'
# Ref
Zwei Reste [Name][Rolle] direkt nebeneinander
Leer verwiesen [Text][nirgends]
Siehe [Doku] fuer Details und [Doku][] sowie [Bild][D].
Definiert vorn, hinten nicht: [Doku][fehlt]
[doku]: docs/Bild%201.png
[d]: docs/Bild%201.png
MD
lauf "$ATTR/fein/ref.md"
pruefe "[a][b] ohne Definition: beide gemeldet" 'grep -qx "Zeile 2: Platzhalter \[Name\]" "$ATTR/aus" && grep -qx "Zeile 2: Platzhalter \[Rolle\]" "$ATTR/aus" && grep -qx "Zeile 3: Platzhalter \[nirgends\]" "$ATTR/aus"'
pruefe "[Doku][fehlt]: nur [fehlt] gemeldet" 'grep -qx "Zeile 5: Platzhalter \[fehlt\]" "$ATTR/aus" && ! grep -q "Zeile 5: Platzhalter \[Doku\]" "$ATTR/aus"'
pruefe "Kurzform und Sammelform mit Definition: kein Fund, genau 5 Funde" '! grep -q "Zeile 4:" "$ATTR/aus" && grep -q "^README-Pruefung: 5 Funde" "$ATTR/aus"'

# 10 Blocksprache (R3 Fund 1): Konfiguration, Logs, Code anderer Sprachen ist kein Platzhalter; geprueft werden nur
#    Bloecke ohne Sprache und Shell-Bloecke. Im Shell-Block: Index hinter Bezeichner und Klasse in Quotes = Code (R3 Fund 2).
cat > "$ATTR/sprache.md" <<'MD'
# Sprache
```toml
[project]
[tool.pytest.ini_options]
```
```ini
[Unit]
```
```python
quadrate = [x * x for x in zahlen]
erste = [eintrag]
```
```text
[INFO] Server gestartet
```
```rust
#[derive(Debug)]
```
```bash
grep -E '[A-Za-z]+' datei
echo "${d[schluessel]}"; liste[idx]=1
git clone https://github.com/[konto]/[repo].git
```
```
cd [repo]
```
MD
lauf "$ATTR/sprache.md"
pruefe "Blocksprache: toml/ini/python/text/rust und Shell-Code ohne Fund" '! grep -qE "^Zeile ([3-9]|1[0-9]|2[01]):" "$ATTR/aus"'
pruefe "Blocksprache: bash-Block und Block ohne Sprache geprueft, genau 3 Funde" 'grep -qx "Zeile 22: Platzhalter \[konto\]" "$ATTR/aus" && grep -qx "Zeile 25: Platzhalter \[repo\]" "$ATTR/aus" && grep -q "^README-Pruefung: 3 Funde" "$ATTR/aus"'

# 11 Sprache aus der Zaunzeile (R4 Fund 3): Grossschreibung mit Attribut, {.sh …}, console geprueft, ~~~toml nicht
cat > "$ATTR/zaun.md" <<'MD'
```Bash title="klon"
cd [a1]
```
``` {.sh .numberLines}
cd [a2]
```
```console
$ cd [a3]
```
~~~toml
[project]
~~~
MD
lauf "$ATTR/zaun.md"
pruefe "Zaunsprache: [a1] [a2] [a3] gemeldet, [project] nicht, genau 3 Funde" 'grep -qx "Zeile 2: Platzhalter \[a1\]" "$ATTR/aus" && grep -qx "Zeile 5: Platzhalter \[a2\]" "$ATTR/aus" && grep -qx "Zeile 8: Platzhalter \[a3\]" "$ATTR/aus" && grep -q "^README-Pruefung: 3 Funde" "$ATTR/aus"'

# 12 nicht geschlossener Code-Block (R4 Fund 1): GitHub zeigt den Rest als Code, die Pruefung darf nicht still gruen werden
printf '# Offen\n```python\nx = 1\n# [Projektname]\n' > "$ATTR/offen.md"
lauf "$ATTR/offen.md"
pruefe "offener Code-Block gemeldet, Exit 1" '[[ $(rc) == 1 ]] && grep -qx "Zeile 2: Code-Block nicht geschlossen" "$ATTR/aus"'

echo "$ok ok / $rot rot"
[[ $rot -eq 0 ]]
