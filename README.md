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

Keys go into `.env` locally (git-ignored, never committed). Without keys and without a model the page still runs and says so (`placeholder (no model)` or "model not reachable (fail closed)").

The marker model runs on the demo laptop, offline (MLX):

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
  --seed-version v1 --set-version v1 --out messung/run
```

Detector specs: `regex`, `placeholder`, `<label>=http://host:port`, `<label>=file:predictions.jsonl` (recompute from stored raw outputs). `--out` writes `result.json` (commit, versions, n and N), `result.md` and `raw.jsonl`.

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

## 4. Partners and where they sit in the code

| Partner | Role | Code |
|---|---|---|
| **Distil Labs** | Trains the small local marker model (Qwen3 student) from our seed examples | `distil/` (`train.jsonl` seed, `job_description.json`, `config.yaml`, `config-1.7b.yaml`, `check_seed.py`, `RUN.md`); served model called by `core/detect.py` `ModelDetector._call` |
| **Google Gemini** | Answers the released, masked question | `core/cloud.py` `GeminiCloud.ask` (key from `.env` only, sent as header) |
| **Gradium** | Speaks the status sentence ("2 items held back, answer released") | `app/bausteine/gradium.py` `sprich`, called from `app/airlock_api.py` `api_voice` |
| **Aikido** | Security scan of this repository (secrets, dependencies, code) | `docs/aikido.md`; helper `app/bausteine/aikido.py` `fund_zahlen`. TODO: scan result (before/after counts, date) not yet run |

Local secrets check: `bash tests/schluessel_suche.sh .` scans the working tree; `bash tests/schluessel_suche.sh --verlauf` scans the full git history of all branches.

Other tools: FastAPI + Uvicorn, Python standard library, pytest, MLX (`mlx_lm.server`) on the demo laptop.

## 5. Measurements

Leak = a case with at least one sensitive item whose outgoing text still contains one (inflected and variant forms count). Blocked = a case that could go out (`frei` or `bereinigt`) but stayed inside. Over-marking = a marker covers something not personal (diagnosis, authority, dose). Schema-conformant output = model outputs that follow the output schema (known type, person a number or null); `–` where no model answers. Latency = median per case.

Test set **devtest v1**: 120 invented cases from our own generator (`data/make_testset.py`, sha256 `f518928d…`); the generator's sentence shapes are known to us, so treat these as development numbers.

Uncertainty: each rate rests on a few dozen cases (83 leak-relevant, 84 that may go out). Paired differences below about 17 percentage points are not interpretable; we make no "X % better" claim below that.

### Seed v1 · set v1

Without the safety net:

| Version (seed/set) | commit | detector | leak n/N (%) | blocked n/N (%) | over-marking | schema-conformant output | latency |
|---|---|---|---|---|---|---|---|
| –/v1 | `b16ffc4` | regex | 39/83 (47.0 %) | 2/84 (2.4 %) | 4/120 (3.3 %) | – | <1 ms |
| –/v1 | `b16ffc4` | base Qwen3-0.6B | 29/83 (34.9 %) | 16/84 (19.0 %) | 4/120 (3.3 %) | 119/120 (99.2 %) | 337 ms |
| v1/v1 | pending | tuned Qwen3-0.6B (Distil) | pending | pending | pending | pending | pending |

With the safety net (compare only within this table):

| Version (seed/set) | commit | detector | leak n/N (%) | blocked n/N (%) | over-marking | schema-conformant output | latency |
|---|---|---|---|---|---|---|---|
| –/v1 | `6bdfde0` | net only (model never reports) | 24/83 (28.9 %) | 36/84 (42.9 %) | 0/120 (0.0 %) | – | <1 ms |
| –/v1 | `b16ffc4` | base Qwen3-0.6B + net | 13/83 (15.7 %) | 28/84 (33.3 %) | 4/120 (3.3 %) | 119/120 (99.2 %) | 337 ms |
| v1/v1 | pending | tuned Qwen3-0.6B + net | pending | pending | pending | pending | pending |

Sources: `messung/devtest-v1-base-qwen3-0.6b/result.md` (committed in `b16ffc4`; written before the tool recorded commit hash and raw outputs). "net only" re-run with the current tool at `6bdfde0`.

### Seed v2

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

Distil's own metric (LLM-as-judge): 0.44 → 0.875. TODO: name seed version and model next to it. Distil's test set comes from our own data (`distil/test.jsonl` is the generator set `data/devtest.jsonl`, built by the same team that wrote the seed), so this is not an independent test.

## 6. Known limits

- **Two deliberately relaxed spots in the safety net** (`core/endpruefung.py` `_zaehlt`): a date whose year lies after the current year does not count as a date of birth (it is a deadline); an id pattern counts only if it contains a digit ("in diesem Fall wurde" is not an id).
- **Regex limits:** the safety net only sees patterns (dates, phones, e-mail, ids, addresses, titled names). A bare name without a title, or a detail paraphrased beyond recognition ("born in spring of '58"), is caught only if the model points at it.
- **Masking:** every occurrence the code can recognise is masked; what still slips through is the leak rate above. If only an inflected form of a name is known, it comes back as written.
- **Unnecessarily blocked:** the door errs towards keeping text inside. On the door probes: 3 of 6 probes blocked unnecessarily, measured TODO (commit and date; value will be replaced after the running fix).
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
