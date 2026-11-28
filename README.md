# [Projektname]

> [Ein Satz: wer bekommt was, warum.]

Gebaut beim BIG BERLIN HACK, 28.–29.11.2026 · Track: [Track]

## Demo
- Video (2 Min): [Link]
- Live: [URL, falls vorhanden]
- Screenshot: ![Screenshot](docs/screenshot.png)

## Problem
[2–3 Sätze: Mensch, Situation, Folge.]

## Lösung
[Was das Programm tut, in 3 Schritten.]
1. [Schritt 1]
2. [Schritt 2]
3. [Schritt 3]

## Architektur
```
[Eingang] → [Komponente A] → [Komponente B] → [Ergebnis]
              │ [Partner 1]     │ [Partner 2]
```
[Kurz: was läuft lokal, was ruft eine API.]

## Verwendete APIs, Frameworks und Tools
| Was | Wofür | Link |
|---|---|---|
| [Partnertechnik 1] | [Aufgabe] | [Link] |
| [Partnertechnik 2] | [Aufgabe] | [Link] |
| FastAPI 0.165 + Uvicorn 0.54 | Web-Rahmen, automatische API-Doku | https://fastapi.tiangolo.com |
| Python 3.12, Standardbibliothek | Messrahmen, Logging | https://docs.python.org/3/ |
| curl | Probeaufrufe der Partner-APIs | https://curl.se |

## Einrichtung / Installation
Voraussetzungen: Python 3.12 (3.10+ sollte gehen, geprüft mit 3.12), Git, curl.

```bash
git clone https://github.com/[konto]/[repo].git
cd [repo]
cp .env.beispiel .env              # Schlüssel eintragen; .env wird nie committet
uv venv .venv && uv pip install -r requirements.txt
#   ohne uv: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./start.sh                         # http://127.0.0.1:8000
./start.sh --pruefen               # Selbsttest: startet, fragt /health ab, stoppt
```

### Konfiguration (Umgebungsvariablen, Vorlage `.env.beispiel`)
| Variable | Standard | Wofür |
|---|---|---|
| `PORT` | 8000 | Port; belegt → `start.sh` nimmt den nächsten freien |
| `HOST` | 127.0.0.1 | `0.0.0.0` beim Hoster |
| `LOG_LEVEL` | INFO | DEBUG, INFO, WARNING |
| `APP_NAME` | Projektname | Titel der API-Doku |
| `[PARTNER]_API_KEY` | leer | je Partner, siehe `.env.beispiel` |
| `BBH_MODUS` | attrappe | Partner-Bausteine gegen lokale Attrappe oder `echt`, siehe `docs/bausteine.md` |

Gesetzte Umgebung gewinnt über `.env`. Die `.env` wird gelesen, nie ausgeführt.

## API-Dokumentation
Die vollständige, automatisch erzeugte Doku liegt beim laufenden Server unter **`/docs`** (Swagger UI) und **`/openapi.json`**.

| Methode | Pfad | Antwort |
|---|---|---|
| GET | `/health` | `{"status": "ok", "laufzeit_s": 1.2}` |
| GET | `/api/info` | App-Name, Log-Stufe, welche Schlüssel gesetzt sind (nur `true`/`false`, nie der Wert) |
| GET | `/` | Startseite |
| GET | `/design/…` | Design-Baukasten (CSS, Schriften, Seitenvorlagen) |
| [METHODE] | `[/api/…]` | [vor Ort ergänzen] |

Eigene Endpunkte: neues Modul unter `app/`, dort einen `APIRouter` anlegen, in `app/main.py` mit `app.include_router(...)` einhängen. Jede Anfrage wird als eine JSON-Zeile geloggt (`rid`, `methode`, `pfad`, `status`, `ms`); die Kopfzeile `x-request-id` wird durchgereicht.

## Deploy
- **Lokal:** `./start.sh [PORT]`.
- **Hoster** (beliebig, der Python-Webdienste startet): Build `pip install -r requirements.txt`, Start `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`, Health-Check `/health`. Schlüssel nur als Umgebungsvariablen im Hoster-Dashboard, nie im Repo.
- Bekannte Falle: Gratis-Stufen mancher Hoster schlafen nach rund 15 Minuten ohne Anfrage ein, und ein Neubau bei jedem Push reißt laufende Anfragen ab (etwa 20 s Fehler 502). Vor der Video-Aufnahme und der Jury-Demo nicht pushen und die Seite einmal aufwecken.

