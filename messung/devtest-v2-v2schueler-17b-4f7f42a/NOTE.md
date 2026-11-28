# NOTE

NOTE (review pruef-11, 2026-11-28): the field `model` in result.json is the server's GET /v1/models answer, which lists the Hugging Face cache, not the loaded model. For base-qwen3-0.6b (port 8301) it reads "(Qwen/Qwen3-1.7B)" although that server ran `--model Qwen/Qwen3-0.6B`. The identity of every row is `weights` (sha256), see identitaet.txt: base 0.6B f47f7117... equals the Hugging Face file Qwen/Qwen3-0.6B model.safetensors at revision c1899de2 (1503300328 bytes); base 1.7B shards 169ad53e... and 912becff... equal Qwen/Qwen3-1.7B at revision 70d244cc. measure.py from 3940f41 names weights instead of /v1/models.

Commit `4f7f42a-dirty`: git status --porcelain counted untracked files of the MacBook checkout; all scores were recomputed from raw.jsonl independently (pruef-11: 246 checks, 0 differences besides this label).

## Detail (port, --model, sha256 per column, from identitaet.txt)

| Column | Port | `--model` (ps) | weights sha256 (file) |
|---|---|---|---|
| base-qwen3-0.6b | 8301 | Qwen/Qwen3-0.6B (HF snapshot c1899de2) | f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b (model.safetensors) |
| tuned-v1-qwen3-0.6b | 8302 | ~/distil-airlock/modell-lauf1-seed-v1 | 9f88f9691e607b38ea9cc275f9c287faad05aa3a3854eefffbf92fd27fac3e30 (model.safetensors) |
| tuned-v2-qwen3-0.6b | 8305 | ~/distil-airlock/modell-Qwen3-0.6B-seed-v2 | 8be5bae7f68ddb8aafd726c873351781facbb42e4cef736c8a78b1ff77dee614 (model.safetensors) |
| base-qwen3-1.7b | 8303 | Qwen/Qwen3-1.7B (HF snapshot 70d244cc) | 969e383321949575f4facf392623f00bb554c8b2ba0744d5abb525189720b40b (see below) |
| tuned-v2-qwen3-1.7b | 8304 | ~/distil-airlock/modell-Qwen3-1.7B-seed-v2 | 6a00b42ac50187e564aa3a172c312f1a8bbe2066b248bf4875256c9f14812862 (model.safetensors) |

base-qwen3-1.7b has two shards. Its row value 969e3833... is the sha256 of the byte concatenation
model-00001-of-00002.safetensors + model-00002-of-00002.safetensors, which cannot be checked against Hugging Face.
The per-shard hashes (identitaet.txt, equal to the HF blob names) are
169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5 and
912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9; since 0e81884 measure.py takes them
as `weights=169ad53e...+912becff...` (shard file name order).
Provenance check in the form of identitaet.txt (bau-7 R1 Fund 7): base-qwen3-1.7b 8303 `169ad53ec313c3a34b06c0809216e4fc072cce444a5d4ff2b59690d064130ed5+912becff8d60672aa8628ef08c05898d9adf17c2ad4ae3caf99b065622fdeff9` = model-00001-of-00002.safetensors + model-00002-of-00002.safetensors (per-shard sha256, identitaet.txt `file:` lines of port 8303)  MATCH; the value 969e3833... in result.json of this run matches no single file.

The `model` values to disregard: 8301 and 8303 `(Qwen/Qwen3-1.7B)`, 8302 `(no model id: answer is not JSON)`
(empty HTTP 200 body), 8305 and 8304 `(ids: Qwen/Qwen3-1.7B, modell-...-seed-v2; loaded model not named)`.
The "+net" rows carry the same values and the same identity as their model row.

Confirmed by reviewer pruef-11 at 15:23 (2026-11-28): hash, shard and latency evidence; the raw outputs are
identical across runs. Rechecked when writing this note: for regex and the three 0.6B columns all 120 of 120 raw
outputs in raw.jsonl equal those of run 1 (`../devtest-v2-v2schueler-4f7f42a/raw.jsonl`); base-qwen3-0.6b and
base-qwen3-1.7b agree on only 36 of 120 raw outputs here, latency median 151 ms vs 302 ms.

Detail to the dirty label: tracked files were clean; checked 15:18 on the Mac clone, HEAD 4f7f42a, `git diff --stat` empty (see identitaet.txt). Since 43f6928 measure.py ignores untracked files for "-dirty".
