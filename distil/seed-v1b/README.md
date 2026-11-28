# Seed v1b (distil/seed-v1b/train.jsonl, 52 lines)

The 12 new lines were written after inspecting the misses on devtest v2 (analysis LECK11, 2026-11-28); for this run
seed-v1b goes into `--near-ref`, and the evaluation additionally reports the far cases WITHOUT the 11 leak cases of
LECK11: V009, V020, V026, V037, V040, V048, V064, V067, V075, V087, V117 (devtest v2 ids).

- Decision Empfang 2026-11-28 15:24: fifth run = seed v1 plus the 12 F1/F4 lines, student Qwen3-0.6B. Not seed v3.
- Origin: seed v1 (`../train.jsonl`, 40 lines) byte-unchanged as lines 1 to 40, plus lines 41 to 52 of
  `../seed-v3/train.jsonl` byte-unchanged (F1 lowercase names 6 lines, F4 role phrase "X aus/von Ort" 6 lines; origin
  and counts of these 12 in `../seed-v3/README.md`).
- Counts: 21 bereinigt / 16 bleibt / 15 frei. Check: `python3 distil/check_seed.py distil/seed-v1b/train.jsonl`
  (v1b targets chosen by folder name, or `--saat v1b`).
- Overlap: `python3 tools/ueberlapp.py --neu distil/seed-v1b/train.jsonl --basis distil/train.jsonl` (new 12 lines
  against the six refs, threshold 0.9 = near). Lines 1 to 40 keep the known seed v1 properties (brief literals,
  audit pruef-2 finding 1; name words shared with devtest v1).
- Not copied here: `job_description.json`, `config.yaml` (Qwen3-0.6B), `test.jsonl`; a run takes them from `../`
  (unchanged, the files the seed v1 run used). `../test.jsonl` is the Distil test v1, line-equal to devtest v1
  (`data/devtest.jsonl`, audit pruef-2 finding 5), so the Distil-reported test metrics of this run are devtest v1
  numbers, not independent ones.
- Measure on devtest v2 with `--near-ref distil/seed-v1b/train.jsonl` (plus the run's test file). Note: `measure.py --seed-version` accepts only `v<digits>` or `none` (exit 2 otherwise),
  so "v1b" is not yet a valid value; open point, not changed in this commit.
