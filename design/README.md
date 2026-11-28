# Design-Baukasten – vor Ort in 15 Minuten

Generische Boilerplate für einen Hackathon-Tag: reines HTML/CSS, wenig JS, **keine
CDNs, läuft offline** (Doppelklick auf eine `.html` reicht). Enthält **keine** Fachlogik,
keine Texte zu einer Aufgabe und keinen Produktnamen – alles in `[eckigen Klammern]`
ist Platzhalter und wird vor Ort ersetzt.

```
designkit/
  projekt.js            ← DIE eine Datei für Name, Claim, Farbwelt, Modus, Team
  vorschau.html         ← alle Bausteine in allen 3 Farbwelten (hell + dunkel)
  kit/tokens.css        ← Farbwelten, Schrift, Abstände, Radien, Schatten
  kit/bausteine.css     ← alle Bausteine (Klassen siehe vorschau.html)
  kit/kit.js            ← Namen einsetzen, Logo-Monogramm, Upload, Chat, Liste
  kit/schrift/          ← Libre Franklin + Source Sans 3 (SIL OFL, Lizenz liegt bei)
  seiten/start.html     ← (a) Demo-Startseite: Held + 3 Nutzen + Knopf
  seiten/arbeit.html    ← (b) Arbeitsansicht: Liste links, Detail rechts (Handy: umschalten)
  seiten/bericht.html   ← (c) Ergebnis-/Bericht-Seite, druckbar (Strg/⌘+P → PDF)
  seiten/so-gehts.html  ← (d) „So funktioniert's“ in 3 Schritten
  folien/folien.html    ← Pitch, 16:9, 6 Folien (Problem · Mensch · Lösung live · Messwert · Warum wir · Ask)
  logo/logo.html        ← Logo-Platzhalter-Generator (Initialen-SVG aus Name + Farbe)
  namen/namens-baukasten.html ← Methode + Checkliste + Schnellcheck-Links, 10 Minuten
```

## Die 15 Minuten

| Min | Wer | Was |
|---|---|---|
| 0–10 | alle | **Name finden:** `namen/namens-baukasten.html` öffnen, Wecker stellen, Ablauf folgen. |
| 10–11 | eine Person | **`projekt.js` ausfüllen:** `name`, `claim`, `welt` (`"vertrauen"` · `"warm"` · `"frisch"`), `team`. Speichern – alle Seiten und Folien ziehen nach. |
| 11–12 | eine Person | **Logo:** `logo/logo.html` → Name steht schon drin → Farbe der Welt anklicken → „SVG speichern“. Optional; die Kopfzeilen machen das Monogramm sonst selbst. |
| 12–14 | Front-End | **Seiten kopieren:** den Ordner `designkit/` ins Projekt-Repo legen (oder `kit/` + benötigte Seiten). Nur Seiten behalten, die die Demo braucht; Platzhalter `[…]` ersetzen. |
| 14–15 | Pitch | **Folien:** `folien/folien.html` öffnen, Platzhalter füllen. Präsentieren: Pfeiltaste → Vollbild-Modus, `F` = Vollbild, `Esc` = Übersicht, `P` = drucken/PDF. |

## Farbwelt wechseln – eine Zeile

In `projekt.js`: `welt: "warm"` – gilt für alle Seiten.
Ohne JS (z. B. reines HTML-Mockup): im `<html>`-Tag `data-welt="warm"`.
Hell/dunkel folgt dem Gerät; erzwingen mit `modus: "hell"` / `"dunkel"`, ◐-Knopf in der Kopfzeile schaltet um.
Eigene Hauptfarbe: in `kit/tokens.css` im Block der Welt `--c-primaer` ändern (und `--c-primaer-weich` als helle Tönung).

## Bausteine – Spickzettel

| Baustein | Klasse | Hinweis |
|---|---|---|
| Kopfzeile + Logo | `.kopf` · `.marke` · `.marke__logo[data-auto]` | `data-auto` = Monogramm aus `projekt.js` |
| Kachel (Status-Stil) | `.kacheln > .kachel` (`__icon` `__titel` `__unter`) | Emoji links, fette Zeile, Unterzeile; `.kachel--gross` |
| Tabelle mit Ampel | `.tabelle-rahmen > .tabelle` · `.ampel--gut/--mittel/--schlecht` | `.zahl` = rechtsbündig |
| Beweis-/Quellen-Karte | `figure.beleg > blockquote + figcaption` | |
| Zeitleiste | `ol.zeitleiste > li(.erledigt/.jetzt)` | |
| Upload-Feld | `label.upload > input[type=file] … .upload__liste` | feuert `kit:dateien` |
| Chatfenster | `.chat > .chat__verlauf + form.chat__eingabe` | Antwort: `window.KIT_ANTWORT = async txt => "…"` |
| Fortschritt / Laden | `.fortschritt > span` (`--wert:60%`) · `.lader` · `.skelett` · `.schritte-laden` | `.fortschritt--unbestimmt` |
| Vorher/Nachher | `.vergleich > .vergleich__zeile > .vergleich__balken--basis/--loesung` | Breite über `--wert` |
| Kennzahl | `.kennzahl` (`__name` `__wert` `__delta--hoch/--runter`) | |
| Leerer Zustand | `.leer` | |
| Fehler / Erfolg / Info | `.hinweis--fehler/--erfolg/--info` | Fehler immer mit „was jetzt?“-Knopf |
| Knopf / Abzeichen / Feld | `.knopf(--zweit/--geist/--gross/--klein)` · `.abzeichen(--gut…)` · `.feld` | |
| Liste ↔ Detail | `.geteilt > .geteilt__liste(.eintrag) + .geteilt__detail` | feuert `kit:auswahl` |

## Regeln
- **Boilerplate heißt: nichts Aufgabenspezifisches vorab.** Name, Texte, Daten, Fachlogik entstehen vor Ort.
- Schriften sind SIL OFL – Weitergabe und Einbetten erlaubt, Lizenzdateien liegen in `kit/schrift/`.
- Folien-PDF ohne Browser-Druckdialog: Chrome `--headless --print-to-pdf` auf `folien/folien.html`.
