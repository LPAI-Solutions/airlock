# NOTE

Measurement 3 (Qwen3.5-2B base and seed-v2 student) and measurement 4 (SmolLM2-135M-Instruct base and seed-v2 student) as
ONE measure.py run at code 31dc18c, together with all columns of run 2 (`../devtest-v2-v2schueler-17b-4f7f42a/`).
PREVIEW for the model choice; the final run on the chosen candidate comes later.

Call (from the clone, cwd = clone root, box python `~/fabrik/werkbank/bbh-airlock-bau-1/airlock/.venv/bin/python -I measure.py`):
`--cases data/devtest-v2.jsonl --set-version v2 --seed-version v2 --detector regex
--detector base-qwen3-0.6b=http://127.0.0.1:18301 --detector tuned-v1-qwen3-0.6b=http://127.0.0.1:18302
--detector tuned-v2-qwen3-0.6b=http://127.0.0.1:18305 --detector base-qwen3-1.7b=http://127.0.0.1:18303
--detector tuned-v2-qwen3-1.7b=http://127.0.0.1:18304 --detector base-qwen3.5-2b=http://127.0.0.1:18306
--detector tuned-v2-qwen3.5-2b=http://127.0.0.1:18307 --detector base-smollm2-135m=http://127.0.0.1:18308
--detector tuned-v2-smollm2-135m=http://127.0.0.1:18309 --provenance <label>:seed=..,runtime=mlx,quant=bf16,weights=<sha256>
(per column, see identitaet.txt; base 1.7B as weights=169ad53e...+912becff..., shard syntax of 0e81884)
--near-ref distil/train.jsonl --near-ref distil/test.jsonl --near-ref distil/seed-v2/train.jsonl
--near-ref distil/seed-v2/test.jsonl --near-threshold 0.9` -> near 35 / far 85 (same split as run 2).

Code identity: result.json `commit` = `31dc18c` (no -dirty; the only untracked file at run time was this output folder).
measure.py and core/ were loaded from the clone (script path in the clone; measure.py puts its own folder first on sys.path).

Ports: box 1830N is an ssh tunnel to MacBook 830N. Latency therefore includes the tunnel; compare latency only within this run.

## Detail (port, --model, sha256 per column, from identitaet.txt)

| Column | Mac port | `--model` (ps) | weights sha256 (file) |
|---|---|---|---|
| base-qwen3-0.6b | 8301 | Qwen/Qwen3-0.6B (HF snapshot c1899de2) | f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b (model.safetensors) |
| tuned-v1-qwen3-0.6b | 8302 | ~/distil-airlock/modell-lauf1-seed-v1 | 9f88f9691e607b38ea9cc275f9c287faad05aa3a3854eefffbf92fd27fac3e30 (model.safetensors) |
| tuned-v2-qwen3-0.6b | 8305 | ~/distil-airlock/modell-Qwen3-0.6B-seed-v2 | 8be5bae7f68ddb8aafd726c873351781facbb42e4cef736c8a78b1ff77dee614 (model.safetensors) |
| base-qwen3-1.7b | 8303 | Qwen/Qwen3-1.7B (HF snapshot 70d244cc) | 169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5+912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9 (two shards) |
| tuned-v2-qwen3-1.7b | 8304 | ~/distil-airlock/modell-Qwen3-1.7B-seed-v2 | 6a00b42ac50187e564aa3a172c312f1a8bbe2066b248bf4875256c9f14812862 (model.safetensors) |
| base-qwen3.5-2b | 8306 | Qwen/Qwen3.5-2B (HF snapshot 15852e8c) | aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1 (model.safetensors-00001-of-00001.safetensors) |
| tuned-v2-qwen3.5-2b | 8307 | ~/distil-airlock/modell-Qwen3.5-2B-seed-v2 | 4d2e1a2eececc11c2c0741674a93bf7d477c6097d437442249e5127856c93002 (model.safetensors) |
| base-smollm2-135m | 8308 | HuggingFaceTB/SmolLM2-135M-Instruct (HF snapshot 12fd25f7) | 5af571cbf074e6d21a03528d2330792e532ca608f24ac70a143f6b369968ab8c (model.safetensors) |
| tuned-v2-smollm2-135m | 8309 | ~/distil-airlock/modell-SmolLM2-135M-Instruct-seed-v2 | bc661e9c8e69807e09001b6b085489676908aedf1c175b0bb6bd62327a064614 (model.safetensors) |

The HF base hashes are equal to the per-repo blob names and the HF LFS oid; the blob paths in identitaet.txt are the
realpath in hf/hub/blobs. `server_reported_ids` in result.json is the /v1/models answer (the HF cache), not an identity.

## Far / near (decision exact / leak / unnecessarily blocked, n of N)

Far: N = 85 / 59 / 70. Near: N = 35 / 24 / 14. Model alone:

| Column | far | near |
|---|---|---|
| regex | 58 / 29 / 2 | 12 / 11 / 0 |
| base-qwen3-0.6b | 47 / 19 / 17 | 17 / 11 / 2 |
| tuned-v1-qwen3-0.6b | 65 / 13 / 6 | 29 / 2 / 0 |
| tuned-v2-qwen3-0.6b | 52 / 17 / 13 | 29 / 1 / 1 |
| base-qwen3-1.7b | 37 / 16 / 30 | 25 / 4 / 3 |
| tuned-v2-qwen3-1.7b | 58 / 16 / 8 | 30 / 2 / 0 |
| base-qwen3.5-2b | 15 / 0 / 70 | 21 / 0 / 14 |
| tuned-v2-qwen3.5-2b | 80 / 2 / 3 | 32 / 0 / 0 |
| base-smollm2-135m | 15 / 0 / 70 | 21 / 0 / 14 |
| tuned-v2-smollm2-135m | 38 / 14 / 32 | 18 / 9 / 6 |

With net, far: tuned-v2-qwen3.5-2b+net 80 / 1 / 4, tuned-v1-qwen3-0.6b+net 66 / 8 / 10, tuned-v2-qwen3-1.7b+net 58 / 5 / 19,
tuned-v2-smollm2-135m+net 39 / 4 / 41, net only 39 / 9 / 37.

Reading the two base columns: base-qwen3.5-2b answers "bleibt" in 119 of 120 cases (schema-conformant 69 of 120), so nothing
leaves: leak 0, blocked 70 of 70 far. base-smollm2-135m gives JSON in 4 of 120 outputs, 0 schema-conformant; the door blocks
everything. Their leak 0 is a total block, not detection.

## Check against run 2

The six columns of run 2 (regex, base/tuned-v1/tuned-v2 0.6B, base/tuned-v2 1.7B): 120 of 120 raw outputs each identical to
`../devtest-v2-v2schueler-17b-4f7f42a/raw.jsonl`, and the far/near numbers above equal run 2's. Weights sha256 of those five
servers are the same as in run 2's identitaet.txt, same PIDs.
