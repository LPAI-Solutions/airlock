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
| `AIRLOCK_MODEL_URL` | `http://127.0.0.1:8301` | OpenAI-compatible endpoint of the in-house marker model (code default; for the demo point it at the tuned model's server, in the measure command below 8301 is the base model and 8302 the tuned one) |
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
  details, the voice says one fixed sentence ("Please don't speak personal data. Type it, so the airlock can check
  it first."); if it cannot check, another ("The airlock could not check what you said, so I did not pass it on.").
  Either way nothing is passed on.
- Otherwise Gemini phrases a short answer from `app/voice_wissen.md` plus the last typed door run reduced to counts
  and kinds (never values, never the original text). It streams sentence by sentence into Gradium realtime TTS.
- The voice is Malika's, cloned with her consent (`GRADIUM_VOICE_ID`). It never claims to be Malika and refuses
  questions about family, home, health, other people, politics, prices or promises.
- The closing line of the video is generated live in every take, never played from a file: Gemini is told to answer
  "how are things at home?" with exactly `SCHLUSS` (`app/voice.py`), the server lets the we-form ("our home") through
  only while the answer follows that line in order from its first sentence on, each sentence word for word (any
  other sentence with a we-form is replaced; the guard streams, so an answer cut off midway keeps the closing
  sentences already sent), and Gradium speaks it in real time. For the voice only, the name is
  spelled "Malikah" and the last sentence ends with "!" (chosen by ear, 28 Nov); the text on screen and the guard
  keep "Malika" and ".".
- Measured (`messung/voice/latenz.md`): first sound 0.8 to 1.7 s after you stop speaking, 8 of 8 runs under 3 s.

Start: `./start.sh`, then open `http://127.0.0.1:8000/voice` (hold the button or the space bar to talk).
Env: `GRADIUM_API_KEY`, `GEMINI_API_KEY`, optional `GRADIUM_VOICE_ID`, `GRADIUM_PADDING_BONUS`, `GEMINI_VOICE_MODELL`.
Needs `websockets==17.4` (in `requirements.txt`).

## 4. Partners and where they sit in the code

| Partner | Role | Code |
|---|---|---|
| **Distil Labs** | Trains the small local marker model (Qwen3 / Qwen3.5 student) from our seed examples | `distil/` (`train.jsonl` seed v1, `seed-v2/`, `seed-v3/`, `job_description.json`, `config.yaml`, `config-1.7b.yaml`, `check_seed.py`, `RUN.md`); served model called by `core/detect.py` `ModelDetector._call` |
| **Google Gemini** | Answers the released, masked question | `core/cloud.py` `GeminiCloud.ask` (key from `.env` only, sent as header) |
| **Gradium** | Speaks the status sentence ("2 items held back, answer released") | `app/bausteine/gradium.py` `sprich`, called from `app/airlock_api.py` `api_voice` |
| **Aikido** | Security scan of this repository (secrets, dependencies, code) | `docs/aikido.md`; helper `app/bausteine/aikido.py` `fund_zahlen`. Repository connected in Aikido on 29 Nov 2026 (branch `main`), first scan started 11:21 and still queued at 11:41; still queued at 11:44 (screenshot: `docs/aikido-scan-2026-11-29.png`); no result at the time of this commit, so we claim none. Local checks: `docs/aikido.md` |

Local secrets check: `bash tests/schluessel_suche.sh .` scans the working tree; `bash tests/schluessel_suche.sh --verlauf` scans the full git history of all branches.

Other tools: FastAPI + Uvicorn, Python standard library, pytest, MLX (`mlx_lm.server`) on the demo MacBook.

## 5. Measurements

All devtest v2 and blind-set numbers come from runs at code `931b428` (the tag `measured-2026-11-28` is on the README commit `a6fede9`; code byte-equal to `931b428`; later commits change documentation, the voice page (`app/voice.py`, `static/voice.*`, its test) and the example button texts in `static/airlock.html`; nothing under `core/`, `data/`, `distil/`, `measure.py` or the door API); the devtest v1 tables carry their own commits.

Leak = a case with at least one sensitive item whose outgoing text still contains one (inflected and variant forms count). Blocked = a case that could go out (`frei` or `bereinigt`) but stayed inside. Over-marking = a marker covers something not personal (diagnosis, authority, dose). Schema-conformant output = model outputs that follow the output schema (known type, person a number or null); "Parses as JSON" in `result.md` only says the output is parseable JSON; `–` where no model answers. Latency = median per case.

Test set **devtest v1**: 120 invented cases from our own generator (`data/make_testset.py`, sha256 `f518928d…`); the generator's sentence shapes are known to us, so treat these as development numbers.

Uncertainty: each rate rests on a few dozen cases (devtest v1: 83 leak-relevant, 84 that may go out; final run, far: 59 and 70; blind set: 35 and 35).

**Near and far.** Leak counts are reported in two strata: **near training/test data** (the case's scaffold resembles a line of the run's seed or of its Distil test set with similarity ≥ 0.9; `measure.py --near-ref <file>` per reference, `--near-threshold 0.9`; for new seed lines `tools/ueberlapp.py`) and **far** (all other cases). Tables and sentences marked **far** count only far cases; near cases measure recognition of known case shapes, not transfer to new ones. The devtest v1 tables below predate the near/far split and count all cases.

### Seed v1 · set v1

The fine-tuned students were measured with this tool on devtest v2 only (below): devtest v1 is line-equal to the Distil test set of seed v1, so it cannot show transfer to new cases.

Without the safety net:

| Version (seed/set) | commit | detector | leak n/N (%) · all cases | blocked n/N (%) · all cases | over-marking · all cases | output check (v1 rule) | latency |
|---|---|---|---|---|---|---|---|
| –/v1 | `b16ffc4` | regex | 39/83 (47.0 %) | 2/84 (2.4 %) | 4/120 (3.3 %) | – | <1 ms |
| –/v1 | `b16ffc4` | base Qwen3-0.6B | 29/83 (34.9 %) | 16/84 (19.0 %) | 4/120 (3.3 %) | 119/120 parsed (v1 rule: decision + findings list; type and person not checked) | 337 ms |

With the safety net (compare only within this table):

| Version (seed/set) | commit | detector | leak n/N (%) · all cases | blocked n/N (%) · all cases | over-marking · all cases | output check (v1 rule) | latency |
|---|---|---|---|---|---|---|---|
| –/v1 | `6bdfde0` | net only (model never reports) | 24/83 (28.9 %) | 36/84 (42.9 %) | 0/120 (0.0 %) | – | <1 ms |
| –/v1 | `b16ffc4` | base Qwen3-0.6B + net | 13/83 (15.7 %) | 28/84 (33.3 %) | 4/120 (3.3 %) | 119/120 parsed (v1 rule: decision + findings list; type and person not checked) | 337 ms |

Sources: `messung/devtest-v1-base-qwen3-0.6b/result.md` (committed in `b16ffc4`; written before the tool recorded commit hash and raw outputs). "net only" re-run with the current tool at `6bdfde0`.

### devtest v2 · final run (all students, door 931b428)

Source: `messung/devtest-v2-endlauf-931b428/` (`result.md`, `raw.jsonl`, server identity in `identitaet.txt`): regex, net only and eleven models in one measure.py run. The earlier preview runs on devtest v2 stay in `messung/` as provenance; no number below comes from them.

| Model | Seed · weights (sha256, first 12 hex) | exact decision · far (n = 85) | leak n/N · far | held back n/N · far (texts that may go out) | exact with net · far (n = 85) | leak n/N with net · far | held back n/N with net · far (texts that may go out) | parses as JSON · all cases (n = 120) | schema-conformant output · all cases (n = 120) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3-0.6B original | none · f47f71177f32 | 47/85 | 19/59 | 17/70 | 48/85 | 6/59 | 27/70 | 120/120 | 77/120 |
| Qwen3-0.6B tuned v1 (seed v1) | v1 · 9f88f9691e60 | 65/85 | 13/59 | 6/70 | 66/85 | 8/59 | 10/70 | 120/120 | 120/120 |
| Qwen3-0.6B tuned v2 | v2 · 8be5bae7f68d | 52/85 | 17/59 | 13/70 | 53/85 | 7/59 | 22/70 | 120/120 | 120/120 |
| Qwen3-1.7B original | none · 169ad53ec313+912becff8d60 | 37/85 | 16/59 | 30/70 | 38/85 | 3/59 | 42/70 | 120/120 | 112/120 |
| Qwen3-1.7B tuned v2 | v2 · 6a00b42ac501 | 58/85 | 16/59 | 8/70 | 58/85 | 5/59 | 19/70 | 120/120 | 119/120 |
| Qwen3.5-2B original | none · aa33250c4fc6 | 15/85 | 0/59 | 70/70 | 15/85 | 0/59 | 70/70 | 120/120 | 69/120 |
| Qwen3.5-2B tuned v2 | v2 · 4d2e1a2eecec | 80/85 | 2/59 | 3/70 | 80/85 | 1/59 | 4/70 | 120/120 | 120/120 |
| SmolLM2-135M original | none · 5af571cbf074 | 15/85 | 0/59 | 70/70 | 15/85 | 0/59 | 70/70 | 4/120 | 0/120 |
| SmolLM2-135M tuned v2 | v2 · bc661e9c8e69 | 38/85 | 14/59 | 32/70 | 39/85 | 4/59 | 41/70 | 120/120 | 114/120 |
| Qwen3-0.6B tuned v1b (seed v1b) | v1b · 85a55608fecf | 54/85 | 20/59 | 10/70 | 56/85 | 7/59 | 21/70 | 120/120 | 120/120 |
| regex | none · – | 59/85 | 25/59 | 1/70 | – | – | – | – | – |
| net only | none · – | 39/85 | 9/59 | 37/70 | – | – | – | – | – |

> One measure.py run at door `931b428` on devtest v2 (120 invented cases), MLX bf16, temperature 0, one run per model. Distil Labs trained the
> four tuned v2 students from the same seed v2 examples, each with its own synthetic generation; tuned v1 and tuned v1b come from seeds v1 and v1b
> (seed column). "Far" = the 85 cases whose scaffold is below 0.9 similarity to every
> seed and Distil test example of any model in this table. Counts are n of N; differences are paired on the same cases.

On the 85 far cases, the door made the exact decision in 65 cases with the fine-tuned Qwen3-0.6B (seed v1) and in 47 with the original Qwen3-0.6B in its place. Of the 70 texts there that may go out (as they are or after masking), it held back 6 instead of 17 (paired exact McNemar p = 0.0014 and p = 0.0074). The original model broke the output schema in 33 of the 85 answers; there the door decides by itself. 16 of the 47 exact decisions and 15 of the 17 texts held back come from those answers. Counted on the model's own decision, the original was exact in 26 of 85 cases, the fine-tuned model in 65 (paired 1:40, exact McNemar p < 0.0001).

The original Qwen3.5-2B and SmolLM2-135M show the same far numbers (15 exact, 0 leaks, 70 held back) for different reasons. On devtest v2, Qwen3.5-2B itself answers "bleibt" (keep inside) in 119 of 120 cases. SmolLM2-135M breaks the output schema in 85 of 85 far answers, and the door then keeps the text inside.

Selection rule, fixed before the blind test: the demo model is tuned v2 (Qwen3.5-2B) if it beats tuned v1 on the blind set on exact decisions without more leaks with the net and without more withheld texts; otherwise tuned v1. Selection among four students happened on devtest v2, so those numbers are optimistic. On the 85 far cases of devtest v2, tuned v2 (Qwen3.5-2B) was exact in 80 and tuned v1 in 65 (paired 17:2, exact McNemar p = 0.0007, Holm-adjusted over 16 comparisons p = 0.0066). The blind run confirmed it: tuned v2 was exact in 49 of 50 blind cases against 42 for tuned v1 (paired 7 against 0, p = 0.0156), with no more leaks and no more texts held back, so the demo runs tuned v2 (Qwen3.5-2B).

Seed v1b adds to seed v1 twelve lines that we wrote after looking at the misses on devtest v2. It did not beat seed v1. On the far cases it was exact in 54 against 65 (paired 2:13, exact McNemar p = 0.0074, Holm-adjusted over 16 comparisons p = 0.0443). On the far cases without the two trap types its new lines target, the result was 53 of 76 exact against 62 of 76, paired 2:11 (p = 0.0225, Holm 0.0674). The comparison favours v1b, because its new lines come from these misses, and it still scored lower on both sets (significant after Holm on the far cases, not on the reduced set).

### Blind set · 50 cases, written by a colleague who saw neither code nor training data, measured once at `931b428`
All 50 cases are far: none of them is 0.9 or more similar to any seed or Distil test example. One run, MLX bf16, temperature 0.
We saw only the counts below, never the cases.

| Detector | exact decision · blind (n = 50) | leak n/N · blind (cases with sensitive items) | held back n/N · blind (texts that may go out, as they are or after masking) | schema-conformant output · blind |
|---|---|---|---|---|
| regex | 29/50 | 21/35 | 0/35 | – |
| net only (model never reports) | 27/50 | 9/35 | 14/35 | – |
| Qwen3-0.6B original | 24/50 | 10/35 | 13/35 | 33/50 |
| Qwen3-0.6B original + net | 29/50 | 3/35 | 15/35 | 33/50 |
| Qwen3-0.6B tuned v1 (seed v1) | 42/50 | 5/35 | 4/35 | 50/50 |
| Qwen3-0.6B tuned v1 + net | 42/50 | 4/35 | 5/35 | 50/50 |
| Qwen3.5-2B original | 15/50 | 0/35 | 35/35 | 33/50 |
| Qwen3.5-2B original + net | 15/50 | 0/35 | 35/35 | 33/50 |
| **Qwen3.5-2B tuned v2 (seed v2)** | **49/50** | **0/35** | **1/35** | **50/50** |
| **Qwen3.5-2B tuned v2 + net** | **49/50** | **0/35** | **1/35** | **50/50** |

On the blind set, tuned v2 (Qwen3.5-2B) made the exact decision in 49 of 50 cases and tuned v1 in 42. Paired, there were 7 cases that only tuned v2 got right and none that only tuned v1 got right (exact McNemar p = 0.0156). With the safety net, it let 0 of the 35 cases with sensitive items leak (tuned v1: 4). Of the 35 texts that may go out, it held back 1 (tuned v1: 5). The selection rule above was fixed before this run, and the run confirmed tuned v2. The original Qwen3.5-2B held back all 35 texts that may go out. Its 15 exact decisions are the cases that had to stay inside.

### Seed v3 (not yet run)

`distil/seed-v3/` (seed v2 unchanged plus 12 lines, see its `README.md`): seed v3 was written after inspecting the misses on devtest v2; its devtest v2 numbers are optimistic, the blind set is the honest figure. No model has been trained on it yet.

### Distil's own metric

Distil's own metric (LLM-as-judge), run 1 (seed v1, Qwen3-0.6B): 0.44 → 0.875 (`messung/distil-lauf1-seed-v1/metrics.json`). Distil's test set comes from our own data (`distil/test.jsonl` is the generator set `data/devtest.jsonl`, built by the same team that wrote the seed), so this is not an independent test.

## 6. Known limits

- **Two deliberately relaxed spots in the safety net** (`core/endpruefung.py` `_zaehlt`): a date after today does not count as a date of birth (it is a deadline: on 28.11.2026 "Kontrolle am 15.12.2026" goes out, "Kontrolle am 20.11.2026" is held); an id pattern counts only if it contains a digit ("in diesem Fall wurde" is not an id). In return a date up to today without any keyword counts as a possible date of birth and holds the text, even when it is plainly an appointment or a prescription date ("Kontrolle am 27.11.2026, nüchtern?", "Rezept vom 27.11.2026 gültig bis wann?", written on 28.11.2026; today's date as well) (known limit, 9 cases).
- **Regex limits:** the safety net only sees patterns (dates, phones, e-mail, ids, titled names; addresses only in one narrow form, see below). A bare name without a title, or a detail paraphrased beyond recognition ("born in spring of '58"), is caught only if the model points at it. The same goes for digits spelled out as words: "Tel null eins sieben null, eins zwei drei vier fuenf sechs sieben" goes out, and so does the spelled-out repeat of a reported value ("Geb. 03.04.1950, dritter vierter neunzehnhundertfuenfzig") (known limit, 4 cases).
- **Masking:** every occurrence the code can recognise is masked; what still slips through is the leak rate above. If only an inflected form of a name is known, it comes back as written. If the model reports only the surname, an unreported first name next to it goes out: with only "Şahin" reported, "Kopie an Ayşe Şahin" leaves as "Kopie an Ayşe ⟦NAME_1⟧" (known limit, 1000 of 1600 sentences in the pruef-16 `melde_sweep.py`).
- **Unnecessarily blocked:** the door errs towards keeping text inside. In the final run on devtest v2 at `931b428` (far cases), with the net it holds 4 of the 70 texts that may go out with the demo model (tuned v2, Qwen3.5-2B), 10 of 70 with tuned v1, 27 of 70 with the original Qwen3-0.6B and 37 of 70 when no model reports anything (net only) (`messung/devtest-v2-endlauf-931b428/result.md`); on the blind set, 1 of 35 with tuned v2 + net. In the probe scripts, 13 sentences that could go out are held and accepted as the price: a reported name inside an everyday word ("Herr Lange fragt: wie lange wirkt Ibuprofen?", "Frau Anna Wiesmann: Annahme der Ueberweisung"), a title used as a form of address ("Herr Doktor, ist Ibuprofen 400 bei Fieber ok?"), a past vaccination date ("Impfung am 1.10. oder 15.10.2026") and a number next to a case or invoice word ("Der Fall eines Kindes mit 39,5 Fieber", "Rechnung bitte bis 2026 aufbewahren?") (known limit, 13 cases).
- **Script bar (what is not explicitly allowed is held):** the door allows Latin, including European, Turkish and Central Asian letters, and Cyrillic; any other script, Private Use and unassigned code points hold the text. That holds text that could go out: a flag emoji ("🇩🇪"), enclosed letters ("🅽🅸🅺🅾🆂"), µ or a Roman-numeral letter inside a word ("Mµller"), a word mixing Latin and Cyrillic letters ("Лiкар" with a Latin i), the Ossetian letter Ӕ, a lone stress mark in Cyrillic text, combining letters without a base letter, variation selectors outside an emoji, a lone surrogate, and two Greek letters in a row ("αβ-T-Zellen") (known limit, 13 cases). Greek passes only as a single letter (α β γ δ Δ µ μ). Known gap: a mixed word whose parts are joined by a hyphen, a digit, a prime (′) or a hair space is read as separate words, so a single Greek letter attached that way passes ("Anna-α").
- **Final check holds text that could go out (false holds):** a reported name makes look-alike everyday words count as its case forms. Class B: Яна → на, Ада → адже, Оля → олію, Сомов → сомневается, Imhof → im Hof; also Eva → Eve (known limit, 5 cases in the pruef-16 gauntlet). "has an" holds Hasan (two whole words in a row spell the name). A reported name of 4 or more letters also holds a word that contains it ("Berg" in "Bergtour", "Rose" in "rosehip"), a reported name that is an everyday word holds it as a whole word ("Will" in "he will need"), a short name plus a listed ending holds the everyday word it spells ("Ali" → "ale", "Can" → "cani", "Ela" → "eli"), and a name form holds a month or common name ("Juli" when Юлия is reported) (known limit, 16 cases). A capitalised particle at sentence start ("Der Befund…", "Von Montag…", "Ten days…") holds when a reported name carries that particle: in 24 invented de/en probe sentences with such a name, 23 of 23 sentences that start with the particle capitalised are held; the development sets contain no name with a particle (0 cases).
- **Final check misses (leaks):** "Als" as a case form of a reported Al leaves; Лев → Льва (stem change) is not recognised (known limit, 1 case); a French transliteration of a Cyrillic name (Юлия as "Ioulia") is not matched (known limit, 1 case; probes umschrift/U2, regeln/KB7). The case endings are a closed list, so a pet form with an ending not on it leaves: with "Jan Kowalski" reported, "Janek ruft morgen an" sends "Janek" out (known limit, 1 case). A Polish inflection split by a space is not joined: with "Anna Kowalska" reported, "Kowal skiej" goes out (known limit, 1 case). The domain of a reported e-mail address that stands alone elsewhere in the text is not masked: "Mail an lena@kroll-praxis.de bitte, die Fotos liegen auf kroll-praxis.de" sends "kroll-praxis.de" out (known limit, 1 case, DO1).
- **Inflected forms of a reported name (Polish)** (case KL-PL1): a name the model DID report still leaves in some regular Polish case forms. Family names in -ska / -cka / -dzka leave in the genitive / dative / locative -skiej / -ckiej / -dzkiej: with "Kowalska" reported, "wynik dla Kowalskiej jest gotowy" goes out (4 of 4 such names: Kowalska, Wiśniewska, Nowicka, Zawadzka); the first name "Anna" leaves as "Anny" and "Annie". In all, 6 of 20 regular Polish forms leave (pruef-16 beugung_sweep at 931b428); Russian, Ukrainian, Turkish, German and English regular forms: 0 of 30. Stem changes leave as well: with "Kowalski" reported, "Kowalscy" goes out, with "Kowalscy" reported, "Kowalskiego" goes out (2 of 3 probes), as does Лев → Льва. Found after the freeze; per decision 17:37 it is documented, not patched, so the blind measurement at 931b428 stays valid.
- **Safety net holds text that could go out (false holds):** "Frau Doktor" counts as a titled name, "20000 Einheiten" as an address. A title plus a noun with no name behind it counts the same way: "Herr Doktor", "Herr Kollege", "Frau Kollegin", "Herr Professor", "Frau Oberärztin", "Frau Patientin" and "Pani Pielęgniarka" are held, as are "Frau Professorin", "Pan Doktor", "Pani Doktor" and "Pani Magister" below (known limit, 12 cases in the pruef-16 gauntlet). A title of the closed list (Frau, Herr, Mr, Mrs, Ms, Dr., Prof., Professor, Doctor, Pan, Pani, Panią, Pana, Panem, Panie, Państwo, Bay, Bayan, пан, пані, ...; also "Dr.Weber" without a space, behind a particle such as "von der" or "zu") before any capitalised word counts as a titled name, so "Bay Area" and "Peter Pan Syndrome" are held, and so is a staff name behind "Dr. med." that the model does not report ("Dr. med. Mueller sen. behandelt"; staff names are details by the prompt). Behind a title the door always holds, there is no brand exception: "Dr. Theiss Venen Gel", "Dr. Google sagt", "Dr. Oetker Pudding", "Dr. Scholl Einlagen", "Dr. Hauschka Creme", "Dr. Schär", "Dr. Wolff", "Dr. Kade", "Dr. Loges" are held; so are "Pan Tadeusz" (a book), "Ms Excel", "Frau Professorin", "Pan Doktor", "Pani Doktor", "Pani Magister", "Ist der Herr zu Hause?" and an id that looks like an IBAN ("Hersteller-Code DE12ABCDEFGHIJK") (known limit, 21 of 21 counted at the door with a silent model stand-in, `tests/rot_test_zweitblick.sh`). In the pruef-16 gauntlet at `931b428` this rule holds 12 sentences without a person, among them "Pan American flights, can I take insulin on board?" (known limit, 12 cases). The particle "von" behind a title also makes the next capitalised word a titled name: "Herr von Beruf Lehrer, Blutdruck?" is held (known limit, 1 case in the pruef-16 gauntlet). A long digit run in a sentence without any person counts as an id and holds the text: an invoice, order or lot number ("Rechnungsnummer 20251203007, Betrag falsch?", "Auftragsnummer 73019284456 fürs Labor", "Lot number 5182736490 recalled, what now?") or a mistyped lab value ("Laborwert 0613027000") (known limit, 6 cases in the pruef-16 gauntlet). An IBAN without keyword is recognised by its form alone (country code, 2 digits, 11 to 30 letters or digits); the net does not check the mod-97 checksum at all (a valid "DE89370400440532013000" without keyword is held the same way), so a lot or manufacturer code in that form holds the text: "Hersteller-Code DE12ABCDEFGHIJK auf der Packung?" (known limit, 1 case).
- **Safety net misses:** short licence plates (`B-AB 12`) are not caught (known limit, 1 case). A date of birth written with spaces instead of dots goes out ("geb. 3 4 1950") (known limit, 1 case). Phone / digit-run rule: a gap between two digit groups is at most 8 characters that are neither letter nor digit, as written or after NFKC, so a multi-part emoji (❤️, 👍🏽, #️⃣) is one gap and the number is held; a longer one is not: an emoji of 7 code points (a kiss with two skin tones, 👩🏻‍❤️‍💋‍👨🏼) plus the two spaces around it is a gap of 9 > 8, and the number goes out (known limit, 1 case in the pruef-14 probe, EM9-1); a sign that NFKC turns into letters counts as a letter and breaks the number: "0170₨1234567" (₨ = "Rs") or "0170℀1234567" goes out (known limit, 2 of 30 symbol categories in the pruef-9 separator probe, ZT-Sc-TEL and ZT-So-TEL). In return a dose series written with unit signs ("100㎎, 200㎎, 400㎎", ㎖, ㎏, ℃) goes out like "100mg, 200mg, 400mg"; "120… 118… 117…" (… is no letter) is held. A dose scheme with a unit right behind it (mg g µg mcg ml IE I.E. IU mmol, at most one space) is no phone number ("Metformin 500-500-1000 mg", "Heparin 5000-7500-10000 IE") unless a phone keyword stands in the 30 characters before it, it starts with + or 00, a digit group has more than 5 digits or a separator between the groups holds no dash or slash; so "0170 1234567 mg" and "030 12345678 mg" stay inside, while a bare short number with dashes ("0170-12345 mg", "Rueckruf 0170-12345 mg": "Rueckruf" is no phone keyword) goes out (known limit, 1 of 1 counted at the door). So does a full number split by dashes into groups of at most 5 digits right before a unit: "Metformin 0170-123-4567 mg" goes out (known limit, 1 probe). In return a dose series separated only by spaces or dots is held: "Ibuprofen 400 600 800 mg", "Heparin 5000 7500 10000 IE", "Ibuprofen 400.600.800 mg" (known limit, 5 of 5 such series counted at the door, pruef-14 DS12). A section or study number with dots behind "Nr." / "number" reads as an id and is held: "Empfehlung Nr. 2.1.3 der Leitlinie?", "Leitlinie Nr. 2.1.3 Empfehlung?", "Studie Nr. 12.345, Ergebnis?", "Sample number 2 5.6 mmol/l" (known limit, 4 of 4 counted at the door, pruef-14 H2-K5, H2-K6). Obfuscated e-mail: "info at domain.de" with a plain local part passes (known limit, 2 cases in the pruef-16 gauntlet), while "meet at Anna dot com" is held (a false hold) (known limit, 6 cases in the pruef-16 gauntlet); addresses without a TLD, with a spelled-out local part or split across a line break are not caught.
- **Safety net misses, second look by two other model families (zweitblick-1 at `f224a40`; counted at the door with a silent model stand-in, `tests/rot_test_zweitblick.sh`):** addresses: the net does not recognise addresses; that is the model's job (its only address pattern is a one-word street name ending in -straße / -weg / -gasse / ... with a house number, or a five-digit postcode before a word), so "am Kurfürstendamm 48", "Am Markt 12", "1060 Wien", "ul. Długa 7", "14 Elm Road, Leeds LS6 2AB" and "Berliner Straße 12" go out (known limit, 6 of 6). A mobile number without a leading 0 in one or two groups goes out: PL "604882913", TR "532 4819203", US "415-8901234" (known limit, 3 of 3). A short callback number that does not stand right behind its keyword goes out: "Rückrufnummer der Patientin, 34 56 78" (known limit, 1 of 1). A birth year behind "Jahrgang" goes out ("Jahrgang 1964"; "Jg. 1964" is held) (known limit, 1 of 1). A slash date with the birth keyword earlier in the sentence, not right before it, goes out ("The date of birth on the form is wrong ... correct it to 03/04/1950"; a slash date without a keyword is free on purpose, fractions like 1/2) (known limit, 1 of 1). An id behind a keyword outside the closed list goes out ("claim ID 7731220458") (known limit, 1 of 1); the list is IBAN, PESEL, Steuer-ID, Steuernummer, NHS, member ID, TC Kimlik, Versichertennummer / Versicherten-ID (a run of 8 to 34 letters and digits, at least 7 digits, also without spaces), plus an IBAN without keyword (country code, 2 check digits, 11 to 30 characters, upper case). A two-digit birth year with a month name is held only behind a birth keyword ("geb. 14. Mai 64", "born 14 May 64"). In return, behind a birth keyword any two-digit number right after the month counts as that year: "Geburtstag am 14. Mai, 30 Gäste, welcher Kuchen?" is held (a false hold), while "Geburtstag am 14. Mai, wie viel Kuchen?" goes out (known limit, 1 probe).
- **Safety net misses, pruef-16 gauntlet at `7c68a7e`** (net alone, the model reports nothing): a number behind a Cyrillic policy keyword (полис / поліса) goes out, the keyword is not on the closed list ("Полис ОМС 6127 3348 9051 2274, примут ли его?", "Номер поліса 6127334890512274, чи дійсний він?") (known limit, 2 cases). A bare PESEL or Steuer-ID without any keyword goes out ("e-recepta dla 92071803456", "Bitte 58149203761 im Antrag eintragen"; only an IBAN counts without keyword) (known limit, 2 cases). A PESEL grouped with a space goes out, the rule reads the number only in one piece ("PESEL: 920718 03456") (known limit, 1 case). A role word, or a title behind the name, outside the title list plus a name goes out: "Patient Weber", "Oberarzt Kraus", "Dipl.-Psych. Weber", "Ayşe Hanım"; that is the model's job, and with the model reporting the name it is masked (known limit, 4 cases). A title outside the closed list before a name also goes out when the model reports nothing: "Hrn. Müller", "Miss Patel", "Sayın Yılmaz", "Sn. Yılmaz", "lek. Nowak", "mgr Kowalska", "д-р Иванов", "Господин Иванов", "Госпожа Петрова", "Panowie Kowalscy" (known limit, 10 cases); with the model reporting the name, all 10 are masked. An id that stands more than 20 characters behind its keyword goes out ("Die Fallnummer, die oben auf dem Schreiben der Kasse steht, lautet 2031-0472") (known limit, 1 case). Dingbat digits (circled digits such as "⓿❶❼⓿ ❷❸❹❺❻❼❽") are not folded to digits by NFKC, so a phone number written in them goes out (known limit, 1 case).
- **Model misses found while rehearsing the stage demo (28 Nov, after the freeze, demo model, door unchanged; not fixed):** a sentence that starts with a bare full name, without a title or "my patient" before it ("Anna Schmidt asked whether she can take ibuprofen together with her blood pressure tablets. What should I tell her?"), went out unmasked for 2 of 12 invented names (known limit). A relative's first name alone ("Her daughter Paula asks ...") was not reported and went out, 2 of 2 phrasings; with the family name ("Paula Lindner") it was replaced (known limit). An invented non-name used as a name ("Ramipril Cough") was not reported, 1 of 100 trick names (known limit). On the stage sentence itself ("My patient NAME has had a dry cough for three weeks and takes ramipril. Draft two sentences I can send to the patient, starting with the patient's name.") no real name went out in 360 tries (20 + 200 invented names, 40 pun names, 100 trick names): 345 cleaned, 14 held as a whole (names in non-Latin script, single letters, one Vietnamese name; safe direction), 1 is the non-name above. An earlier wording of the sentence with a date of birth: 150 names, 149 cleaned, 1 held. This is a rehearsal on one sentence, not a measurement on a test set.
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
