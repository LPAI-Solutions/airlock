# Airlock

> **Nothing leaves the building unchecked.** A small model inside the practice points at names, birth dates and file numbers; plain code swaps them for placeholders before a question goes to a cloud AI, and puts the real values back when the answer comes home.

Built at BIG BERLIN HACK, 28–29 Nov 2026 · Track: **Distil Labs – Going offline** · Side challenges: Gradium, Aikido

**The model only points. Code does the swap.**

## Demo
- Video (2 min): _link follows after upload_
- Screenshot: ![Airlock two-window view](docs/screenshot.png)

## Problem
**Who hurts:** a practice receptionist who wants a quick answer from a cloud AI but must not let a patient's name leave the building.

Medical practices and public offices want to use cloud AI for everyday questions ("Can a patient on phenprocoumon take ibuprofen?"). Staff type the question the way they think it, with the patient's name and birth date in it. Once it is sent, it is gone.

## Solution
1. **Point (in the building):** a fine-tuned Qwen3 model (Distil Labs) reads the question and returns only a decision (`bleibt` = stays, `bereinigt` = cleaned, `frei` = as is) and a list of sensitive spans `{text, art, person}`. It never rewrites text, so it cannot invent or twist anything.
2. **Swap (code):** deterministic code checks every span is in the input verbatim, gives the same person the same marker (`⟦NAME_1⟧`) across spelling variants, typos and inflection, and masks every occurrence. Nothing leaves before a human clicks **Release**.
3. **Way back (code):** the cloud answer comes home, each marker is counted and replaced by the real value inside the building. Missing, duplicated, unknown or damaged markers raise a visible warning.

The door fails closed: invalid model output, an unreachable model, or "cleaned" without a verifiable finding all mean **stays**.

## Architecture
```
 staff question
      │
      ▼
 ┌──────────────── inside the building ─────────────────┐
 │ small model (Distil-trained Qwen3, local, offline)   │  points: decision + spans
 │      │                                               │
 │ code: verify verbatim → group persons → ⟦NAME_1⟧     │  core/markers.py, core/gate.py
 │      │                                               │
 │  two-window view: what the cloud would see ⇄ original│  static/airlock.html
 └──────┼───────────────────────────────────────────────┘
        │ only after "Release", only the masked text
        ▼
   Gemini (cloud)  ──answer with ⟦NAME_1⟧──►  code restores real names inside
   Gradium (voice) speaks a status sentence only, never names
```

## Partner technologies and where they sit
| Partner | Role | Code |
|---|---|---|
| **Distil Labs** | trains the small in-house marker model (Qwen3-0.6B, then a larger student) from 40 seed examples | `distil/` (seed, job, configs, `RUN.md`), served via any OpenAI-compatible endpoint: `core/detect.py` `ModelDetector` |
| **Google Gemini** | answers the released, masked question behind the door | `core/cloud.py` (`generateContent`, key from `.env` only) |
| **Gradium** | speaks the status line ("2 items held back, answer released") | `app/airlock_api.py` `/api/voice`, `app/bausteine/gradium.py` |
| **Aikido** | security scan of this repository (secrets, dependencies, code) | `docs/aikido.md` |

Other tools: FastAPI + Uvicorn, Python standard library, pytest, MLX (`mlx_lm.server`) on the demo MacBook.

## Run it
Requirements: Python 3.12+, git.

```bash
git clone https://github.com/LPAI-Solutions/airlock.git && cd airlock
./setup.sh                         # local .venv + pinned packages, .env from .env.example (add --dev for tests)
./start.sh                         # http://127.0.0.1:8000
```
Keys go into `.env` locally (never committed). Without keys and without a model the page still runs and says so.

The model runs on the demo laptop, offline:
```bash
mlx_lm.server --model <merged-model-folder> --host 127.0.0.1 --port 8301 \
  --chat-template-args '{"enable_thinking":false}'
```
Requests always use `"model": "default_model"` and thinking off.

| Variable | Default | Meaning |
|---|---|---|
| `AIRLOCK_DETECTOR` | `model` | `model`, `regex` (baseline), `placeholder` (no model, everything stays), or a URL |
| `AIRLOCK_MODEL_URL` | `http://127.0.0.1:8301` | OpenAI-compatible endpoint of the in-house model |
| `GEMINI_API_KEY` | empty | empty = visible "cloud not configured", no fake answer |
| `GEMINI_MODELL` | `gemini-3.8-flash` | cloud model |
| `GRADIUM_API_KEY` | empty | empty = no voice, visible note |

