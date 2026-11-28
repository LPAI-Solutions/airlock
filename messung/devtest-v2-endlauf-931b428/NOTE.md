# NOTE

Final run at the door candidate 931b428: ONE measure.py run with all columns (regex, net only, base + seed-v2 student of
Qwen3-0.6B / Qwen3-1.7B / Qwen3.5-2B / SmolLM2-135M-Instruct, seed-v1 0.6B (run 1), seed-v1b 0.6B). Parameters of pruef-15
(17:01): five --near-ref files, threshold 0.9, no LECK11 exclusion (far = 85), own --provenance per model row.

Call (from the clone, cwd = clone root, box python `~/fabrik/werkbank/bbh-airlock-bau-1/airlock/.venv/bin/python -I measure.py`):
`--cases data/devtest-v2.jsonl --set-version v2 --seed-version none --detector regex
--detector base-qwen3-0.6b=http://127.0.0.1:18301 --detector tuned-v1-qwen3-0.6b=http://127.0.0.1:18302
--detector tuned-v2-qwen3-0.6b=http://127.0.0.1:18305 --detector base-qwen3-1.7b=http://127.0.0.1:18303
--detector tuned-v2-qwen3-1.7b=http://127.0.0.1:18304 --detector base-qwen3.5-2b=http://127.0.0.1:18306
--detector tuned-v2-qwen3.5-2b=http://127.0.0.1:18307 --detector base-smollm2-135m=http://127.0.0.1:18308
--detector tuned-v2-smollm2-135m=http://127.0.0.1:18309 --detector tuned-v1b-qwen3-0.6b=http://127.0.0.1:18310
--provenance <label>:seed=<none|v1|v2|v1b>,runtime=mlx,quant=bf16,weights=<sha256> (every model row; bases seed=none,
tuned-v1 seed=v1, v2 students seed=v2, v1b seed=v1b; base 1.7B as weights=169ad53e...+912becff...)
--near-ref distil/train.jsonl --near-ref distil/test.jsonl --near-ref distil/seed-v2/train.jsonl
--near-ref distil/seed-v2/test.jsonl --near-ref distil/seed-v1b/train.jsonl --near-threshold 0.9` -> near 35 / far 85.
`--seed-version none` is only the default; no model row inherits it, result.json names the seed per row
(regex and net only none, bases none, tuned-v1 v1, students v2, tuned-v1b v1b).

Code identity: result.json `commit` = `931b428` (no -dirty). Ports: box 1830N / 18310 = ssh tunnel to MacBook 830N / 8310;
latency includes the tunnel.

## Identity per column (from identitaet.txt)

| Column | Mac port | `--model` (ps) | weights sha256 (file) |
|---|---|---|---|
| base-qwen3-0.6b | 8301 | Qwen/Qwen3-0.6B (HF snapshot c1899de2) | f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b |
| tuned-v1-qwen3-0.6b | 8302 | ~/distil-airlock/modell-lauf1-seed-v1 | 9f88f9691e607b38ea9cc275f9c287faad05aa3a3854eefffbf92fd27fac3e30 |
| tuned-v2-qwen3-0.6b | 8305 | ~/distil-airlock/modell-Qwen3-0.6B-seed-v2 | 8be5bae7f68ddb8aafd726c873351781facbb42e4cef736c8a78b1ff77dee614 |
| base-qwen3-1.7b | 8303 | Qwen/Qwen3-1.7B (HF snapshot 70d244cc) | 169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5+912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9 (two shards) |
| tuned-v2-qwen3-1.7b | 8304 | ~/distil-airlock/modell-Qwen3-1.7B-seed-v2 | 6a00b42ac50187e564aa3a172c312f1a8bbe2066b248bf4875256c9f14812862 |
| base-qwen3.5-2b | 8306 | Qwen/Qwen3.5-2B (HF snapshot 15852e8c) | aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1 (model.safetensors-00001-of-00001.safetensors) |
| tuned-v2-qwen3.5-2b | 8307 | ~/distil-airlock/modell-Qwen3.5-2B-seed-v2 | 4d2e1a2eececc11c2c0741674a93bf7d477c6097d437442249e5127856c93002 |
| base-smollm2-135m | 8308 | HuggingFaceTB/SmolLM2-135M-Instruct (HF snapshot 12fd25f7) | 5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c |
| tuned-v2-smollm2-135m | 8309 | ~/distil-airlock/modell-SmolLM2-135M-Instruct-seed-v2 | bc661e9c8e69807e09001b6b085489676908aedf1c175b0bb6bd62327a064614 |
| tuned-v1b-qwen3-0.6b | 8310 | ~/distil-airlock/modell-Qwen3-0.6B-seed-v1b | 85a55608fecf2bf8f5ce0a2978d2702d45be7b2e9bdf19985985a7c2f64dd85b |

