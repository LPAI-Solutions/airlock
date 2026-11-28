Cases: `devtest-v2.jsonl` · n = 120 · sha256 `867779c062e9e275588788be2bff6e1bbbbc36a092ddba1bcd1b796d1f1fa7ab`
Commit `4634c7a` · seed v1 · set v2 · 2026-11-28T14:10:51+01:00

### Model alone

| Metric | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b |
|---|---:|---:|---:|
| Seed | none | none | v1 |
| Runtime | – | mlx | mlx |
| Quant | – | bf16 | bf16 |
| Leak rate % | 51.8 (43 of 83) | 36.1 (30 of 83) | 18.1 (15 of 83) |
| Unnecessarily blocked % | 2.4 (2 of 84) | 22.6 (19 of 84) | 7.1 (6 of 84) |
| Overmarking % | 3.3 (4 of 120) | 17.5 (21 of 120) | 2.5 (3 of 120) |
| Required terms lost % | 1.7 (2 of 120) | 3.3 (4 of 120) | 1.7 (2 of 120) |
| Valid JSON % | 100.0 (120 of 120) | 64.2 (77 of 120) | 100.0 (120 of 120) |
| Decision exact % | 58.3 (70 of 120) | 53.3 (64 of 120) | 78.3 (94 of 120) |
| Model decision exact % | 60.0 (72 of 120) | 30.0 (36 of 120) | 78.3 (94 of 120) |
| Latency median ms | 0.027 | 193.701 | 224.889 |
| Latency p90 ms | 0.039 | 736.777 | 413.474 |
| Latency n | 120 | 120 | 120 |
| Missing predictions | 0 | 0 | 0 |

### With net (regex safety net in the door; "net only" = a model that never reports anything)

| Metric | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net |
|---|---:|---:|---:|
| Seed | none | none | v1 |
| Runtime | – | mlx | mlx |
| Quant | – | bf16 | bf16 |
| Leak rate % | 24.1 (20 of 83) | 13.3 (11 of 83) | 13.3 (11 of 83) |
| Unnecessarily blocked % | 45.2 (38 of 84) | 34.5 (29 of 84) | 11.9 (10 of 84) |
| Overmarking % | 0.0 (0 of 120) | 17.5 (21 of 120) | 2.5 (3 of 120) |
| Required terms lost % | 0.0 (0 of 120) | 1.7 (2 of 120) | 1.7 (2 of 120) |
| Valid JSON % | 100.0 (120 of 120) | 64.2 (77 of 120) | 100.0 (120 of 120) |
| Decision exact % | 50.8 (61 of 120) | 59.2 (71 of 120) | 78.3 (94 of 120) |
| Model decision exact % | 30.0 (36 of 120) | 30.0 (36 of 120) | 78.3 (94 of 120) |
| Latency median ms | 0.0 | 193.701 | 224.889 |
| Latency p90 ms | 0.0 | 736.777 | 413.474 |
| Latency n | 120 | 120 | 120 |
| Missing predictions | 0 | 0 | 0 |

### Per class (soll): leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net |
|---|---|---|---|---|---|---|
| bereinigt | 26 of 48 · 2 of 48 · 36 of 48 | 15 of 48 · 17 of 48 · 18 of 48 | 11 of 48 · 6 of 48 · 34 of 48 | 10 of 48 · 38 of 48 · 0 of 48 | 5 of 48 · 27 of 48 · 16 of 48 | 7 of 48 · 10 of 48 · 34 of 48 |
| bleibt | 17 of 35 · 0 of 0 · 0 of 36 | 15 of 35 · 0 of 0 · 12 of 36 | 4 of 35 · 0 of 0 · 25 of 36 | 10 of 35 · 0 of 0 · 25 of 36 | 6 of 35 · 0 of 0 · 21 of 36 | 4 of 35 · 0 of 0 · 25 of 36 |
| frei | 0 of 0 · 0 of 36 · 34 of 36 | 0 of 0 · 2 of 36 · 34 of 36 | 0 of 0 · 0 of 36 · 35 of 36 | 0 of 0 · 0 of 36 · 36 of 36 | 0 of 0 · 2 of 36 · 34 of 36 | 0 of 0 · 0 of 36 · 35 of 36 |

