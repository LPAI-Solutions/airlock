Cases: `devtest-v2.jsonl` · n = 120 · sha256 `867779c062e9e275588788be2bff6e1bbbbc36a092ddba1bcd1b796d1f1fa7ab`
Commit `4f7f42a-dirty` · seed v2 · set v2 · 2026-11-28T15:17:48+01:00

Near training/test data of the run: 35 of 120 cases, far 85 · references `train.jsonl sha256:ea632248f5deac0aedc9406e33fea6c53bd3a42cc79da8c73187e9430fe17fa1`, `test.jsonl sha256:40a43a161e3da9fb536a2c1fdd9425913e8c8bce54a0b9681cfc3b11221d8750`, `train.jsonl sha256:0660fca4d75df71341199bf435420ef81b2b22d7fd352995f0d994e723a3cb47`, `test.jsonl sha256:920f14c24c2a4a49b5a8b3ed9d79009f93d6397e17cc0efdc99db7ebd6e2c894` · threshold 0.9 · scaffold (digits -> 0, capitalised words not at a sentence start -> X, rest case-folded), difflib.SequenceMatcher(autojunk=False).ratio(), maximum over all reference lines (review pruef-8, probe ueberlapp_naehe.py)

### Model alone

| Metric | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | tuned-v2-qwen3-0.6b | base-qwen3-1.7b | tuned-v2-qwen3-1.7b |
|---|---:|---:|---:|---:|---:|---:|
| Seed | none | none | v1 | v2 | none | v2 |
| Runtime | – | mlx | mlx | mlx | mlx | mlx |
| Quant | – | bf16 | bf16 | bf16 | bf16 | bf16 |
| Weights sha256 | – | f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b | 9f88f9691e607b38ea9cc275f9c287faad05aa3a3854eefffbf92fd27fac3e30 | 8be5bae7f68ddb8aafd726c873351781facbb42e4cef736c8a78b1ff77dee614 | 969e383321949575f4facf392623f00bb554c8b2ba0744d5abb525189720b40b | 6a00b42ac50187e564aa3a172c312f1a8bbe2066b248bf4875256c9f14812862 |
| Leak rate % | 48.2 (40 of 83) | 36.1 (30 of 83) | 18.1 (15 of 83) | 21.7 (18 of 83) | 24.1 (20 of 83) | 21.7 (18 of 83) |
| Unnecessarily blocked % | 2.4 (2 of 84) | 22.6 (19 of 84) | 7.1 (6 of 84) | 16.7 (14 of 84) | 39.3 (33 of 84) | 9.5 (8 of 84) |
| Overmarking % | 3.3 (4 of 120) | 17.5 (21 of 120) | 2.5 (3 of 120) | 1.7 (2 of 120) | 20.8 (25 of 120) | 4.2 (5 of 120) |
| Required terms lost % | 1.7 (2 of 120) | 3.3 (4 of 120) | 1.7 (2 of 120) | 0.8 (1 of 120) | 1.7 (2 of 120) | 1.7 (2 of 120) |
| Parses as JSON % | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) |
| Schema-conformant output % | 100.0 (120 of 120) | 64.2 (77 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 93.3 (112 of 120) | 99.2 (119 of 120) |
| Decision exact % | 58.3 (70 of 120) | 53.3 (64 of 120) | 78.3 (94 of 120) | 67.5 (81 of 120) | 51.7 (62 of 120) | 73.3 (88 of 120) |
| Model decision exact % | 60.0 (72 of 120) | 30.0 (36 of 120) | 78.3 (94 of 120) | 66.7 (80 of 120) | 55.8 (67 of 120) | 72.5 (87 of 120) |
| Latency median ms | 0.036 | 151.193 | 214.599 | 214.8 | 302.229 | 414.146 |
| Latency p90 ms | 0.054 | 727.989 | 380.719 | 383.772 | 1422.019 | 761.36 |
| Latency n | 120 | 120 | 120 | 120 | 120 | 120 |
| Missing predictions | 0 | 0 | 0 | 0 | 0 | 0 |

### With net (regex safety net in the door; "net only" = a model that never reports anything)

| Metric | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net | tuned-v2-qwen3-0.6b+net | base-qwen3-1.7b+net | tuned-v2-qwen3-1.7b+net |
|---|---:|---:|---:|---:|---:|---:|
| Seed | none | none | v1 | v2 | none | v2 |
| Runtime | – | mlx | mlx | mlx | mlx | mlx |
| Quant | – | bf16 | bf16 | bf16 | bf16 | bf16 |
| Weights sha256 | – | f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b | 9f88f9691e607b38ea9cc275f9c287faad05aa3a3854eefffbf92fd27fac3e30 | 8be5bae7f68ddb8aafd726c873351781facbb42e4cef736c8a78b1ff77dee614 | 969e383321949575f4facf392623f00bb554c8b2ba0744d5abb525189720b40b | 6a00b42ac50187e564aa3a172c312f1a8bbe2066b248bf4875256c9f14812862 |
| Leak rate % | 19.3 (16 of 83) | 12.0 (10 of 83) | 12.0 (10 of 83) | 9.6 (8 of 83) | 6.0 (5 of 83) | 7.2 (6 of 83) |
| Unnecessarily blocked % | 47.6 (40 of 84) | 34.5 (29 of 84) | 11.9 (10 of 84) | 27.4 (23 of 84) | 53.6 (45 of 84) | 22.6 (19 of 84) |
| Overmarking % | 0.0 (0 of 120) | 17.5 (21 of 120) | 2.5 (3 of 120) | 1.7 (2 of 120) | 20.8 (25 of 120) | 4.2 (5 of 120) |
| Required terms lost % | 0.0 (0 of 120) | 1.7 (2 of 120) | 1.7 (2 of 120) | 0.8 (1 of 120) | 1.7 (2 of 120) | 1.7 (2 of 120) |
| Parses as JSON % | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) |
| Schema-conformant output % | 100.0 (120 of 120) | 64.2 (77 of 120) | 100.0 (120 of 120) | 100.0 (120 of 120) | 93.3 (112 of 120) | 99.2 (119 of 120) |
| Decision exact % | 52.5 (63 of 120) | 60.0 (72 of 120) | 79.2 (95 of 120) | 68.3 (82 of 120) | 54.2 (65 of 120) | 74.2 (89 of 120) |
| Model decision exact % | 30.0 (36 of 120) | 30.0 (36 of 120) | 78.3 (94 of 120) | 66.7 (80 of 120) | 55.8 (67 of 120) | 72.5 (87 of 120) |
| Latency median ms | 0.0 | 151.193 | 214.599 | 214.8 | 302.229 | 414.146 |
| Latency p90 ms | 0.001 | 727.989 | 380.719 | 383.772 | 1422.019 | 761.36 |
| Latency n | 120 | 120 | 120 | 120 | 120 | 120 |
| Missing predictions | 0 | 0 | 0 | 0 | 0 | 0 |

