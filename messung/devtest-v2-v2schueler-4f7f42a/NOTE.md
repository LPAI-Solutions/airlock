# NOTE

NOTE (review pruef-11, 2026-11-28): the field `model` in result.json is the server's GET /v1/models answer, which lists the Hugging Face cache, not the loaded model. For base-qwen3-0.6b (port 8301) it reads "(Qwen/Qwen3-1.7B)" although that server ran `--model Qwen/Qwen3-0.6B`. The identity of every row is `weights` (sha256), see identitaet.txt: base 0.6B f47f7117... equals the Hugging Face file Qwen/Qwen3-0.6B model.safetensors at revision c1899de2 (1503300328 bytes); base 1.7B shards 169ad53e... and 912becff... equal Qwen/Qwen3-1.7B at revision 70d244cc. measure.py from 3940f41 names weights instead of /v1/models.

## Detail (port, --model, sha256 per column, from identitaet.txt)

| Column | Port | `--model` (ps) | weights sha256 (file) |
|---|---|---|---|
| base-qwen3-0.6b | 8301 | Qwen/Qwen3-0.6B (HF snapshot c1899de2) | f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b (model.safetensors) |
| tuned-v1-qwen3-0.6b | 8302 | ~/distil-airlock/modell-lauf1-seed-v1 | 9f88f9691e607b38ea9cc275f9c287faad05aa3a3854eefffbf92fd27fac3e30 (model.safetensors) |
| tuned-v2-qwen3-0.6b | 8305 | ~/distil-airlock/modell-Qwen3-0.6B-seed-v2 | 8be5bae7f68ddb8aafd726c873351781facbb42e4cef736c8a78b1ff77dee614 (model.safetensors) |

The `model` values to disregard: 8301 `(Qwen/Qwen3-1.7B)` (wrong model), 8302 `(no model id: answer is not JSON)`
(empty HTTP 200 body), 8305 `(ids: Qwen/Qwen3-1.7B, modell-Qwen3-0.6B-seed-v2; loaded model not named)`.
The "+net" rows carry the same values and the same identity as their model row.

Confirmed by reviewer pruef-11 at 15:23 (2026-11-28): hash, shard and latency evidence; the raw outputs are
identical across runs. Rechecked when writing this note: for regex and the three 0.6B columns all 120 of 120
raw outputs in raw.jsonl equal those of run 2 (`../devtest-v2-v2schueler-17b-4f7f42a/raw.jsonl`).

Commit in result.json/result.md is `4f7f42a` (clean).
