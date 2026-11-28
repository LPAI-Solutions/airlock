# Konten und Schlüssel, die das Team anlegen muss

Stand 25.11.2026. Nur öffentliche Doku gelesen (Abrufdatum 25.11.2026; erster Lesestand 23.11.2026). **Nichts angelegt, kein Konto, keine Karte.** „nicht gefunden“ = steht nicht in der Doku, nach dem Login nachsehen. Laut Eventseite gibt es während des Hackathons Gratis-Credits aller Partner: Konten vorab reichen, nichts kaufen.

Nach dem Anlegen: Schlüssel in `.env` (Vorlage `.env.beispiel`), dann je Partner `bash proben/<partner>.sh`. Ohne Schlüssel bricht die Probe mit Exit 2 ab; mit Schlüssel heißt `HTTP 200` = Schlüssel gültig.

| Partner | Wo anlegen | Was du bekommst / wo es steht | Free-Kontingent laut Doku | Umgebungsvariable | Probe (was sie kostet) |
|---|---|---|---|---|---|
| **Google Gemini** | aistudio.google.com („Get started“) | API-Schlüssel unter aistudio.google.com/apikey | Free-Plan „Free input & output tokens“, „Limited access to certain models“; als „Free of charge“ u. a. Gemini 4 Hydrogen, 3.8 Flash. **Free Tier: Eingaben dienen der Produktverbesserung → nur synthetische Daten.** Zahlenlimits nicht gefunden. | `GEMINI_API_KEY` (Doku) | `proben/gemini.sh`: ein Satz Text (Free) |
| **Gradium** (Stimme) | studio.gradium.ai/sign-in, „Start free“ | API-Schlüssel; Menüpfad im Studio nicht gefunden | „$0/mo“, „45k credits/mo“ (≈ 1 h TTS; TTS 1 Credit je Zeichen, STT 3 je Sekunde) | `GRADIUM_API_KEY` (SDK-Doku) | `proben/gradium.sh`: Guthaben lesen (0 Credits); `--tts`: „Hallo Welt“ (10 Credits) |
| **Tavily** (Websuche) | app.tavily.com („Get your free API key“) | Schlüssel beginnt mit `tvly-`, im Dashboard | „1,000 free API Credits every month. No credit card required.“ | Doku nennt keinen; Gerüst: `TAVILY_API_KEY` | `proben/tavily.sh`: eine Suche (1 Credit) |
| **Distil Labs** (kleine Modelle) | app.distillabs.ai/sign-up oder CLI `distil signup` | **kein fester Schlüssel**: CLI-Sitzung (`distil auth`), kurzlebiges Token per `distil access-token`; Inferenz-Endpunkte haben eigene Schlüssel (Doku nicht gelesen) | „$200 of credit to start, no card needed. Then pay per job.“ | Gerüst: `DISTIL_ACCESS_TOKEN` (je Sitzung: `export DISTIL_ACCESS_TOKEN="$(distil access-token)"`) | `proben/distil.sh`: Datasets auflisten (lesen) |
| **Vonage** (Verify/2FA) | developer.vonage.com/sign-up | API key + API secret im Dashboard (Pfad laut 23.11.: Account settings) | Betrag nicht offiziell gefunden (Pricing-Seite 403; Drittquellen ≈ 2 €/2 $, SMS evtl. nur an verifizierte Nummern) | Gerüst: `VONAGE_API_KEY`, `VONAGE_API_SECRET`, für SMS-Test `VONAGE_TEST_NUMMER` (E.164 ohne +) | `proben/vonage.sh`: Kontostand (0 €); `--verify-senden`: **echte SMS, kostet Guthaben** |
| **Aikido** (Security-Scan) | app.aikido.dev („Start Free“, keine Karte) | für den Repo-Scan reicht GitHub verbinden; REST-API: Client ID (`AIK_CLIENT_…`) + Secret, Ort laut 23.11.: Settings → Integrations → API | Developer-Plan „$0 / free forever“, 2 Nutzer, „No credit card required“; ob die REST-API im Free-Plan liegt: nicht bestätigt | Gerüst: `AIKIDO_CLIENT_ID`, `AIKIDO_CLIENT_SECRET` | `proben/aikido.sh`: Token holen + Repos auflisten (lesen) |
| ClickHouse (optional, ohne Probe) | console.clickhouse.cloud/signUp | Key ID + Secret, nur einmal sichtbar | „$300 in credits over 30 days“, keine Karte; **Uhr läuft ab Anlage → erst Fr/Sa** | Vorschlag `CLICKHOUSE_KEY_ID`, `CLICKHOUSE_KEY_SECRET` | keine (nicht im Auftrag) |

**Zusätzlich griffbereit:** GitHub-Konto für das öffentliche Repo (das Team entscheidet, welches), Plattform-Login, Ausweis für den Check-in.

## Reihenfolge (≈ 30 Min)
1. Gemini → `bash proben/gemini.sh`
2. Gradium → `bash proben/gradium.sh`
3. Tavily → `bash proben/tavily.sh`
4. Aikido mit GitHub verbinden (Scan vor der Abgabe); API nur bei Bedarf → `bash proben/aikido.sh`
5. Distil Labs nur, wenn ein Modell feingetunt werden soll → `distil auth`, dann `bash proben/distil.sh`
6. Vonage nur, wenn 2FA ins Projekt soll → `bash proben/vonage.sh` (Kontostand, kostenlos)

## Bekannte Unsicherheiten der Doku
- **Gemini:** Die aktuelle Schnellstart-Seite zeigt den Endpunkt `v1beta/interactions` mit Kopfzeile `Api-Revision: 2026-05-20` und Modell `gemini-4-hydrogen`; ein `generateContent`-Beispiel steht dort nicht mehr. Scheitert die Probe mit 404, Modell per `GEMINI_MODELL=…` wechseln und die Doku-Seite erneut lesen.
- **Aikido:** Eine Doku-Seite nennt `app.aikido.io` statt `app.aikido.dev` als Token-Adresse; umschalten mit `AIKIDO_BASIS=https://app.aikido.io`.
- **Gradium:** Die Stimmen-ID `Bla6SbVMczYnOhfK` stammt aus dem Schnellstart; Stimmenliste: `GET https://api.gradium.ai/api/voices/?include_catalog=true&limit=10`.

## Quellen (abgerufen 25.11.2026)
- Gemini: https://aistudio.google.com/docs/get-started · https://aistudio.google.com/docs/text-generation · https://aistudio.google.com/docs/pricing
- Tavily: https://docs.tavily.com/documentation/api-reference/endpoint/search · https://docs.tavily.com/documentation/api-credits
- Gradium: https://docs.gradium.ai/api-reference/introduction.md · https://docs.gradium.ai/api-reference/endpoint/tts-post.md · https://docs.gradium.ai/api-reference/endpoint/get-credits.md · https://docs.gradium.ai/guides/installation.md · https://gradium.ai/pricing
- Distil Labs: https://www.distillabs.ai/docs/getting-started/authentication/ · https://www.distillabs.ai/docs/reference/api/ · https://www.distillabs.ai/pricing
- Vonage: https://developer.vonage.com/en/api/verify.v2 · https://developer.vonage.com/en/api/account
- Aikido: https://apidocs.aikido.dev/reference/authorization.md · https://apidocs.aikido.dev/reference/getaccesstoken.md · https://apidocs.aikido.dev/reference/listcoderepos.md · https://www.aikido.dev/pricing
- ClickHouse: https://clickhouse.com/pricing (Lesestand 23.11.2026, nicht neu gelesen)