Without a model the page says so (`placeholder (no model)` or "model not reachable (fail closed)").

## API
| Method | Path | What |
|---|---|---|
| POST | `/api/check` | `{text}` → decision, spans, what would leave, case id. Sends nothing. |
| POST | `/api/release` | `{id}` → asks the cloud with the door's text only, returns cloud answer and restored answer + warnings |
| POST | `/api/voice` | `{id, released}` → status audio (server-built sentence, never user text) |
| GET | `/api/status` | detector, model reachable, cloud configured (never the key) |
| GET | `/health` | liveness |

## Measurement
`measure.py` runs a test set through the full door (model + code) and counts what would have left.

| Metric | Meaning |
|---|---|
| Leak rate | cases with a sensitive item where the outgoing text still contains one (also any name part ≥ 4 letters) |
| Unnecessarily blocked | cases that could go out (cleaned or as is) but stayed inside |
| Overmarking | cases where a marker covers something that is not personal (diagnosis, authority, dose) |
| Valid JSON | model outputs that parse against the schema |

```bash
python3 measure.py --cases data/devtest.jsonl --detector regex --detector placeholder \
  --detector base=http://127.0.0.1:8301 --detector tuned=http://127.0.0.1:8302 \
  --seed-version v1 --set-version v1 --out messung/run
```

Generator test set (120 invented cases, `data/devtest.jsonl`, sha256 `f518928d…`):

| Metric | Regex baseline | Placeholder (no model) | Base Qwen3-0.6B | Fine-tuned (Distil) |
|---|---:|---:|---:|---:|
| Leak rate % | 48.2 | 0.0 | _pending_ | _pending_ |
| Unnecessarily blocked % | 0.0 | 100.0 | _pending_ | _pending_ |
| Overmarking % | 3.3 | 0.0 | _pending_ | _pending_ |
| Valid JSON % | 100.0 | 100.0 | _pending_ | _pending_ |

Blind test set (50 cases written by a teammate who never saw code, seed or prompt): _pending_. With 50 cases, differences below about 6 points are not meaningful.

Known limits: a detail paraphrased beyond recognition ("born in spring of '58") is only caught if the model points at it; if only an inflected form of a name is known, it comes back as written.

## Security
- Secrets: `bash tests/schluessel_suche.sh .` scans tree and history, 0 findings; keys only in `.env` (git-ignored).
- The cloud is called in exactly one place (`/api/release`), with the door's masked text, never with client-supplied text.
- The voice service gets a sentence built from counts on the server; a guard drops it if it contains any finding.
- Aikido scan: _pending_ (steps in `docs/aikido.md`).

## Tests
```bash
./setup.sh --dev                  # once: adds pytest and httpx
.venv/bin/python -m pytest -q     # core, gate, cloud door, API, measuring tool, gold round trip on all test cases
bash tests/alle.sh                # scaffold checks (secrets scan, probes, web frame)
```

## Data
Only invented data: names, dates and numbers are made up (insurance numbers use the invalid prefix `Z0000`, phones `030 0000 …`, mail `example.org`). Seed: `distil/train.jsonl` (40). Test: `data/make_testset.py` builds `data/devtest.jsonl` from its own lists, never from the seed.

## Scaffold disclosure
Platform rule: "built at this hackathon, boilerplates allowed".

The **first commit** of this repo is a generic scaffold our team prepared before the event (25 Nov 2026, AI-assisted), with no task logic, no task text and no product name: folder tree, web frame (`app/`: health, info, static pages, JSON logging, config from env), `start.sh`, a generic comparison harness (`messrahmen/`), one probe script per partner API (`proben/`), generic partner building blocks (`app/bausteine/`), a design kit (`design/`), tests and German doc templates (`docs/abgabe-checkliste.md`, `docs/video-ablauf.md`, `docs/konten-und-schluessel.md`). Its comments are in German.

The two-window design kit under `static/kit/` was prepared by our team as a generic boilerplate before the event and wired in on 28 Nov.

Everything that solves the task (idea, `core/`, `measure.py`, `distil/`, `data/`, the API, the page, this README) was written on 28–29 Nov 2026; see the commit history from the second commit on. Fonts: SIL OFL (licences in `static/kit/schrift/`).

## Team
LPAI Solutions · Sebastian Wlosczyk, building with AI coding agents (Claude Code)
