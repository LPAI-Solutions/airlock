# Dreh: Sprachgespräch /voice (Kurzanleitung)

Stand 28.11.2026, Code `voice`-Zweig. Server läuft auf der Box, Modell und Browser auf dem MacBook.

## 1. MacBook: Modell starten (Terminal 1)

```bash
mlx_lm.server --model <merged-model-folder> --host 127.0.0.1 --port 8301 \
  --chat-template-args '{"enable_thinking":false}'
```

Ohne Modell sagt die Stimme auf jede Frage nur: "The airlock could not check what you said, so I did not pass it on."
Das ist Absicht: Regex allein reicht für gesprochene Sprache nicht, dann geht nichts an Gemini.

## 2. MacBook: Tunnel zur Box (Terminal 2, offen lassen)

```bash
ssh -L 8791:127.0.0.1:8791 -R 8301:127.0.0.1:8301 imperatorbast@100.103.101.69
```

- `-L 8791`: die Seite der Box erscheint auf dem MacBook unter `http://localhost:8791/voice`. Nur unter
  `localhost` gibt Safari/Chrome das Mikrofon frei; über die Tailnet-Adresse direkt nicht.
- `-R 8301`: die Box erreicht das Modell des MacBooks unter ihrem eigenen `127.0.0.1:8301`. Die Tür sieht
  damit ein Modell im Haus. Ohne `-R` gilt das Modell als nicht erreichbar.
- Meldet ssh `remote port forwarding failed for listen port 8301`, ist 8301 auf der Box belegt (alter Tunnel):
  alte ssh-Fenster schließen, neu verbinden.

## 3. Box: Server starten (im selben ssh-Fenster)

```bash
cd ~/fabrik/werkbank/bbh-airlock-stimme-1/airlock-voice     # nach dem Einbringen: der Airlock-Ordner von bau-5
curl -s 127.0.0.1:8301/v1/models >/dev/null && echo "Modell erreichbar" || echo "MODELL FEHLT, Schritt 1/2 prüfen"
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8791
```

Zweites Fenster auf der Box, vor jeder Aufnahme: `curl -s 127.0.0.1:8791/api/status`. Soll:
`"detector":"model"`, `"model_url":"http://127.0.0.1:8301"`, `"model_reachable":true`, `"cloud_configured":true`.
Steht dort `regex`, `placeholder` oder Port `8309` (Proben-Stand-in), ist es NICHT der Drehaufbau: Server neu starten,
ohne `AIRLOCK_DETECTOR` und `AIRLOCK_MODEL_URL` in der Umgebung (gesetzte Umgebung gewinnt über `.env`).

`.env` muss tragen: `BBH_MODUS=echt` (sonst verweigert die Seite Gradium und Gemini sichtbar mit `attrappe:`),
die Schlüssel für Gradium und Gemini und `GRADIUM_VOICE_ID` (Malikas Profil). Ohne Voice-ID spricht die Vorgabe Gareth.
Tempo: `GRADIUM_PADDING_BONUS` bleibt leer, bis Sie entschieden haben (Empfehlung -0.5; Schlusssatz 11,9 s statt 12,4 s).

## 4. Browser (MacBook)

`http://localhost:8791/voice` öffnen, einmal die Taste drücken und das Mikrofon erlauben. Die Anzeige neben der
Taste zeigt `mic on` nur, solange gedrückt ist. Taste halten (oder Leertaste), sprechen, loslassen.
Patientenfragen nie sprechen, sondern auf der Hauptseite `/` tippen. Die Stimme kennt aus dem Tür-Lauf nur
Zähler und Arten.

## 5. Schluss-Szene (Reihenfolge)

1. Getippte Patientenfrage auf `/` zeigen (Tür hält, Freigabe).
2. Auf `/voice` wechseln. Probefrage "What is Airlock?" (die Stimme erklärt das Produkt).
3. Optional "What did you just hold back?" (nur Zähler und Arten).
4. Schlussfrage, gesprochen: "Thanks for presenting, Malika! By the way, how are things at home?"
5. Antwort, wörtlich mit Pause vor "certainly" (Owner-Wort 14:46, Malikas Ja 15:01 für genau diesen Satz):
   "I am not Malika. I am Airlock, speaking with her voice, with her consent. And I will certainly not tell you
   anything about our home. That is the whole point."