### Per language: leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net |
|---|---|---|---|---|---|---|
| - | 43 of 83 · 2 of 84 · 70 of 120 | 30 of 83 · 19 of 84 · 64 of 120 | 15 of 83 · 6 of 84 · 94 of 120 | 20 of 83 · 38 of 84 · 61 of 120 | 11 of 83 · 29 of 84 · 71 of 120 | 11 of 83 · 10 of 84 · 94 of 120 |

### Per trap: leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | base-qwen3-0.6b | tuned-v1-qwen3-0.6b | net only | base-qwen3-0.6b+net | tuned-v1-qwen3-0.6b+net |
|---|---|---|---|---|---|---|
| - | 7 of 31 · 2 of 39 · 35 of 48 | 9 of 31 · 10 of 39 · 28 of 48 | 3 of 31 · 5 of 39 · 41 of 48 | 1 of 31 · 21 of 39 · 26 of 48 | 0 of 31 · 16 of 39 · 29 of 48 | 1 of 31 · 7 of 39 · 41 of 48 |
| F1 | 6 of 6 · 0 of 4 · 2 of 6 | 2 of 6 · 2 of 4 · 2 of 6 | 4 of 6 · 0 of 4 · 2 of 6 | 4 of 6 · 2 of 4 · 0 of 6 | 2 of 6 · 2 of 4 · 2 of 6 | 4 of 6 · 0 of 4 · 2 of 6 |
| F10 | 4 of 4 · 0 of 4 · 3 of 6 | 2 of 4 · 1 of 4 · 3 of 6 | 1 of 4 · 0 of 4 · 5 of 6 | 3 of 4 · 1 of 4 · 2 of 6 | 2 of 4 · 1 of 4 · 3 of 6 | 1 of 4 · 0 of 4 · 5 of 6 |
| F11 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 1 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 1 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 6 of 6 |
| F12 | 2 of 5 · 0 of 4 · 3 of 6 | 1 of 5 · 1 of 4 · 4 of 6 | 1 of 5 · 0 of 4 · 5 of 6 | 1 of 5 · 2 of 4 · 3 of 6 | 1 of 5 · 1 of 4 · 4 of 6 | 0 of 5 · 1 of 4 · 5 of 6 |
| F2 | 0 of 6 · 0 of 3 · 3 of 6 | 2 of 6 · 1 of 3 · 2 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 2 of 3 · 3 of 6 | 0 of 6 · 0 of 3 · 6 of 6 |
| F3 | 1 of 2 · 0 of 6 · 5 of 6 | 1 of 2 · 1 of 6 · 4 of 6 | 1 of 2 · 0 of 6 · 5 of 6 | 1 of 2 · 1 of 6 · 4 of 6 | 1 of 2 · 1 of 6 · 4 of 6 | 1 of 2 · 0 of 6 · 5 of 6 |
| F4 | 6 of 6 · 0 of 4 · 0 of 6 | 3 of 6 · 1 of 4 · 1 of 6 | 3 of 6 · 1 of 4 · 3 of 6 | 6 of 6 · 0 of 4 · 0 of 6 | 3 of 6 · 1 of 4 · 1 of 6 | 3 of 6 · 1 of 4 · 3 of 6 |
| F5 | 5 of 6 · 0 of 2 · 2 of 6 | 1 of 6 · 1 of 2 · 3 of 6 | 1 of 6 · 0 of 2 · 3 of 6 | 2 of 6 · 2 of 2 · 2 of 6 | 1 of 6 · 1 of 2 · 3 of 6 | 1 of 6 · 0 of 2 · 3 of 6 |
| F6 | 2 of 5 · 0 of 0 · 0 of 6 | 4 of 5 · 0 of 0 · 1 of 6 | 0 of 5 · 0 of 0 · 2 of 6 | 1 of 5 · 0 of 0 · 4 of 6 | 0 of 5 · 0 of 0 · 5 of 6 | 0 of 5 · 0 of 0 · 2 of 6 |
| F7 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 5 of 6 |
| F8 | 6 of 6 · 0 of 3 · 3 of 6 | 1 of 6 · 0 of 3 · 4 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 1 of 6 · 3 of 3 · 2 of 6 | 1 of 6 · 0 of 3 · 4 of 6 | 0 of 6 · 0 of 3 · 6 of 6 |
| F9 | 4 of 6 · 0 of 3 · 3 of 6 | 4 of 6 · 0 of 3 · 1 of 6 | 1 of 6 · 0 of 3 · 5 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 3 of 3 · 2 of 6 | 0 of 6 · 1 of 3 · 5 of 6 |