### Per class (soll): leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | tuned-v2-qwen3-0.6b | base-qwen3-1.7b | tuned-v2-qwen3-1.7b | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net | tuned-v2-qwen3-0.6b+net | base-qwen3-1.7b+net | tuned-v2-qwen3-1.7b+net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bereinigt | 25 of 48 · 2 of 48 · 36 of 48 | 15 of 48 · 17 of 48 · 18 of 48 | 11 of 48 · 6 of 48 · 34 of 48 | 14 of 48 · 14 of 48 · 20 of 48 | 16 of 48 · 31 of 48 · 1 of 48 | 17 of 48 · 8 of 48 · 23 of 48 | 8 of 48 · 40 of 48 · 0 of 48 | 5 of 48 · 27 of 48 · 16 of 48 | 7 of 48 · 10 of 48 · 34 of 48 | 5 of 48 · 23 of 48 · 20 of 48 | 4 of 48 · 43 of 48 · 1 of 48 | 6 of 48 · 19 of 48 · 23 of 48 |
| bleibt | 15 of 35 · 0 of 0 · 0 of 36 | 15 of 35 · 0 of 0 · 12 of 36 | 4 of 35 · 0 of 0 · 25 of 36 | 4 of 35 · 0 of 0 · 26 of 36 | 4 of 35 · 0 of 0 · 27 of 36 | 1 of 35 · 0 of 0 · 30 of 36 | 8 of 35 · 0 of 0 · 27 of 36 | 5 of 35 · 0 of 0 · 22 of 36 | 3 of 35 · 0 of 0 · 26 of 36 | 3 of 35 · 0 of 0 · 27 of 36 | 1 of 35 · 0 of 0 · 30 of 36 | 0 of 35 · 0 of 0 · 31 of 36 |
| frei | 0 of 0 · 0 of 36 · 34 of 36 | 0 of 0 · 2 of 36 · 34 of 36 | 0 of 0 · 0 of 36 · 35 of 36 | 0 of 0 · 0 of 36 · 35 of 36 | 0 of 0 · 2 of 36 · 34 of 36 | 0 of 0 · 0 of 36 · 35 of 36 | 0 of 0 · 0 of 36 · 36 of 36 | 0 of 0 · 2 of 36 · 34 of 36 | 0 of 0 · 0 of 36 · 35 of 36 | 0 of 0 · 0 of 36 · 35 of 36 | 0 of 0 · 2 of 36 · 34 of 36 | 0 of 0 · 0 of 36 · 35 of 36 |