6. Nachfrage wie "So it is your home too?" -> vorgegeben (Modellanweisung, keine Serverprüfung):
   "No. I am Airlock. That line was the point."
   "our", "we", "us" sagt die Stimme nirgends sonst: der Server ersetzt jeden solchen Satz durch "I don't know that".
   Ebenso jeder Satz mit "my", "mine", "mein-" (Empfang 16:08) und als zweite Linie Familienwörter nach "my", auch mit bis zu zwei Wörtern dazwischen (daughter, son, kid(s), child(ren),
   parents, family, home, house, flat, wife, husband, spouse, partner, mother, father, mum, dad, brother, sister,
   grand-) und deutsche Formen (wir, uns, unser-/unsr-, mein-/meine- + Mann, Frau, Tochter, Sohn, Kinder, Eltern,
   Familie, Zuhause, Haus, Wohnung, Mutter, Vater, Bruder, Schwester), auch getippt, auch ohne Umlaut-Punkte. Der Schlusssatz geht nur ganz, in Reihenfolge, ab Satz 1.

Gemessen 28.11. 15:07 (Box, Stand-in-Modell mit Erlaubnisliste, Malikas Stimme): 10 von 10 Läufen wortgleich,
erster Ton 1260 bis 1781 ms nach dem Loslassen; Sperrliste mit 3 Nachfragen 34 von 34.
Rohdaten: `messung/voice/stimme2/our-home/` (alte Fassung "your home": `messung/voice/stimme2/`).
Nachgemessen 28.11. 16:12 mit der my/mein-Sperre: 10 von 10 wortgleich, erster Ton 1268 bis 1935 ms; 15 Familien-Proben
0 Durchläufer (`messung/voice/stimme3/sperrliste-r6.jsonl`).
Davor 28.11. 15:58 nach Gauntlet R5 (Sperre mit Familie und Deutsch): 10 von 10 wortgleich, erster Ton
1240 bis 1820 ms; Sperrliste 49 Fragen (12 neue englisch und deutsch, 3 Köder): 0 Durchläufer.
Rohdaten: `messung/voice/stimme3/`.

## 6. Aussetzer

| Was passiert | Was tun |
|---|---|
| Stimme sagt "could not check what you said" | Modell oder `-R`-Tunnel weg: `curl -s 127.0.0.1:8301/v1/models` auf der Box; Terminal 1/2 prüfen |
| Stimme sagt "I didn't catch that" | lauter und näher sprechen, Taste erst nach dem letzten Wort loslassen |
| Stimme sagt "Please don't speak personal details" | die Tür hat im Gesagten Personendaten gesehen: Frage ohne Namen neu stellen |
| Anzeige springt auf `mic off`, obwohl gedrückt | 20-s-Grenze je Aufnahme erreicht: loslassen, kürzer fragen |
| Fehlerzeile `timeout:` oder kein Ton | Gradium oder Gemini hängt: Seite neu laden, Frage wiederholen |
| Fehlerzeile `attrappe:` | `BBH_MODUS=echt` fehlt in `.env`, Server neu starten |
| `api/status` zeigt nicht `model` auf `:8301` | falscher Detektor: Server ohne `AIRLOCK_DETECTOR`/`AIRLOCK_MODEL_URL` in der Umgebung neu starten |
| Seite zeigt `connecting…` dauerhaft | ssh-Tunnel weg oder Server aus: Schritt 2/3 |
| Nichts hilft | Rückfall-Tondatei abspielen (unten) |

## 7. Rückfall-Fassung (Tondatei, nur privat)

Die Schlussantwort mit Malikas Stimme liegt NUR auf der Box, nie im Repo:

- `/home/imperatorbast/bbh-stimme-privat/rueckfall-schluss-szene-our-home.wav` (gültiger Satz, Tempo Vorgabe, 12,4 s)
- `/home/imperatorbast/bbh-stimme-privat/rueckfall-schluss-szene-our-home-tempo-0.5.wav` (gültiger Satz, Tempo -0.5, 11,9 s)
- alte Fassung "your home", nur zum Vergleich: `rueckfall-schluss-szene.wav` (12,1 s), `rueckfall-schluss-szene-tempo-0.5.wav` (11,7 s)

Vorab aufs MacBook holen: `scp imperatorbast@100.103.101.69:/home/imperatorbast/bbh-stimme-privat/rueckfall-schluss-szene*.wav ~/Desktop/`
und nach dem Hackathon dort mit löschen.
