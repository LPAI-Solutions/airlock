#!/usr/bin/env python3
r"""README vor der Abgabe pruefen: Restplatzhalter und fehlende lokale Link-Ziele. Nur Standardbibliothek.

  python3 tests/readme_pruefen.py [README.md]     Standard: README.md neben diesem tests/-Ordner
  python3 tests/readme_pruefen.py --ohne-pflicht X  nur Form pruefen (Attrappen im Rot-Test), nie fuer das Abgabe-README

Meldet (je Fund eine Zeile, Schluss "README-Pruefung: N Funde"):
  - Platzhalter: jedes [Text], das kein Link ist ([Text](ziel)), kein Haken ([ ] / [x]) und nicht in
    Inline-Code (`…`) steht, kein \[ und keine Fussnote [^1] ist. Code-Bloecke (``` und ~~~) werden MIT geprueft: die Klon-Zeile
    git clone https://github.com/[konto]/[repo].git ist genau der Rest, den die Jury zuerst kopiert. Geprueft werden nur
    Bloecke ohne Sprachangabe und Shell-Bloecke (bash, sh, shell, console, zsh); toml, ini, python, text … sind Code. Dort zaehlen nur
    Wort-Platzhalter (Buchstabe vorn, ohne Anfuehrungszeichen und Komma, nicht direkt hinter Bezeichner/Klammer),
    echter Code wie argv[1], ["a", "b"], [ -z "$X" ] oder [a, b] nicht.
  - Ziel fehlt: lokale Ziele von [Text](pfad) und ![Bild](pfad) (nicht http(s), mailto, #Anker), relativ
    zum README-Ordner (/pfad = Repo-Wurzel), %-kodiert und <spitz geklammert> erlaubt; #Anker und ?query
    werden abgetrennt. Referenz-Links [Text][ref], [Text][] und die Kurzform [Text] gelten nur
    mit Definition [ref]: pfad als Link (deren Ziel wird geprueft); [a][b] ohne Definition meldet beide Klammern.
    Auch src="…"/href="…" in HTML (<img src="docs/x.png" width="600">) ausserhalb von Code-Bloecken.
  - Ziel nicht in git: liegt das README in einem git-Repo, zaehlt nur, was git kennt (git ls-files) -
    GitHub zeigt keinen Screenshot ohne git add und nichts aus .gitignore. Ohne Repo: nur das Dateisystem.
  - Code-Block nicht geschlossen: ein ``` / ~~~ ohne Schlusszaun macht auf GitHub den ganzen Rest zu Code.
  - Pflichtabschnitt fehlt / Pflichtzeile fehlt: jede Ueberschrift aus PFLICHT muss als eigene Zeile ausserhalb von
    Code-Bloecken stehen, jede Zeile aus PFLICHT_ZEILEN irgendwo ausserhalb von Code. Ohne diese Zaehlung meldete
    die Pruefung "0 Funde" fuer ein README, das nur noch aus der Disclosure bestand (Pruefbericht 4 Fund 25).
Die leere Vorlage meldet absichtlich viele Funde; am Sonntag vor dem letzten Push muss es 0 sein.
Exit: 0 = 0 Funde · 1 = Funde · 3 = README nicht lesbar.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

KLAMMER = re.compile(r"(?<!\\)!?\[([^\[\]\n]*)\](\(\s*(<[^>\n]*>|[^()\s]*)[^()]*\)|\[[^\[\]\n]*\])?")
REF_DEF = re.compile(r"^\s{0,3}\[([^\[\]\n^][^\[\]\n]*)\]:\s*(<[^>\n]*>|\S+)")
INLINE_CODE = re.compile(r"`[^`\n]*`")
HAKEN_VOR = re.compile(r"^\s*([-*+]|\d+[.)])\s*$")      # "- [ ]", "1. [x]" am Zeilenanfang
CODE_VOR = re.compile(r"[A-Za-z0-9_)\]\[']$")             # argv[1], f()[0], x][y, [[ -n ]], grep '[a-z]': Code, kein Platzhalter
SHELL = {"", "bash", "sh", "shell", "console", "zsh", "shell-session"}   # nur diese Bloecke koennen eine Klon-Zeile tragen
CODE_WORT = re.compile(r"^[A-Za-zÄÖÜäöüß][^\"'\[\],]*$")    # [konto], [modul:funktion], [daten/x.jsonl]; nicht ["a"], [ -z ], [a, b]
PFLICHT = ("## 1. What it is", "## 2. Quick start", "## 3. How it works", "## 4. Partners and where they sit in the code",
           "## 5. Measurements", "## 6. Known limits", "## 7. Honest note", "## 8. Disclosure", "## Team", "## 9. Credits")
PFLICHT_ZEILEN = ("Voice: Malika, synthesised with Gradium",)   # Credits-Pflicht der Gradium-Seitenaufgabe
HTML_ZIEL = re.compile(r"""\b(?:src|href)\s*=\s*(?:"([^"\n]*)"|'([^'\n]*)')""", re.I)   # <img src="…">, <a href='…'>


