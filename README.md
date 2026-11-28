# Airlock

> **Nothing leaves the building unchecked.**

Built at BIG BERLIN HACK, 28–29 Nov 2026 · Track: **Distil Labs – Going offline** · Side challenges: Gradium, Aikido

Demo video (2 min): _link follows after upload_ · Screenshot: ![Airlock two-window view](docs/screenshot.png)

## 1. What it is

Airlock sits between a medical practice (or public office) and a cloud AI. A small local marker model points at names, birth dates, phone numbers and file numbers; plain code swaps them for placeholders (`⟦NAME_1⟧`), a final check compares values and runs a regex safety net, and only then, after a human clicks **Release**, does the masked question go out. The goal is that nothing personal leaves the device: the model only points, code does the swap, and the real values are put back into the answer inside the building. What still slips through is the leak rate we measure below.

## 2. Quick start

Requirements: Python 3.12+, git.

```bash
git clone https://github.com/LPAI-Solutions/airlock.git && cd airlock
./setup.sh                         # local .venv + pinned packages, .env from .env.example (--dev adds pytest, httpx)
./start.sh                         # http://127.0.0.1:8000  (optional: ./start.sh 8080)
```

`websockets==17.4` is pinned in `requirements.txt` for the voice page (`/voice`).

Keys go into `.env` locally (git-ignored, never committed). Without keys and without a model the page still runs and says so (`placeholder (no model)` or "model not reachable (fail closed)").

For the demo the marker model runs on the MacBook, offline, served with MLX (`mlx_lm.server`). Alternative: vLLM or any other OpenAI-compatible server, set `AIRLOCK_MODEL_URL`.

```bash
mlx_lm.server --model <merged-model-folder> --host 127.0.0.1 --port 8301 \
  --chat-template-args '{"enable_thinking":false}'
```

| Variable | Default | Meaning |
|---|---|---|
| `AIRLOCK_DETECTOR` | `model` | `model`, `regex` (baseline), `placeholder` (no model, everything stays), or a URL |
| `AIRLOCK_MODEL_URL` | `http://127.0.0.1:8301` | OpenAI-compatible endpoint of the in-house model |
| `GEMINI_API_KEY` | empty | empty = visible "cloud not configured", no fake answer |
| `GEMINI_MODELL` | `gemini-3.8-flash` | cloud model |
| `GRADIUM_API_KEY` | empty | empty = no voice, visible note |

Measure (both version options are required, every result carries them):

```bash
.venv/bin/python measure.py --cases data/devtest.jsonl --detector regex \
  --detector base=http://127.0.0.1:8301 --detector tuned=http://127.0.0.1:8302 \
  --seed-version v1 --set-version v1 --out messung/run \
  --provenance base:seed=none,weights=<sha256> --provenance tuned:weights=<sha256>
```

Detector specs: `regex`, `placeholder`, `<label>=http://host:port`, `<label>=file:predictions.jsonl` (recompute from stored raw outputs). `--out` writes `result.json` (commit, versions, n and N), `result.md` and `raw.jsonl`.
Row identity ("Model identity") of an HTTP detector is the sha256 of its weight/adapter file from `--provenance <label>:weights=<sha256>` (a model in several shard files: `weights=<sha256>+<sha256>`, one per shard in shard file name order, each comparable with the Hugging Face file; the table shortens them and names the shard count), never the server's `/v1/models` answer: `mlx_lm.server` lists its cache there, not the loaded model. That answer is kept as "Server-reported ids (as reported by the server, not proof of the loaded model)"; without `weights=` the row reads `<url> (UNVERIFIED: no weights sha256)` and the run warns. `weights=` is declared, not hashed by `measure.py` (the check against the files is `identitaet.txt` in the run folder): an obvious placeholder (`000…0`, `abab…`) stops the run, and two rows naming the same sha256 get a WARNING.

Tests:

```bash
./setup.sh --dev && .venv/bin/python -m pytest -q
bash tests/alle.sh                 # scaffold checks: secrets scan, probes, web frame
```

## 3. How it works

