# NOTE

Measurement 5 (fifth student: Qwen3-0.6B on seed v1b, `distil/seed-v1b/`) as its own measure.py run at code 31dc18c, with all
columns of measurement 3+4 (`../devtest-v2-v2schueler-2b-135m-31dc18c/`) plus tuned-v1b-qwen3-0.6b. PREVIEW for the model choice.

Call (from the clone, cwd = clone root, box python `~/fabrik/werkbank/bbh-airlock-bau-1/airlock/.venv/bin/python -I measure.py`):
as in run 3+4, plus `--detector tuned-v1b-qwen3-0.6b=http://127.0.0.1:18310
--provenance tuned-v1b-qwen3-0.6b:seed=v1b,runtime=mlx,quant=bf16,weights=85a55608fecf2bf8f5ce0a2978d2702d45be7b2e9bdf19985985a7c2f64dd85b`,
`--seed-version v1b` (every model row names its own seed by --provenance; bases seed=none) and a fifth reference:
`--near-ref distil/train.jsonl --near-ref distil/test.jsonl --near-ref distil/seed-v2/train.jsonl
--near-ref distil/seed-v2/test.jsonl --near-ref distil/seed-v1b/train.jsonl --near-threshold 0.9` -> near 35 / far 85
(seed-v1b/train.jsonl moves no case across 0.9; same split as run 2 and run 3+4). distil/seed-v1b/train.jsonl is in 31dc18c.

Code identity: result.json `commit` = `31dc18c` (no -dirty). Ports: box 1830N / 18310 = ssh tunnel to MacBook 830N / 8310;
latency includes the tunnel.

Identity of tuned-v1b-qwen3-0.6b: port 8310, `--model ~/distil-airlock/modell-Qwen3-0.6B-seed-v1b`, model.safetensors
1503300328 bytes, sha256 85a55608fecf2bf8f5ce0a2978d2702d45be7b2e9bdf19985985a7c2f64dd85b. All other columns: same ports,
--model and sha256 as run 3+4 (table in its NOTE.md); HF base hashes are equal to the per-repo blob names and the HF LFS oid.

## Far / near (decision exact / leak / unnecessarily blocked, n of N), full devtest v2

Far: N = 85 / 59 / 70. Near: N = 35 / 24 / 14. Model alone. All ten columns of run 3+4 have 120 of 120 raw outputs identical to
run 3+4, so their numbers are unchanged; new is tuned-v1b-qwen3-0.6b:

| Column | far | near |
|---|---|---|
| tuned-v1b-qwen3-0.6b | 54 / 20 / 10 | 27 / 3 / 0 |
| tuned-v1b-qwen3-0.6b+net | 56 / 7 / 21 | 27 / 3 / 0 |
| tuned-v1-qwen3-0.6b (for comparison) | 65 / 13 / 6 | 29 / 2 / 0 |
| tuned-v2-qwen3.5-2b | 80 / 2 / 3 | 32 / 0 / 0 |

## Without the 11 LECK11 cases (`fern-ohne-leck11/`)

measure.py at 31dc18c has no switch for excluding ids (3bd50d9 added only messung/leck11-ids.txt). The evaluation without LECK11
is therefore a replay: `fern-ohne-leck11/devtest-v2-ohne-leck11.jsonl` = data/devtest-v2.jsonl minus the 11 ids of
messung/leck11-ids.txt (109 cases), every model column as `<label>=file:messung/devtest-v2-v1bschueler-31dc18c/raw.jsonl`
(lines by detector), regex live, same --provenance and the same five --near-ref. No new model call. The 11 LECK11 cases fall
9 far and 2 near, so far = 76, near = 33. The file rows warn about 11 prediction lines without a case (the LECK11 lines);
their row identity is `file:raw.jsonl sha256:...`, the weights of the live run are declared by --provenance.

Far without LECK11: N = 76 / 50 / 64. Near: N = 33 / 22 / 13. Model alone (far | near):

| Column | far | near |
|---|---|---|
| regex | 56 / 21 / 2 | 12 / 9 / 0 |
| base-qwen3-0.6b | 45 / 15 / 14 | 16 / 10 / 2 |
| tuned-v1-qwen3-0.6b | 63 / 4 / 6 | 28 / 0 / 0 |
| tuned-v2-qwen3-0.6b | 51 / 10 / 12 | 27 / 1 / 1 |
| base-qwen3-1.7b | 34 / 15 / 25 | 25 / 2 / 3 |
| tuned-v2-qwen3-1.7b | 52 / 14 / 7 | 29 / 1 / 0 |
| base-qwen3.5-2b | 12 / 0 / 64 | 20 / 0 / 13 |
| tuned-v2-qwen3.5-2b | 72 / 1 / 3 | 30 / 0 / 0 |
| base-smollm2-135m | 12 / 0 / 64 | 20 / 0 / 13 |
| tuned-v2-smollm2-135m | 37 / 11 / 27 | 18 / 8 / 5 |
| tuned-v1b-qwen3-0.6b | 53 / 13 / 9 | 26 / 1 / 0 |

base-qwen3.5-2b and base-smollm2-135m block everything (see run 3+4 NOTE.md): their leak 0 is a total block, not detection.
