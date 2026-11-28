# Seed v3 (distil/seed-v3/train.jsonl, 52 lines)

seed v3 was written after inspecting the misses on devtest v2; its devtest v2 numbers are optimistic, the blind set is the honest figure

- Origin: seed v2 (`../seed-v2/train.jsonl`, 40 lines) byte-unchanged as lines 1 to 40, plus 12 new lines (41 to 52) for the two
  traps that leaked most on devtest v2 (analysis LECK11, 2026-11-28): F1 lowercase names (6 lines) and F4 role phrase "X aus/von Ort" (6 lines).
- New lines: bereinigt 6, bleibt 4, frei 2 (two hard negatives); German 7, English 5. All names, places and numbers invented,
  none taken from devtest v1/v2 or the Distil tests.
- Counts: 21 bereinigt / 16 bleibt / 15 frei. Check: `python3 distil/check_seed.py distil/seed-v3/train.jsonl` (v3 targets chosen by folder name, or `--saat v3`).
- Overlap: `python3 tools/ueberlapp.py --neu distil/seed-v3/train.jsonl --basis distil/seed-v2/train.jsonl` (threshold 0.9 = near).
- Not copied here: `job_description.json`, `config*.yaml`, `test.jsonl`; a run would take them from `../seed-v2/` (unchanged).