| Stage | What happens | Code |
|---|---|---|
| 1. Point | The local model returns only a decision (`bleibt` = stays, `bereinigt` = cleaned, `frei` = as is) and spans `{text, art, person}`. It never rewrites text. | `core/detect.py` `ModelDetector.check`, prompt `core/prompt.py` `SYSTEM_PROMPT` |
| 2. Verify and mask | Every span must occur verbatim; the same person gets the same marker across spelling variants, typos and inflection; every occurrence the code can recognise is masked. | `core/markers.py` `pruefe_funde`, `mask` |
| 3. Door rules | Invalid output, an unreachable model, an unverifiable finding, or "cleaned" without a finding all mean **stays** (fail closed). | `core/gate.py` `check` |
| 4. Final check | On the outgoing text: residues of reported values (names, dates, digit chains, mixed ids), then the regex safety net for anything the model did not report. A hit keeps the text inside. | `core/endpruefung.py` `reste`, `netz` |
| 5. Release | Only after a human click, only the door's masked text, one outbound call. | `app/airlock_api.py` `api_release` → `core/cloud.py` `GeminiCloud.ask` |
| 6. Way back | Markers in the answer are counted and replaced with real values locally; missing, duplicated, unknown or damaged markers raise a visible warning. | `core/markers.py` `restore` |
| 7. Voice | A status sentence built from counts on the server, never user text or names. | `app/airlock_api.py` `voice_text`, `api_voice` |

UI: `static/airlock.html` (two windows: what the cloud would see ⇄ the original). API: `POST /api/check`, `POST /api/release`, `POST /api/voice`, `GET /api/status`, `GET /health`.

## Voice (Gradium realtime)

`/voice` lets you talk to Airlock about the project and the door status. **Never speak patient data. Speech
recognition runs in the cloud (Gradium); for a fully local setup swap in a local speech recognizer.**
Patient questions are typed on the main page and go through the door as before.

- The browser streams microphone audio to our server only; the server relays it to Gradium speech recognition
  over WebSocket (`app/bausteine/gradium_live.py`). The Gradium key never reaches the browser.
