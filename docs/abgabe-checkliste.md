# Abgabe-Checkliste

Jeder Punkt trägt den Wortlaut seiner Quelle (Plattform, übersetzt) in „…“. Frist im Zweifel **So 14:00** planen, Abgabe **13:30 raus**. Abhaken in dieser Datei, nicht im Kopf.

## Abgabeform
- [ ] **A1** Video ≤ 2:00 aufgenommen, Link öffentlich, im privaten Fenster getestet (Ablauf: `docs/video-ablauf.md`) — Quelle: „2-Minuten-Videodemo (Loom o. ä.)“
- [ ] **A2** Video und README erklären Problem, Lösung und Technik ausführlich — Quelle: „detaillierte Erläuterung“
- [ ] **A3** Video zeigt die wichtigsten Funktionen live am Bildschirm, am Stück (Szene 4) — Quelle: „Live-Rundgang durch die wichtigsten Funktionen“
- [ ] **A4** Repo auf **öffentlich** gestellt, gesamter Code gepusht, Link im privaten Fenster geöffnet — Quelle: „öffentliches GitHub-Repo mit vollständigem Quellcode“
- [ ] **A5** README: Einrichtung/Installation von `git clone` bis Start, auf einem frischen Klon einmal nachgespielt — Quelle: „ausführliches README mit Einrichtung/Installation“
- [ ] **A6** README-Abschnitt „Verwendete APIs, Frameworks und Tools“ vollständig, Endpunkte unter „API-Dokumentation“, `/docs` erreichbar — Quelle: „Doku aller APIs/Frameworks/Tools“
- [ ] **A7** README: Architektur, Konfiguration, Messung mit Befehl zum Nachmessen, Tests — Quelle: „ausreichend technische Unterlagen für die Jury“

## Regeln
- [ ] **A8** Mindestens eine Partnertechnik eingebaut und in README, Architekturbild, Video und Pitch mit ihrer Aufgabe genannt — Quelle: „Mindestens eine Partnertechnologie“
- [ ] **A9** README-Abschnitt „Vorab erstelltes Gerüst“ steht, Datum und Inhalt stimmen, Fachlogik erst ab dem zweiten Commit — Quelle: „Dieses Projekt wurde im Rahmen dieses Hackathons neu erstellt (Boilerplates sind erlaubt).“
- [ ] **A10** Frist vor Ort geklärt (Plattform 19:00 gegen Eventseite 14:00) — Quelle: „Reichen Sie Ihr Projekt bis 19:00 Uhr ein“
- [ ] **A11** Bis zur Klärung gilt 14:00 — Quelle: „Abgabe (laut öffentlicher Eventseite/Luma)“
- [ ] **A12** Team auf der Plattform angelegt, höchstens fünf Personen eingetragen — Quelle: „Team maximal 5 Personen.“
- [ ] **A13** Alle Abgebenden eingecheckt (Ausweis dabei) — Quelle: „Nur Eingecheckte können abgeben“

## Bewertung (Bonus)
- [ ] **A14** Partnertechnik für die Jury sichtbar (Logo im Architekturbild, Satz im Video) — Quelle: „Bonus für Partnertechnologie“

## Eigene Sicherungen (keine Plattformpflicht)
- [ ] **S1** Lizenz gewählt, `LICENSE` ersetzt.
- [ ] **S2** Kein Schlüssel im Repo: `git status` zeigt keine `.env`; `bash tests/schluessel_suche.sh --verlauf` meldet 0 Funde (sucht Werte der lokalen `.env`, bekannte Formate und lange `…_KEY/SECRET/TOKEN`-Zuweisungen in allen Commits); Aikido-Scan gelaufen. Gepushter Schlüssel → im Dashboard sofort widerrufen und neu erzeugen.
- [ ] **S3** Nur synthetische Daten im Repo und im Video.
- [ ] **S4** Messzahlen im README, im Video und im Pitch aus einem echten Lauf (`messrahmen/`, Ergebnis-JSON mit sha256 der Fallliste, committet unter `messung/`).
- [ ] **S5** `bash tests/alle.sh` grün auf dem Abgabestand; `python3 tests/readme_pruefen.py` meldet 0 Funde (kein `[konto]` in der Klon-Zeile, kein fehlender Screenshot).
- [ ] **S6** Letzter Push vor 13:30; danach kein Push mehr bis zur Jury-Demo.