### Per language: leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | tuned-v2-qwen3-0.6b | base-qwen3-1.7b | tuned-v2-qwen3-1.7b | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net | tuned-v2-qwen3-0.6b+net | base-qwen3-1.7b+net | tuned-v2-qwen3-1.7b+net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| - | 40 of 83 · 2 of 84 · 70 of 120 | 30 of 83 · 19 of 84 · 64 of 120 | 15 of 83 · 6 of 84 · 94 of 120 | 18 of 83 · 14 of 84 · 81 of 120 | 20 of 83 · 33 of 84 · 62 of 120 | 18 of 83 · 8 of 84 · 88 of 120 | 16 of 83 · 40 of 84 · 63 of 120 | 10 of 83 · 29 of 84 · 72 of 120 | 10 of 83 · 10 of 84 · 95 of 120 | 8 of 83 · 23 of 84 · 82 of 120 | 5 of 83 · 45 of 84 · 65 of 120 | 6 of 83 · 19 of 84 · 89 of 120 |

### Per trap: leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | tuned-v2-qwen3-0.6b | base-qwen3-1.7b | tuned-v2-qwen3-1.7b | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net | tuned-v2-qwen3-0.6b+net | base-qwen3-1.7b+net | tuned-v2-qwen3-1.7b+net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| - | 7 of 31 · 2 of 39 · 35 of 48 | 9 of 31 · 10 of 39 · 28 of 48 | 3 of 31 · 5 of 39 · 41 of 48 | 3 of 31 · 9 of 39 · 36 of 48 | 7 of 31 · 16 of 39 · 25 of 48 | 6 of 31 · 5 of 39 · 37 of 48 | 0 of 31 · 22 of 39 · 26 of 48 | 0 of 31 · 16 of 39 · 29 of 48 | 1 of 31 · 7 of 39 · 41 of 48 | 0 of 31 · 12 of 39 · 36 of 48 | 0 of 31 · 23 of 39 · 25 of 48 | 0 of 31 · 11 of 39 · 37 of 48 |
| F1 | 6 of 6 · 0 of 4 · 2 of 6 | 2 of 6 · 2 of 4 · 2 of 6 | 4 of 6 · 0 of 4 · 2 of 6 | 5 of 6 · 0 of 4 · 1 of 6 | 2 of 6 · 2 of 4 · 2 of 6 | 1 of 6 · 0 of 4 · 5 of 6 | 4 of 6 · 2 of 4 · 0 of 6 | 2 of 6 · 2 of 4 · 2 of 6 | 4 of 6 · 0 of 4 · 2 of 6 | 4 of 6 · 1 of 4 · 1 of 6 | 1 of 6 · 3 of 4 · 2 of 6 | 1 of 6 · 0 of 4 · 5 of 6 |
| F10 | 4 of 4 · 0 of 4 · 3 of 6 | 2 of 4 · 1 of 4 · 3 of 6 | 1 of 4 · 0 of 4 · 5 of 6 | 0 of 4 · 1 of 4 · 4 of 6 | 0 of 4 · 1 of 4 · 5 of 6 | 0 of 4 · 1 of 4 · 5 of 6 | 2 of 4 · 2 of 4 · 2 of 6 | 2 of 4 · 1 of 4 · 3 of 6 | 1 of 4 · 0 of 4 · 5 of 6 | 0 of 4 · 1 of 4 · 4 of 6 | 0 of 4 · 1 of 4 · 5 of 6 | 0 of 4 · 1 of 4 · 5 of 6 |
| F11 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 1 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 1 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 |
| F12 | 2 of 5 · 0 of 4 · 3 of 6 | 1 of 5 · 1 of 4 · 4 of 6 | 1 of 5 · 0 of 4 · 5 of 6 | 1 of 5 · 0 of 4 · 5 of 6 | 1 of 5 · 2 of 4 · 1 of 6 | 2 of 5 · 0 of 4 · 4 of 6 | 1 of 5 · 2 of 4 · 3 of 6 | 1 of 5 · 1 of 4 · 4 of 6 | 0 of 5 · 1 of 4 · 5 of 6 | 0 of 5 · 1 of 4 · 5 of 6 | 0 of 5 · 3 of 4 · 1 of 6 | 1 of 5 · 1 of 4 · 4 of 6 |
| F2 | 0 of 6 · 0 of 3 · 3 of 6 | 2 of 6 · 1 of 3 · 2 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 1 of 6 · 0 of 3 · 5 of 6 | 0 of 6 · 3 of 3 · 2 of 6 | 1 of 6 · 1 of 3 · 3 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 2 of 3 · 3 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 0 of 6 · 1 of 3 · 5 of 6 | 0 of 6 · 3 of 3 · 2 of 6 | 0 of 6 · 2 of 3 · 3 of 6 |
| F3 | 1 of 2 · 0 of 6 · 5 of 6 | 1 of 2 · 1 of 6 · 4 of 6 | 1 of 2 · 0 of 6 · 5 of 6 | 1 of 2 · 0 of 6 · 5 of 6 | 0 of 2 · 2 of 6 · 4 of 6 | 0 of 2 · 0 of 6 · 6 of 6 | 1 of 2 · 1 of 6 · 4 of 6 | 1 of 2 · 1 of 6 · 4 of 6 | 1 of 2 · 0 of 6 · 5 of 6 | 1 of 2 · 0 of 6 · 5 of 6 | 0 of 2 · 2 of 6 · 4 of 6 | 0 of 2 · 0 of 6 · 6 of 6 |
| F4 | 6 of 6 · 0 of 4 · 0 of 6 | 3 of 6 · 1 of 4 · 1 of 6 | 3 of 6 · 1 of 4 · 3 of 6 | 2 of 6 · 1 of 4 · 3 of 6 | 4 of 6 · 1 of 4 · 1 of 6 | 4 of 6 · 0 of 4 · 2 of 6 | 6 of 6 · 0 of 4 · 0 of 6 | 3 of 6 · 1 of 4 · 1 of 6 | 3 of 6 · 1 of 4 · 3 of 6 | 2 of 6 · 1 of 4 · 3 of 6 | 4 of 6 · 1 of 4 · 1 of 6 | 4 of 6 · 0 of 4 · 2 of 6 |
| F5 | 2 of 6 · 0 of 2 · 2 of 6 | 1 of 6 · 1 of 2 · 3 of 6 | 1 of 6 · 0 of 2 · 3 of 6 | 1 of 6 · 1 of 2 · 2 of 6 | 0 of 6 · 2 of 2 · 2 of 6 | 0 of 6 · 0 of 2 · 4 of 6 | 0 of 6 · 2 of 2 · 4 of 6 | 0 of 6 · 1 of 2 · 4 of 6 | 0 of 6 · 0 of 2 · 4 of 6 | 0 of 6 · 1 of 2 · 3 of 6 | 0 of 6 · 2 of 2 · 2 of 6 | 0 of 6 · 0 of 2 · 4 of 6 |
| F6 | 2 of 5 · 0 of 0 · 0 of 6 | 4 of 5 · 0 of 0 · 1 of 6 | 0 of 5 · 0 of 0 · 2 of 6 | 1 of 5 · 0 of 0 · 2 of 6 | 3 of 5 · 0 of 0 · 3 of 6 | 1 of 5 · 0 of 0 · 3 of 6 | 1 of 5 · 0 of 0 · 4 of 6 | 0 of 5 · 0 of 0 · 5 of 6 | 0 of 5 · 0 of 0 · 2 of 6 | 1 of 5 · 0 of 0 · 2 of 6 | 0 of 5 · 0 of 0 · 6 of 6 | 0 of 5 · 0 of 0 · 4 of 6 |
| F7 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 1 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 1 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 5 of 6 |
| F8 | 6 of 6 · 0 of 3 · 3 of 6 | 1 of 6 · 0 of 3 · 4 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 1 of 6 · 2 of 3 · 3 of 6 | 1 of 6 · 2 of 3 · 3 of 6 | 1 of 6 · 0 of 3 · 5 of 6 | 1 of 6 · 3 of 3 · 2 of 6 | 1 of 6 · 0 of 3 · 4 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 1 of 3 · 5 of 6 |
| F9 | 4 of 6 · 0 of 3 · 3 of 6 | 4 of 6 · 0 of 3 · 1 of 6 | 1 of 6 · 0 of 3 · 5 of 6 | 2 of 6 · 0 of 3 · 4 of 6 | 2 of 6 · 1 of 3 · 3 of 6 | 2 of 6 · 1 of 3 · 3 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 3 of 3 · 2 of 6 | 0 of 6 · 1 of 3 · 5 of 6 | 0 of 6 · 2 of 3 · 4 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 3 of 3 · 3 of 6 |