- The recognised text goes through the door first (`core/gate.py` `check`, unchanged). If the door sees personal
  details, or cannot check, the voice says one fixed sentence ("Please don't speak personal data. Type it, so the
  airlock can check it first.") and nothing is passed on.
- Otherwise Gemini phrases a short answer from `app/voice_wissen.md` plus the last typed door run reduced to counts
  and kinds (never values, never the original text). It streams sentence by sentence into Gradium realtime TTS.
- The voice is Malika's, cloned with her consent (`GRADIUM_VOICE_ID`). It never claims to be Malika and refuses
  questions about family, home, health, other people, politics, prices or promises.
- Measured (`messung/voice/latenz.md`): first sound 0.8 to 1.7 s after you stop speaking, 8 of 8 runs under 3 s.

Start: `./start.sh`, then open `http://127.0.0.1:8000/voice` (hold the button or the space bar to talk).
Env: `GRADIUM_API_KEY`, `GEMINI_API_KEY`, optional `GRADIUM_VOICE_ID`, `GRADIUM_PADDING_BONUS`, `GEMINI_VOICE_MODELL`.
Needs `websockets==17.4` (in `requirements.txt`).

## 4. Partners and where they sit in the code

| Partner | Role | Code |
|---|---|---|
| **Distil Labs** | Trains the small local marker model (Qwen3 student) from our seed examples | `distil/` (`train.jsonl` seed v1, `seed-v2/`, `seed-v3/`, `job_description.json`, `config.yaml`, `config-1.7b.yaml`, `check_seed.py`, `RUN.md`); served model called by `core/detect.py` `ModelDetector._call` |
| **Google Gemini** | Answers the released, masked question | `core/cloud.py` `GeminiCloud.ask` (key from `.env` only, sent as header) |
| **Gradium** | Speaks the status sentence ("2 items held back, answer released") | `app/bausteine/gradium.py` `sprich`, called from `app/airlock_api.py` `api_voice` |
| **Aikido** | Security scan of this repository (secrets, dependencies, code) | `docs/aikido.md`; helper `app/bausteine/aikido.py` `fund_zahlen`. TODO: scan result (before/after counts, date) not yet run |

Local secrets check: `bash tests/schluessel_suche.sh .` scans the working tree; `bash tests/schluessel_suche.sh --verlauf` scans the full git history of all branches.

Other tools: FastAPI + Uvicorn, Python standard library, pytest, MLX (`mlx_lm.server`) on the demo MacBook.

## 5. Measurements

All numbers in this README were measured at tag measured-2026-11-28.

Leak = a case with at least one sensitive item whose outgoing text still contains one (inflected and variant forms count). Blocked = a case that could go out (`frei` or `bereinigt`) but stayed inside. Over-marking = a marker covers something not personal (diagnosis, authority, dose). Schema-conformant output = model outputs that follow the output schema (known type, person a number or null); "Parses as JSON" in `result.md` only says the output is parseable JSON; `–` where no model answers. Latency = median per case.

Test set **devtest v1**: 120 invented cases from our own generator (`data/make_testset.py`, sha256 `f518928d…`); the generator's sentence shapes are known to us, so treat these as development numbers.

Uncertainty: each rate rests on a few dozen cases (83 leak-relevant, 84 that may go out).

**Near and far.** Leak counts are reported in two strata: **near training/test data** (the case's scaffold resembles a line of the run's seed or of its Distil test set with similarity ≥ 0.9; `measure.py --near-ref <file>` per reference, `--near-threshold 0.9`; for new seed lines `tools/ueberlapp.py`) and **far** (all other cases). Tables and sentences marked **far** count only far cases. The devtest v1 tables below predate the near/far split and count all cases (pooled).

### Seed v1 · set v1

Table to be regenerated from one measure.py run at the freeze commit.

Without the safety net:

| Version (seed/set) | commit | detector | leak n/N (%) · all cases | blocked n/N (%) · all cases | over-marking · all cases | output check (v1 rule) | latency |
|---|---|---|---|---|---|---|---|
| –/v1 | `b16ffc4` | regex | 39/83 (47.0 %) | 2/84 (2.4 %) | 4/120 (3.3 %) | – | <1 ms |
| –/v1 | `b16ffc4` | base Qwen3-0.6B | 29/83 (34.9 %) | 16/84 (19.0 %) | 4/120 (3.3 %) | 119/120 parsed (v1 rule: decision + findings list; type and person not checked) | 337 ms |
| v1/v1 | pending | tuned Qwen3-0.6B (Distil) | pending | pending | pending | pending | pending |

With the safety net (compare only within this table):

| Version (seed/set) | commit | detector | leak n/N (%) · all cases | blocked n/N (%) · all cases | over-marking · all cases | output check (v1 rule) | latency |
|---|---|---|---|---|---|---|---|
| –/v1 | `6bdfde0` | net only (model never reports) | 24/83 (28.9 %) | 36/84 (42.9 %) | 0/120 (0.0 %) | – | <1 ms |
| –/v1 | `b16ffc4` | base Qwen3-0.6B + net | 13/83 (15.7 %) | 28/84 (33.3 %) | 4/120 (3.3 %) | 119/120 parsed (v1 rule: decision + findings list; type and person not checked) | 337 ms |
| v1/v1 | pending | tuned Qwen3-0.6B + net | pending | pending | pending | pending | pending |

Sources: `messung/devtest-v1-base-qwen3-0.6b/result.md` (committed in `b16ffc4`; written before the tool recorded commit hash and raw outputs). "net only" re-run with the current tool at `6bdfde0`.

### Seed v1 · set v2 (run 1 on devtest v2)

Table to be regenerated from one measure.py run at the freeze commit.

Source: `messung/devtest-v2-v2schueler-4f7f42a/result.md` (regex, base Qwen3-0.6B, tuned run 1 on seed v1, net only and both models + net, all in one run). devtest v2 reuses 7 cases of v1 verbatim and 31 share a v1 template (>=0.9); the door was tuned on v1.

> One run on devtest v2 at door `4f7f42a` (120 invented cases), MLX bf16, temperature 0, one run per model; counts are n of N,
> differences paired on the same cases. "Far" = the 85 cases whose scaffold is below 0.9 similarity to every seed and Distil
> test example of seeds v1 and v2 (`distil/train.jsonl`, `distil/test.jsonl`, `distil/seed-v2/train.jsonl`, `distil/seed-v2/test.jsonl`).
> On the 85 far cases, the fine-tuned Qwen3-0.6B (seed v1) made the exact decision in 65 cases against 47 for its untuned base, and of the 70 texts there that may go out (26 as they are, 44 after masking) it held back 6 instead of 17 (paired exact McNemar p = 0.0014 and p = 0.0074).
> Leaks are not separable at this size (13 against 19 of the 59 far cases with sensitive items); with the regex safety net in the door the model does not measurably lower leaks (8 of 59 against 9 for the net alone), but it cuts the far texts held back that may go out from 37 to 10 of 70.
> Model choice is made on devtest v2 with the four seed-v2 students, never on the blind set.

### Seed v2

Table to be regenerated from one measure.py run at the freeze commit.

Same seed v2, each student with its own synthetic generation; one run per student, so a difference between students is this trained model, not seed v2 as such.

Without the safety net:

| Version (seed/set) | commit | detector | leak n/N (%) | blocked n/N (%) | over-marking | schema-conformant output | latency |
|---|---|---|---|---|---|---|---|
| v2/TODO | pending | tuned Qwen3-1.7B | pending | pending | pending | pending | pending |
| v2/TODO | pending | tuned Qwen3-0.6B | pending | pending | pending | pending | pending |
| v2/TODO | pending | tuned Qwen3.5-2B | pending | pending | pending | pending | pending |
| v2/TODO | pending | tuned SmolLM2-135M | pending | pending | pending | pending | pending |

With the safety net:

| Version (seed/set) | commit | detector | leak n/N (%) | blocked n/N (%) | over-marking | schema-conformant output | latency |
|---|---|---|---|---|---|---|---|
| –/TODO | pending | net only | pending | pending | pending | – | pending |
| –/TODO | pending | base + net (same base as each student) | pending | pending | pending | pending | pending |
| v2/TODO | pending | tuned Qwen3-1.7B + net | pending | pending | pending | pending | pending |
| v2/TODO | pending | tuned Qwen3-0.6B + net | pending | pending | pending | pending | pending |
| v2/TODO | pending | tuned Qwen3.5-2B + net | pending | pending | pending | pending | pending |
| v2/TODO | pending | tuned SmolLM2-135M + net | pending | pending | pending | pending | pending |

### Seed v3 (not yet run)

`distil/seed-v3/` (seed v2 unchanged plus 12 lines, see its `README.md`): seed v3 was written after inspecting the misses on devtest v2; its devtest v2 numbers are optimistic, the blind set is the honest figure. No model has been trained on it yet.

### Distil's own metric

Distil's own metric (LLM-as-judge), run 1 (seed v1, Qwen3-0.6B): 0.44 → 0.875 (`messung/distil-lauf1-seed-v1/metrics.json`). Distil's test set comes from our own data (`distil/test.jsonl` is the generator set `data/devtest.jsonl`, built by the same team that wrote the seed), so this is not an independent test.

## 6. Known limits

- **Two deliberately relaxed spots in the safety net** (`core/endpruefung.py` `_zaehlt`): a date after today does not count as a date of birth (it is a deadline: on 28.11.2026 "Kontrolle am 15.12.2026" goes out, "Kontrolle am 20.11.2026" is held); an id pattern counts only if it contains a digit ("in diesem Fall wurde" is not an id). In return a date up to today without any keyword counts as a possible date of birth and holds the text, even when it is plainly an appointment or a prescription date ("Kontrolle am 27.11.2026, nüchtern?", "Rezept vom 27.11.2026 gültig bis wann?", written on 28.11.2026; today's date as well) (known limit, 9 cases).
- **Regex limits:** the safety net only sees patterns (dates, phones, e-mail, ids, titled names; addresses only in one narrow form, see below). A bare name without a title, or a detail paraphrased beyond recognition ("born in spring of '58"), is caught only if the model points at it. The same goes for digits spelled out as words: "Tel null eins sieben null, eins zwei drei vier fuenf sechs sieben" goes out, and so does the spelled-out repeat of a reported value ("Geb. 03.04.1950, dritter vierter neunzehnhundertfuenfzig") (known limit, 4 cases).
- **Masking:** every occurrence the code can recognise is masked; what still slips through is the leak rate above. If only an inflected form of a name is known, it comes back as written. If the model reports only the surname, an unreported first name next to it goes out: with only "Şahin" reported, "Kopie an Ayşe Şahin" leaves as "Kopie an Ayşe ⟦NAME_1⟧" (known limit, 1000 of 1600 sentences in the pruef-16 `melde_sweep.py`).
- **Unnecessarily blocked:** the door errs towards keeping text inside. On devtest v2 at `4f7f42a`, with the net it holds 10 of the 84 requests that may go out with the trained model (tuned v1), 29 of 84 with the base model and 40 of 84 when no model reports anything (net only) (`messung/devtest-v2-v2schueler-4f7f42a/result.md`). In the probe scripts, 13 sentences that could go out are held and accepted as the price: a reported name inside an everyday word ("Herr Lange fragt: wie lange wirkt Ibuprofen?", "Frau Anna Wiesmann: Annahme der Ueberweisung"), a title used as a form of address ("Herr Doktor, ist Ibuprofen 400 bei Fieber ok?"), a past vaccination date ("Impfung am 1.10. oder 15.10.2026") and a number next to a case or invoice word ("Der Fall eines Kindes mit 39,5 Fieber", "Rechnung bitte bis 2026 aufbewahren?") (known limit, 13 cases).
- **Script bar (what is not explicitly allowed is held):** the door allows Latin, including European, Turkish and Central Asian letters, and Cyrillic; any other script, Private Use and unassigned code points hold the text. That holds text that could go out: a flag emoji ("🇩🇪"), enclosed letters ("🅽🅸🅺🅾🆂"), µ or a Roman-numeral letter inside a word ("Mµller"), a word mixing Latin and Cyrillic letters ("Лiкар" with a Latin i), the Ossetian letter Ӕ, a lone stress mark in Cyrillic text, combining letters without a base letter, variation selectors outside an emoji, a lone surrogate, and two Greek letters in a row ("αβ-T-Zellen") (known limit, 13 cases). Greek passes only as a single letter (α β γ δ Δ µ μ). Known gap: a mixed word whose parts are joined by a hyphen, a digit, a prime (′) or a hair space is read as separate words, so a single Greek letter attached that way passes ("Anna-α").
- **Final check holds text that could go out (false holds):** a reported name makes look-alike everyday words count as its case forms. Class B: Яна → на, Ада → адже, Оля → олію, Сомов → сомневается, Imhof → im Hof; also Eva → Eve (known limit, 5 cases in the pruef-16 gauntlet). "has an" holds Hasan (two whole words in a row spell the name). A reported name of 4 or more letters also holds a word that contains it ("Berg" in "Bergtour", "Rose" in "rosehip"), a reported name that is an everyday word holds it as a whole word ("Will" in "he will need"), a short name plus a listed ending holds the everyday word it spells ("Ali" → "ale", "Can" → "cani", "Ela" → "eli"), and a name form holds a month or common name ("Juli" when Юлия is reported) (known limit, 16 cases). A capitalised particle at sentence start ("Der Befund…", "Von Montag…", "Ten days…") holds when a reported name carries that particle: in 24 invented de/en probe sentences with such a name, 23 of 23 sentences that start with the particle capitalised are held; the development sets contain no name with a particle (0 cases).
- **Final check misses (leaks):** "Als" as a case form of a reported Al leaves; Лев → Льва (stem change) is not recognised (known limit, 1 case); a French transliteration of a Cyrillic name (Юлия as "Ioulia") is not matched (known limit, 1 case; probes umschrift/U2, regeln/KB7). The case endings are a closed list, so a pet form with an ending not on it leaves: with "Jan Kowalski" reported, "Janek ruft morgen an" sends "Janek" out (known limit, 1 case). A Polish inflection split by a space is not joined: with "Anna Kowalska" reported, "Kowal skiej" goes out (known limit, 1 case). The domain of a reported e-mail address that stands alone elsewhere in the text is not masked: "Mail an lena@kroll-praxis.de bitte, die Fotos liegen auf kroll-praxis.de" sends "kroll-praxis.de" out (known limit, 1 case, DO1).
- **Inflected forms of a reported name (Polish)** (case KL-PL1): a name the model DID report still leaves in some regular Polish case forms. Family names in -ska / -cka / -dzka leave in the genitive / dative / locative -skiej / -ckiej / -dzkiej: with "Kowalska" reported, "wynik dla Kowalskiej jest gotowy" goes out (4 of 4 such names: Kowalska, Wiśniewska, Nowicka, Zawadzka); the first name "Anna" leaves as "Anny" and "Annie". In all, 6 of 20 regular Polish forms leave (pruef-16 beugung_sweep at 931b428); Russian, Ukrainian, Turkish, German and English regular forms: 0 of 30. Stem changes leave as well: with "Kowalski" reported, "Kowalscy" goes out, with "Kowalscy" reported, "Kowalskiego" goes out (2 of 3 probes), as does Лев → Льва. Found after the freeze; per decision 17:37 it is documented, not patched, so the blind measurement at 931b428 stays valid.
- **Safety net holds text that could go out (false holds):** "Frau Doktor" counts as a titled name, "20000 Einheiten" as an address. A title plus a noun with no name behind it counts the same way: "Herr Doktor", "Herr Kollege", "Frau Kollegin", "Herr Professor", "Frau Oberärztin", "Frau Patientin" and "Pani Pielęgniarka" are held, as are "Frau Professorin", "Pan Doktor", "Pani Doktor" and "Pani Magister" below (known limit, 12 cases in the pruef-16 gauntlet). A title of the closed list (Frau, Herr, Mr, Mrs, Ms, Dr., Prof., Professor, Doctor, Pan, Pani, Panią, Pana, Panem, Panie, Państwo, Bay, Bayan, пан, пані, ...; also "Dr.Weber" without a space, behind a particle such as "von der" or "zu") before any capitalised word counts as a titled name, so "Bay Area" and "Peter Pan Syndrome" are held, and so is a staff name behind "Dr. med." that the model does not report ("Dr. med. Mueller sen. behandelt"; staff names are details by the prompt). Behind a title the door always holds, there is no brand exception: "Dr. Theiss Venen Gel", "Dr. Google sagt", "Dr. Oetker Pudding", "Dr. Scholl Einlagen", "Dr. Hauschka Creme", "Dr. Schär", "Dr. Wolff", "Dr. Kade", "Dr. Loges" are held; so are "Pan Tadeusz" (a book), "Ms Excel", "Frau Professorin", "Pan Doktor", "Pani Doktor", "Pani Magister", "Ist der Herr zu Hause?" and an id that looks like an IBAN ("Hersteller-Code DE12ABCDEFGHIJK") (known limit, 21 of 21 counted at the door with a silent model stand-in, `tests/rot_test_zweitblick.sh`). In the pruef-16 gauntlet at `931b428` this rule holds 12 sentences without a person, among them "Pan American flights, can I take insulin on board?" (known limit, 12 cases). The particle "von" behind a title also makes the next capitalised word a titled name: "Herr von Beruf Lehrer, Blutdruck?" is held (known limit, 1 case in the pruef-16 gauntlet). A long digit run in a sentence without any person counts as an id and holds the text: an invoice, order or lot number ("Rechnungsnummer 20251203007, Betrag falsch?", "Auftragsnummer 73019284456 fürs Labor", "Lot number 5182736490 recalled, what now?") or a mistyped lab value ("Laborwert 0613027000") (known limit, 6 cases in the pruef-16 gauntlet). An IBAN without keyword is recognised by its form alone (country code, 2 digits, 11 to 30 letters or digits); the net does not check the mod-97 checksum at all (a valid "DE89370400440532013000" without keyword is held the same way), so a lot or manufacturer code in that form holds the text: "Hersteller-Code DE12ABCDEFGHIJK auf der Packung?" (known limit, 1 case).
- **Safety net misses:** short licence plates (`B-AB 12`) are not caught (known limit, 1 case). A date of birth written with spaces instead of dots goes out ("geb. 3 4 1950") (known limit, 1 case). Phone / digit-run rule: a gap between two digit groups is at most 8 characters that are neither letter nor digit, as written or after NFKC, so a multi-part emoji (❤️, 👍🏽, #️⃣) is one gap and the number is held; a longer one is not: an emoji of 7 code points (a kiss with two skin tones, 👩🏻‍❤️‍💋‍👨🏼) plus the two spaces around it is a gap of 9 > 8, and the number goes out (known limit, 1 case in the pruef-14 probe, EM9-1); a sign that NFKC turns into letters counts as a letter and breaks the number: "0170₨1234567" (₨ = "Rs") or "0170℀1234567" goes out (known limit, 2 of 30 symbol categories in the pruef-9 separator probe, ZT-Sc-TEL and ZT-So-TEL). In return a dose series written with unit signs ("100㎎, 200㎎, 400㎎", ㎖, ㎏, ℃) goes out like "100mg, 200mg, 400mg"; "120… 118… 117…" (… is no letter) is held. A dose scheme with a unit right behind it (mg g µg mcg ml IE I.E. IU mmol, at most one space) is no phone number ("Metformin 500-500-1000 mg", "Heparin 5000-7500-10000 IE") unless a phone keyword stands in the 30 characters before it, it starts with + or 00, a digit group has more than 5 digits or a separator between the groups holds no dash or slash; so "0170 1234567 mg" and "030 12345678 mg" stay inside, while a bare short number with dashes ("0170-12345 mg", "Rueckruf 0170-12345 mg": "Rueckruf" is no phone keyword) goes out (known limit, 1 of 1 counted at the door). So does a full number split by dashes into groups of at most 5 digits right before a unit: "Metformin 0170-123-4567 mg" goes out (known limit, 1 probe). In return a dose series separated only by spaces or dots is held: "Ibuprofen 400 600 800 mg", "Heparin 5000 7500 10000 IE", "Ibuprofen 400.600.800 mg" (known limit, 5 of 5 such series counted at the door, pruef-14 DS12). A section or study number with dots behind "Nr." / "number" reads as an id and is held: "Empfehlung Nr. 2.1.3 der Leitlinie?", "Leitlinie Nr. 2.1.3 Empfehlung?", "Studie Nr. 12.345, Ergebnis?", "Sample number 2 5.6 mmol/l" (known limit, 4 of 4 counted at the door, pruef-14 H2-K5, H2-K6). Obfuscated e-mail: "info at domain.de" with a plain local part passes (known limit, 2 cases in the pruef-16 gauntlet), while "meet at Anna dot com" is held (a false hold) (known limit, 6 cases in the pruef-16 gauntlet); addresses without a TLD, with a spelled-out local part or split across a line break are not caught.
- **Safety net misses, second look by two other model families (zweitblick-1 at `f224a40`; counted at the door with a silent model stand-in, `tests/rot_test_zweitblick.sh`):** addresses: the net does not recognise addresses; that is the model's job (its only address pattern is a one-word street name ending in -straße / -weg / -gasse / ... with a house number, or a five-digit postcode before a word), so "am Kurfürstendamm 48", "Am Markt 12", "1060 Wien", "ul. Długa 7", "14 Elm Road, Leeds LS6 2AB" and "Berliner Straße 12" go out (known limit, 6 of 6). A mobile number without a leading 0 in one or two groups goes out: PL "604882913", TR "532 4819203", US "415-8901234" (known limit, 3 of 3). A short callback number that does not stand right behind its keyword goes out: "Rückrufnummer der Patientin, 34 56 78" (known limit, 1 of 1). A birth year behind "Jahrgang" goes out ("Jahrgang 1964"; "Jg. 1964" is held) (known limit, 1 of 1). A slash date with the birth keyword earlier in the sentence, not right before it, goes out ("The date of birth on the form is wrong ... correct it to 03/04/1950"; a slash date without a keyword is free on purpose, fractions like 1/2) (known limit, 1 of 1). An id behind a keyword outside the closed list goes out ("claim ID 7731220458") (known limit, 1 of 1); the list is IBAN, PESEL, Steuer-ID, Steuernummer, NHS, member ID, TC Kimlik, Versichertennummer / Versicherten-ID (a run of 8 to 34 letters and digits, at least 7 digits, also without spaces), plus an IBAN without keyword (country code, 2 check digits, 11 to 30 characters, upper case). A two-digit birth year with a month name is held only behind a birth keyword ("geb. 14. Mai 64", "born 14 May 64"). In return, behind a birth keyword any two-digit number right after the month counts as that year: "Geburtstag am 14. Mai, 30 Gäste, welcher Kuchen?" is held (a false hold), while "Geburtstag am 14. Mai, wie viel Kuchen?" goes out (known limit, 1 probe).
- **Safety net misses, pruef-16 gauntlet at `7c68a7e`** (net alone, the model reports nothing): a number behind a Cyrillic policy keyword (полис / поліса) goes out, the keyword is not on the closed list ("Полис ОМС 6127 3348 9051 2274, примут ли его?", "Номер поліса 6127334890512274, чи дійсний він?") (known limit, 2 cases). A bare PESEL or Steuer-ID without any keyword goes out ("e-recepta dla 92071803456", "Bitte 58149203761 im Antrag eintragen"; only an IBAN counts without keyword) (known limit, 2 cases). A PESEL grouped with a space goes out, the rule reads the number only in one piece ("PESEL: 920718 03456") (known limit, 1 case). A role word, or a title behind the name, outside the title list plus a name goes out: "Patient Weber", "Oberarzt Kraus", "Dipl.-Psych. Weber", "Ayşe Hanım"; that is the model's job, and with the model reporting the name it is masked (known limit, 4 cases). A title outside the closed list before a name also goes out when the model reports nothing: "Hrn. Müller", "Miss Patel", "Sayın Yılmaz", "Sn. Yılmaz", "lek. Nowak", "mgr Kowalska", "д-р Иванов", "Господин Иванов", "Госпожа Петрова", "Panowie Kowalscy" (known limit, 10 cases); with the model reporting the name, all 10 are masked. An id that stands more than 20 characters behind its keyword goes out ("Die Fallnummer, die oben auf dem Schreiben der Kasse steht, lautet 2031-0472") (known limit, 1 case). Dingbat digits (circled digits such as "⓿❶❼⓿ ❷❸❹❺❻❼❽") are not folded to digits by NFKC, so a phone number written in them goes out (known limit, 1 case).
- The way back warns when the cloud answer simply does not repeat a marker (for example the birth date); damaged markers appear in the same list. Swapped markers (the cloud answer puts ⟦NAME_2⟧ where ⟦NAME_1⟧ stood) are restored as written and raise no warning.

## 7. Honest note

A reviewer found six lines in seed v1 (`distil/train.jsonl`) that contained literals from the task brief itself, the same examples a blind test set would be written from. Seed v2 replaces them. That is why every number in this README carries its seed version, and seed v1 and seed v2 numbers stand in separate tables.

## 8. Disclosure

Platform rule: "built at this hackathon, boilerplates allowed".

The **first commit** of this repo is a generic scaffold our team prepared before the event (25 Nov 2026, AI-assisted), with no task logic, no task text and no product name: folder tree, web frame (`app/`: health, info, static pages, JSON logging, config from env), `start.sh`, a generic comparison harness (`messrahmen/`), one probe script per partner API (`proben/`), generic partner building blocks (`app/bausteine/`), a design kit (`design/`), tests and German doc templates (`docs/abgabe-checkliste.md`, `docs/video-ablauf.md`, `docs/konten-und-schluessel.md`). Its comments are in German.

The generic part of the design kit (`design/kit/`) was prepared by our team before the event. The two-window Airlock page and its kit additions under `static/kit/` (for example the Airlock block in `kit.js` and `tokens.css`) were written on 28 Nov (commit `28e4427`).

Everything that solves the task (idea, `core/`, `measure.py`, `distil/`, `data/`, the API, the page, this README) was written on 28–29 Nov 2026; see the commit history from the second commit on. Fonts: SIL OFL (licences in `static/kit/schrift/`).

All data is invented: names, dates and numbers are made up (insurance numbers use the invalid prefix `Z0000`, phones `030 0000 …`, mail `example.org`).

## Team
LPAI Solutions · Sebastian Wlosczyk, building with AI coding agents (Claude Code)

## 9. Credits

Voice: Malika, synthesised with Gradium

With thanks to Malika. None of this would exist without her support.
