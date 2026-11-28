# Partner-Bausteine (`app/bausteine/`)

Je Partner ein kleiner Client nur mit Standardbibliothek. Ohne Schlüssel läuft alles gegen eine lokale
Attrappe, die die dokumentierten Antworten und Fehlerfälle nachspielt. Doku-Stand: 26.11.2026 (URLs im Kopf jeder Datei).

## Schalter

| Variable | Werte | Wirkung |
|---|---|---|
| `BBH_MODUS` | `attrappe` (Standard) / `echt` | für alle Partner |
| `<PARTNER>_MODUS` | wie oben | je Partner, gewinnt (z. B. `VONAGE_MODUS=echt`) |
| `BBH_ATTRAPPE_URL` | Standard `http://127.0.0.1:8799` | wo die Attrappe läuft |
| `<PARTNER>_BASIS` | URL | echte Basis-URL überschreiben (z. B. `AIKIDO_BASIS=https://app.aikido.io`) |

Im Attrappenmodus wird kein echter Schlüssel gelesen. Im Echtmodus ohne Schlüssel wirft jeder Aufruf
`SchluesselFehlt` mit Variablennamen, **bevor** etwas ans Netz geht. Schlüssel nur in `.env` (nie committet).

```bash
python3 -m app.bausteine.attrappe            # Attrappe für die Oberfläche, Ctrl-C beendet
VONAGE_MODUS=echt python3 -c 'from app.bausteine import vonage; print(vonage.starte("49…"))'
```

## Bausteine

| Datei | Aufrufe | Schlüssel (Umgebung) | Auslöser in der Attrappe |
|---|---|---|---|
| `vonage.py` | `starte(nummer)` → request_id, `pruefe(rid, code)` → True, `abbrechen(rid)` | `VONAGE_API_KEY`, `VONAGE_API_SECRET` | Code `1234` richtig; 2. Start an dieselbe Nummer = `concurrent`; 3 falsche = `expired`; Code `0410` = 400 mit `type #expired`; Code `0411` = 410 ohne `type`; Nummer `49000000429` = 429 |
| `tavily.py` | `suche(frage, …)` → dict, `quellen(antwort)` → URLs | `TAVILY_API_KEY` | `attrappe-429`, `attrappe-432`, leerer Text oder `max_results` keine Zahl = 400; `usage` nur mit `include_usage=True` |
| `gradium.py` | `sprich(text)` → WAV-Bytes, `guthaben()`, `teile(text)` | `GRADIUM_API_KEY` | Text über 1.500 Zeichen oder leer = 1008; `attrappe-500` = 1011; `attrappe-stream` = HTTP 200 mit JSON-Fehler (`stream`); `attrappe-octet` = WAV mit `application/octet-stream` (Erfolg wird am Inhalt erkannt, der Content-Type ist nicht belegt); `attrappe-leer` und `attrappe-html` = HTTP 200 ohne Audio (`antwort`; wav/ogg/opus/flac/mp3 an der Kennung, pcm/ulaw daran, dass es kein Text ist) |
| `aikido.py` | `repos()`, `fund_zahlen(repo_id)`, `readme_zeile(vorher, nachher, datum)` | `AIKIDO_CLIENT_ID`, `AIKIDO_CLIENT_SECRET` | falsche Zugangsdaten = 400 `invalid_request` |
| `clickhouse.py` | `abfrage(sql)` → dict (SELECT) oder None (INSERT/CREATE) | `CLICKHOUSE_HOST`, `CLICKHOUSE_PASSWORD` (`CLICKHOUSE_USER`, Standard `default`) | falsches Passwort = 516 (jeder Nutzer mit Attrappen-Passwort gilt); kein Lese-Kopfwort (`LESEN`, nach Kommentaren), CREATE oder INSERT = 62; `;` mitten im Text oder zweites `FORMAT` = 62; Tabelle `fehlt` = 60; `attrappe-klartext` = 200 ohne JSON (`antwort`) |

Fehler kommen als `BausteinFehler` mit `code` (Partner-Fehlercode), `http_status`, `meldung`
(deutsch, für die Oberfläche) und `nachfrist_s` (aus `Retry-After`). Eigene Codes: `netz` (Meldung nennt nur den Pfad),
`anfrage` (Kopfwert nicht sendbar, Wert nie im Text), `schluessel-fehlt`, `schluessel-ungueltig` (Steuerzeichen im Wert),
`modus`, `antwort`, `stream`. `CLICKHOUSE_HOST` darf mit `https://` und `:8443` eingefügt werden. Bei Lese-Abfragen streift der Baustein
Schlusskommentare (`-- …`, `/* … */`) und ein Schluss-`;` ab, nie innerhalb von Strings (`'a;--b'` bleibt), und hängt `FORMAT JSON` auf eigener
Zeile an, wenn kein FORMAT am Ende steht. Klammern und Kommentare vor dem Kopfwort zählen nicht (`SELECT(1)`, `(-- c` + Zeile + `SELECT 1)`).

## Tests

`bash tests/rot_test_baustein_<partner>.sh` — je Partner: Echtmodus ohne Schlüssel (klare Meldung, kein Netzaufruf),
falscher Schlüssel (Fehlercode, Schlüssel nie im Text), dokumentierte Fehlerfälle, Erfolg, dazu Attrappenmodus mit
gesetztem echtem Schlüssel (die Attrappe hält Pfad samt Query, jede Kopfzeile und den Body nur im Speicher; der Schlüssel darf
dort nirgends ankommen) und derselbe Fall mit Proxy der Umgebung. Alle: `bash tests/alle.sh`.
Ob die Tests Fehler finden: `python3 -I vorbereitung/mutanten_bausteine.py` (je Mutante eine mktemp-Kopie, Ende `N rot / M`).

## Grenzen

- Gradium: nur REST (Text zu Sprache am Stück). Echtzeit per WebSocket braucht das SDK `gradium`.
- Vonage: die Zuordnung Fehlercode zu HTTP-Status ist in der Referenz nicht belegt; der Client liest erst `type`, dann den Status.
- Aikido: ob die REST-API im Gratisplan liegt, ist nicht belegt; der Repo-Scan in der Oberfläche reicht für den Beleg.