## Partner-Probeaufrufe
`proben/` enthält je Partner ein Skript, das mit dem Schlüssel aus der Umgebung einen kleinsten Aufruf macht („Hallo Welt“ oder nur lesen). Ohne Schlüssel bricht jedes Skript mit Meldung und Exit 2 ab, ohne Netzaufruf. Der Schlüssel steht nie auf der curl-Kommandozeile und nie in der Ausgabe.

```bash
bash proben/[partner].sh
```

## Messung
`messrahmen/vergleich.py` vergleicht zwei Varianten (Basis gegen Lösung) über dieselbe Fallliste und schreibt JSON + Markdown-Tabelle; die Fallliste wird per sha256 im Ergebnis festgehalten.

```bash
python3 messrahmen/vergleich.py --faelle [daten/faelle.jsonl] --basis [modul:funktion] --loesung [modul:funktion] --aus messung/
```
`messung/` wird committet (Beleg für Zahlen im README, Video und Pitch); `ergebnisse/` ist gitignoriert und nur für Probeläufe. Varianten ohne FastAPI-Import halten, dann misst `python3` auch ohne venv. Ehrliche Zahl: eine zweite Fallliste, die jemand ohne Kenntnis der Lösung schreibt und die nie nachgestellt wird.
[Ergebnis hier eintragen: Datensatz, Fallzahl, Basis gegen Lösung, nur echt gemessene Werte, Befehl zum Nachmessen.]

## Tests
```bash
bash tests/alle.sh        # Proben ohne Schlüssel, Messrahmen, Web-Rahmen, Schlüssel-Suche, Rot-Test der README-Prüfung (das README selbst: python3 tests/readme_pruefen.py)
python3 tests/readme_pruefen.py   # vor dem letzten Push: Restplatzhalter in eckigen Klammern und fehlende lokale Link-Ziele, Ziel 0 Funde
```

## Daten
Nur synthetische Testdaten in `[daten/]` ([wie erzeugt]). Keine echten Personen- oder Kundendaten.

## Vorab erstelltes Gerüst
Regel der Plattform: „Dieses Projekt wurde im Rahmen dieses Hackathons neu erstellt (Boilerplates sind erlaubt).“

**Vor dem Event entstand am 25.11.2026** (mit KI-Unterstützung) ein generisches Gerüst **ohne jede Fachlogik**, ohne Aufgabentext und ohne Produktname. Es ist der erste Commit dieses Repos und besteht aus:
- Ordnerbaum, `.gitignore`, `.env.beispiel`, Lizenz-Platzhalter, diese README-Vorlage mit Platzhaltern in `[eckigen Klammern]`;
- Web-Rahmen (`app/`: Health, Info, statische Startseite, JSON-Logging, Konfiguration aus Umgebungsvariablen), `start.sh`;
- Messrahmen `messrahmen/vergleich.py` mit neutralem Beispiel (Wörter zählen);
- je Partner ein Probeaufruf-Skript unter `proben/` (Endpunkte aus öffentlicher Doku);
- Design-Baukasten unter `design/` (HTML/CSS, Schriften unter SIL OFL), vom Team vorab gestaltet, Stand 25.11.2026, ohne die PDF-Vorschauen (ein Beispielwort im Namens-Baukasten ersetzt);
- Tests unter `tests/` (darunter eine Schlüssel-Suche für Baum und Verlauf), Vorlagen `docs/video-ablauf.md`, `docs/abgabe-checkliste.md`, `docs/konten-und-schluessel.md`.

Nicht Teil des Repos sind die Vorbereitungs-Werkzeuge des Teams: das Export-Skript, das diesen ersten Commit erzeugt, eine Sperrliste für Begriffe, die nicht ins Gerüst gehören, und ein Abgleich der Abgabe-Checkliste mit einer internen Zusammenfassung der Regeln.

Alles, was die Aufgabe löst (Idee, Fachlogik, Daten, Texte, Name), entstand am 28./29.11.2026; siehe Commit-Historie ab dem zweiten Commit.

## Team
- [Name] – [Rolle] – [GitHub/LinkedIn]

## Lizenz
[Lizenz wählt das Team, siehe `LICENSE`.] Schriften unter `design/kit/schrift/`: SIL Open Font License.