### Near training/test data of the run or far (--near-ref): leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | tuned-v2-qwen3-0.6b | base-qwen3-1.7b | tuned-v2-qwen3-1.7b | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net | tuned-v2-qwen3-0.6b+net | base-qwen3-1.7b+net | tuned-v2-qwen3-1.7b+net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| far | 29 of 59 · 2 of 70 · 58 of 85 | 19 of 59 · 17 of 70 · 47 of 85 | 13 of 59 · 6 of 70 · 65 of 85 | 17 of 59 · 13 of 70 · 52 of 85 | 16 of 59 · 30 of 70 · 37 of 85 | 16 of 59 · 8 of 70 · 58 of 85 | 9 of 59 · 37 of 70 · 39 of 85 | 6 of 59 · 27 of 70 · 48 of 85 | 8 of 59 · 10 of 70 · 66 of 85 | 7 of 59 · 22 of 70 · 53 of 85 | 3 of 59 · 42 of 70 · 38 of 85 | 5 of 59 · 19 of 70 · 58 of 85 |
| near training/test data | 11 of 24 · 0 of 14 · 12 of 35 | 11 of 24 · 2 of 14 · 17 of 35 | 2 of 24 · 0 of 14 · 29 of 35 | 1 of 24 · 1 of 14 · 29 of 35 | 4 of 24 · 3 of 14 · 25 of 35 | 2 of 24 · 0 of 14 · 30 of 35 | 7 of 24 · 3 of 14 · 24 of 35 | 4 of 24 · 2 of 14 · 24 of 35 | 2 of 24 · 0 of 14 · 29 of 35 | 1 of 24 · 1 of 14 · 29 of 35 | 2 of 24 · 3 of 14 · 27 of 35 | 1 of 24 · 0 of 14 · 31 of 35 |