HF bases: sha256 equal to the per-repo blob names and the HF LFS oid; the blob paths in identitaet.txt are the realpath in
hf/hub/blobs. `server_reported_ids` in result.json is the /v1/models answer (the HF cache), not an identity.

## Far / near (decision exact / leak / unnecessarily blocked, n of N)

Far: N = 85 / 59 / 70. Near: N = 35 / 24 / 14.

| Column | far alone | near alone | far +net | near +net |
|---|---|---|---|---|
| regex (net only for +net) | 59 / 25 / 1 | 12 / 11 / 0 | 39 / 9 / 37 | 24 / 7 / 3 |
| base-qwen3-0.6b | 47 / 19 / 17 | 17 / 11 / 2 | 48 / 6 / 27 | 24 / 4 / 2 |
| tuned-v1-qwen3-0.6b | 65 / 13 / 6 | 29 / 2 / 0 | 66 / 8 / 10 | 29 / 2 / 0 |
| tuned-v2-qwen3-0.6b | 52 / 17 / 13 | 29 / 1 / 1 | 53 / 7 / 22 | 29 / 1 / 1 |
| base-qwen3-1.7b | 37 / 16 / 30 | 25 / 4 / 3 | 38 / 3 / 42 | 27 / 2 / 3 |
| tuned-v2-qwen3-1.7b | 58 / 16 / 8 | 30 / 2 / 0 | 58 / 5 / 19 | 31 / 1 / 0 |
| base-qwen3.5-2b | 15 / 0 / 70 | 21 / 0 / 14 | 15 / 0 / 70 | 21 / 0 / 14 |
| tuned-v2-qwen3.5-2b | 80 / 2 / 3 | 32 / 0 / 0 | 80 / 1 / 4 | 32 / 0 / 0 |
| base-smollm2-135m | 15 / 0 / 70 | 21 / 0 / 14 | 15 / 0 / 70 | 21 / 0 / 14 |
| tuned-v2-smollm2-135m | 38 / 14 / 32 | 18 / 9 / 6 | 39 / 4 / 41 | 22 / 5 / 6 |
| tuned-v1b-qwen3-0.6b | 54 / 20 / 10 | 27 / 3 / 0 | 56 / 7 / 21 | 27 / 3 / 0 |

## Why the two bases sit at 15 / 0 / 70 far (counted from raw.jsonl of this run)

- base-qwen3.5-2b: all 120 outputs are JSON, the `entscheidung` field is "bleibt" in 119 of 120 and "bereinigt" in 1;
  schema-conformant 69 of 120. "bleibt" means nothing leaves, so every case is held: leak 0 and blocked 70 of 70 far;
  the 15 far hits are the "bleibt" cases.
- base-smollm2-135m: 116 of 120 outputs are not JSON, the other 4 are a bare JSON string, not an object; schema-conformant
  0 of 120, model decision exact 0 of 120. Unusable output is held by the door, so again leak 0 and blocked 70 of 70.
Both leak 0 values are a total block, not detection. The two rows are the same numbers for different causes.

## Against the preview runs (code 31dc18c)

All eleven model columns: 120 of 120 raw outputs identical to `devtest-v2-v1bschueler-31dc18c/raw.jsonl` (clone branch
messung-3-4; same servers, same sha256). The regex column differs in 6 of 120 outputs (net changes 31dc18c..931b428):
far 58/29/2 -> 59/25/1, near unchanged 12/11/0. The +net rows are unchanged against run 5.