def im_git(basis: Path) -> bool:
    """Liegt der README-Ordner in einem git-Arbeitsbaum? Ohne git oder ausserhalb: Dateisystem wie bisher."""
    try:
        r = subprocess.run(["git", "-C", str(basis), "rev-parse", "--is-inside-work-tree"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and r.stdout.strip() == "true"


def getrackt(basis: Path, rel: str) -> bool:
    """GitHub zeigt nur, was im Index/Commit liegt: Datei bekannt oder Ordner mit mindestens einer bekannten Datei."""
    r = subprocess.run(["git", "--literal-pathspecs", "-C", str(basis), "ls-files", "-z", "--", rel or "."],
                       capture_output=True, timeout=10)
    return r.returncode == 0 and bool(r.stdout)


def ziel_fehlt(pfad: Path, ziel: str, git: bool = False) -> str | None:
    ziel = ziel.strip()
    if ziel.startswith("<") and ziel.endswith(">"):
        ziel = ziel[1:-1]
    if not ziel or re.match(r"^([a-z][a-z0-9+.-]*:|#)", ziel, re.I):   # http:, mailto:, #Anker
        return None
    datei = unquote(ziel.split("#", 1)[0].split("?", 1)[0])
    if not datei:
        return None
    basis = pfad.parent
    ort = basis / datei.lstrip("/")          # "/docs/x" meint auf GitHub die Repo-Wurzel = README-Ordner
    if not ort.exists():
        return f"Ziel fehlt {datei}"
    if git and not getrackt(basis, datei.lstrip("/")):
        return f"Ziel nicht in git {datei}"    # vergessenes git add oder .gitignore: auf GitHub kaputt
    return None


def norm(name: str) -> str:
    return " ".join(name.split()).lower()     # Referenz-Namen: Gross/klein und Leerraum egal


def mit_bloecken(zeilen: list[str], offen: list[int] | None = None):
    """(nr, zeile, sprache) je Inhaltszeile; sprache None = ausserhalb, "" = Block ohne Sprachangabe.
    Zaunzeilen ``` und ~~~ selbst werden uebersprungen. Bleibt ein Block bis zum Ende offen, kommt seine
    Startzeile in `offen` (GitHub zeigt dann den ganzen Rest als Code - R4 Fund 1)."""
    zaun, sprache, start = "", None, 0                 # ``` oder ~~~ des offenen Code-Blocks, Sprache aus seiner Zaunzeile
    for nr, zeile in enumerate(zeilen, 1):
        kopf = zeile.lstrip()
        if kopf.startswith(("```", "~~~")) and (not zaun or kopf.startswith(zaun)):
            if zaun:
                zaun, sprache = "", None
            else:
                zaun, wort, start = kopf[:3], kopf[3:].strip("`~ \t{}.").split(), nr
                sprache = wort[0].lower().strip("{}.") if wort else ""
            continue
        yield nr, zeile, sprache
    if zaun and offen is not None:
        offen.append(start)


def pflicht_funde(zeilen: list[str]) -> list[str]:
    """Fehlende Pflichtabschnitte und -zeilen; Code-Bloecke zaehlen nicht (dort ist "## …" keine Ueberschrift)."""
    draussen = [" ".join(z.split()) for _, z, sp in mit_bloecken(zeilen) if sp is None]
    funde = [f"Pflichtabschnitt fehlt: {k}" for k in PFLICHT if k not in draussen]
    return funde + [f"Pflichtzeile fehlt: {z}" for z in PFLICHT_ZEILEN if not any(z in d for d in draussen)]


def pruefe(pfad: Path, pflicht: bool = True) -> list[str]:
    funde: list[str] = []
    git = im_git(pfad.parent)
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    if pflicht:
        funde += pflicht_funde(zeilen)
    namen = {norm(d.group(1)) for _, z, sp in mit_bloecken(zeilen) if sp is None and (d := REF_DEF.match(z))}
    offen: list[int] = []
    for nr, zeile, sprache in mit_bloecken(zeilen, offen):
        in_block = sprache is not None
        if in_block and sprache not in SHELL:
            continue                          # toml, ini, python, text, json …: Code/Ausgabe, kein Platzhalter (R3 Fund 1)
        if not in_block:
            d = REF_DEF.match(zeile)
            if d:                             # [name]: ziel -> nur das Ziel pruefen
                fehlt = ziel_fehlt(pfad, d.group(2), git)
                if fehlt:
                    funde.append(f"Zeile {nr}: {fehlt}")
                continue
        text = zeile if in_block else INLINE_CODE.sub(lambda m: " " * len(m.group(0)), zeile)
        if not in_block:
            for h in HTML_ZIEL.finditer(text):
                fehlt = ziel_fehlt(pfad, h.group(1) if h.group(1) is not None else h.group(2), git)
                if fehlt:
                    funde.append(f"Zeile {nr}: {fehlt}")
        for m in KLAMMER.finditer(text):
            inhalt, anhang, ziel = m.group(1), m.group(2), m.group(3)
            if anhang and not in_block:
                if anhang.startswith("("):
                    fehlt = ziel_fehlt(pfad, ziel or "", git)
                    if fehlt:
                        funde.append(f"Zeile {nr}: {fehlt}")
                    continue                  # [text](ziel): Link
                if norm(anhang[1:-1] or inhalt) in namen:
                    continue                  # [text][ref] / [text][]: Referenz-Link mit Definition
                if norm(inhalt) not in namen:  # ohne Definition zeigt GitHub beide Klammern woertlich (R2 Fund 3)
                    funde.append(f"Zeile {nr}: Platzhalter {zeile[m.start():m.start(2)]}")
                funde.append(f"Zeile {nr}: Platzhalter {zeile[m.start(2):m.end()]}")
                continue
            if not in_block and norm(inhalt) in namen:
                continue                      # Kurzform [Doku] mit Definition [doku]: ziel
            if not in_block and inhalt.startswith("^"):
                continue                      # Fussnote [^1]
            if in_block and (CODE_VOR.search(text[:m.start()]) or not CODE_WORT.match(inhalt)):
                continue                      # Code im Block (Gauntlet R2 Fund 2): nur Wort-Platzhalter melden
            if inhalt.strip().lower() in ("", "x") and HAKEN_VOR.match(text[:m.start()]):
                continue                      # Haken einer Aufgabenliste
            funde.append(f"Zeile {nr}: Platzhalter {zeile[m.start():m.end()]}")   # Originaltext, Inline-Code sichtbar
    funde += [f"Zeile {nr}: Code-Block nicht geschlossen" for nr in offen]
    return funde


def main(argv: list[str]) -> int:
    pflicht = "--ohne-pflicht" not in argv[1:]
    argv = [argv[0]] + [a for a in argv[1:] if a != "--ohne-pflicht"]
    pfad = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "README.md"
    try:
        funde = pruefe(pfad, pflicht)
    except (OSError, UnicodeDecodeError) as fehler:
        print(f"ABBRUCH: README nicht lesbar ({pfad}): {fehler}", file=sys.stderr)
        return 3
    for f in funde:
        print(f)
    print(f"README-Pruefung: {len(funde)} Funde ({pfad.name})")
    return 1 if funde else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
