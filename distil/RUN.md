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
| `train.jsonl` | this folder (40 seed lines) |
| `test.jsonl` | this folder, built by the other agent (held out, never from the generator) |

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

## Notes

- Lines carry only `user` + `assistant`; the system prompt goes in via `task_description`. That is the shape
  that ran on 27.11. (Distil then puts `task_description` as system message into every generated line).
- Teacher `zai.glm-5.3-flash-low-thinking` is the only open-teacher ID verified on 27.11.; larger ones
  (Kimi K3, Qwen3.8-2.4T, gpt-oss-120b) need their exact ID from the platform before swapping.
- Never use a downloaded `config.yaml` as the template: the platform drops `teacher_model_name`.
