# Distil run for the Airlock marker model

**The run script is NOT in this repo.** It lives in the team's preparation folder:
`hackathon/bbh-geruest/vorbereitung/erster-trainingslauf.sh` (cheat sheet next to it:
`samstag-erster-trainingslauf.md`). Tested against the real CLI 0.43.0 on 27.11.2026.

## 1. Copy to the MacBook

Into one folder, e.g. `~/airlock-distil/distil-daten/`:

| File | From |
|---|---|
| `job_description.json` | this folder (`task_description` = `core/prompt.py` SYSTEM_PROMPT, verbatim) |
| `config.yaml` | this folder (student Qwen3-0.6B) |
| `config-1.7b.yaml` | this folder (only needed for the second run) |
| `train.jsonl` | this folder (40 seed lines, **seed v1**) |
| `test.jsonl` | this folder (**v1**: written by `data/make_testset.py`, line-equal to `data/devtest.jsonl` v1, audit pruef-2 finding 5) |

For runs with **seed v2** do not use these two files: take the folder `seed-v2/` (section 4).

Plus the script folder `hackathon/bbh-geruest/vorbereitung/` (uses `distil_wandler.py` next to it in step `ergebnis`).

Before you start (owner): `distil auth` done, `distil billing balance` > 1 $, power cable in, lid open,
`caffeinate -dimsu` in its own terminal. Free account runs **one job at a time**.

Optional check on the box or the Mac: `python3 check_seed.py train.jsonl` must end with `0 errors`.

## 2. First run: Qwen3-0.6B (one command)

From the parent of `vorbereitung/`:

```bash
for s in pruefen hochladen preis erzeugen warten lehrer warten trainieren warten ergebnis; do
  bash vorbereitung/erster-trainingslauf.sh "$s" ~/airlock-distil/distil-daten || break
done
```

Steps: `pruefen` (login, files, messages format, JSON answers) → `hochladen` (seed dataset) → `preis`
(dry runs, free) → `erzeugen` + `warten` (synthetic data, paid, ~4 min) → `lehrer` + `warten` (teacher eval,
paid, ~5 min) → `trainieren` + `warten` (student, paid, ~15-20 min) → `ergebnis` (metrics, predictions,
adapter, files for our measuring tool). **Expected duration ~35 min** (27.11.: 26-33 min for the chain).
Cost on 27.11.: a few cents per run.

The loop stops at the first non-zero exit. Exit 4 = a job is still running, wait and rerun that step.
"possibly bought" = never just repeat: check `distil <dataset|teacher-evaluation|slm> list` first
(details in the cheat sheet).

## 3. Second run: Qwen3-1.7B

Only after the first run printed its `ergebnis`. The config is read at upload, so the chain starts again
from `hochladen`. Per the cheat sheet, move the run state aside first:

```bash
cd ~/airlock-distil/distil-daten
mv .lauf .lauf-0.6b
cp config.yaml config-0.6b.yaml && cp config-1.7b.yaml config.yaml
cd -
for s in pruefen hochladen preis erzeugen warten lehrer warten trainieren warten ergebnis; do
  bash vorbereitung/erster-trainingslauf.sh "$s" ~/airlock-distil/distil-daten || break
done
```

Again ~35 min, likely a bit longer for training and packaging (1.7B unmeasured).

## 4. Runs with seed v2 (folder `seed-v2/`)

`distil/seed-v2/` is a complete upload folder: `train.jsonl` (seed v2, 40 lines), `test.jsonl` (Distil test v2,
60 own invented cases, not line-equal to devtest v1 or v2), `job_description.json`, `config.yaml` (Qwen3-0.6B),
`config-1.7b.yaml`. The three config files are byte-equal copies of the ones in this folder (`tests/test_daten_v2.py`
checks it); change the originals, then copy again. Seed v1 / devtest v1 and v2 never go into one run.

What v2 changes (audit pruef-2 findings 1 and 5): no example literal of the task brief (probe
`vorgabe_ueberlapp.py`: 6/40 -> 0/40 seed, 12/120 -> 0/120 devtest), status words (schon/Stand/Termin/Rezept/fertig)
in all classes, sentence form and length mixed. Numbers: `messung/daten-v2/`. Rebuild the test files:
`python3 data/make_testset_v2.py` (writes `data/devtest-v2.jsonl`, `data/distiltest-v2.jsonl`, `seed-v2/test.jsonl`).

```bash
# in airlock/distil/ (box or a clone on the Mac)
python3 check_seed.py seed-v2/train.jsonl                       # must end with 0 errors
mkdir -p ~/airlock-distil/distil-daten-v2
cp seed-v2/{train.jsonl,test.jsonl,job_description.json,config.yaml,config-1.7b.yaml} ~/airlock-distil/distil-daten-v2/
for s in pruefen hochladen preis erzeugen warten lehrer warten trainieren warten ergebnis; do
  bash vorbereitung/erster-trainingslauf.sh "$s" ~/airlock-distil/distil-daten-v2 || break
done
```

Own folder, so `.lauf/` of the v1 runs stays untouched. For 1.7B with seed v2: as in section 3, inside
`distil-daten-v2` (`mv .lauf .lauf-0.6b; cp config.yaml config-0.6b.yaml && cp config-1.7b.yaml config.yaml`).
Measure the result with `--cases data/devtest-v2.jsonl --seed-version v2 --set-version v2`.

## Notes

- Lines carry only `user` + `assistant`; the system prompt goes in via `task_description`. That is the shape
  that ran on 27.11. (Distil then puts `task_description` as system message into every generated line).
- Teacher `zai.glm-5.3-flash-low-thinking` is the only open-teacher ID verified on 27.11.; larger ones
  (Kimi K3, Qwen3.8-2.4T, gpt-oss-120b) need their exact ID from the platform before swapping.
- Never use a downloaded `config.yaml` as the template: the platform drops `teacher_model_name`.
