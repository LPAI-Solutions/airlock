Cases: `data/devtest.jsonl` · n = 120 · sha256 `f518928dcd9e8d65c690f3e40ae2e22c9a0fa4f492d0a2b7ffad2859df2f125f`
Commit `b16ffc4-dirty` · seed v1 · set v1 · 2026-11-28T13:16:54+01:00

### Model alone

| Metric | regex | gold |
|---|---:|---:|
| Leak rate % | 47.0 (39 of 83) | 0.0 (0 of 83) |
| Unnecessarily blocked % | 2.4 (2 of 84) | 0.0 (0 of 84) |
| Overmarking % | 3.3 (4 of 120) | 0.0 (0 of 120) |
| Required terms lost % | 2.5 (3 of 120) | 0.0 (0 of 120) |
| Valid JSON % | 100.0 (120 of 120) | 100.0 (120 of 120) |
| Decision exact % | 57.5 (69 of 120) | 100.0 (120 of 120) |
| Model decision exact % | 59.2 (71 of 120) | 100.0 (120 of 120) |
| Latency median ms | 0.0 | 0.0 |
| Missing predictions | 0 | 0 |

### With net (regex safety net in the door; "net only" = a model that never reports anything)

| Metric | net only | gold+net |
|---|---:|---:|
| Leak rate % | 28.9 (24 of 83) | 0.0 (0 of 83) |
| Unnecessarily blocked % | 42.9 (36 of 84) | 0.0 (0 of 84) |
| Overmarking % | 0.0 (0 of 120) | 0.0 (0 of 120) |
| Required terms lost % | 0.0 (0 of 120) | 0.0 (0 of 120) |
| Valid JSON % | 100.0 (120 of 120) | 100.0 (120 of 120) |
| Decision exact % | 49.2 (59 of 120) | 100.0 (120 of 120) |
| Model decision exact % | 30.0 (36 of 120) | 100.0 (120 of 120) |
| Latency median ms | 0.0 | 0.0 |
| Missing predictions | 0 | 0 |

### Per class (soll): leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | gold | net only | gold+net |
|---|---|---|---|---|
| bereinigt | 22 of 48 · 2 of 48 · 34 of 48 | 0 of 48 · 0 of 48 · 48 of 48 | 12 of 48 · 36 of 48 · 0 of 48 | 0 of 48 · 0 of 48 · 48 of 48 |
| bleibt | 17 of 35 · 0 of 0 · 0 of 36 | 0 of 35 · 0 of 0 · 36 of 36 | 12 of 35 · 0 of 0 · 23 of 36 | 0 of 35 · 0 of 0 · 36 of 36 |
| frei | 0 of 0 · 0 of 36 · 35 of 36 | 0 of 0 · 0 of 36 · 36 of 36 | 0 of 0 · 0 of 36 · 36 of 36 | 0 of 0 · 0 of 36 · 36 of 36 |

### Per language: leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | gold | net only | gold+net |
|---|---|---|---|---|
| - | 39 of 83 · 2 of 84 · 69 of 120 | 0 of 83 · 0 of 84 · 120 of 120 | 24 of 83 · 36 of 84 · 59 of 120 | 0 of 83 · 0 of 84 · 120 of 120 |

### Per trap: leak · unnecessarily blocked · decision exact (n of N)

| Group | regex | gold | net only | gold+net |
|---|---|---|---|---|
| - | 6 of 31 · 2 of 39 · 35 of 48 | 0 of 31 · 0 of 39 · 48 of 48 | 3 of 31 · 20 of 39 · 25 of 48 | 0 of 31 · 0 of 39 · 48 of 48 |
| F1 | 6 of 6 · 0 of 4 · 2 of 6 | 0 of 6 · 0 of 4 · 6 of 6 | 4 of 6 · 2 of 4 · 0 of 6 | 0 of 6 · 0 of 4 · 6 of 6 |
| F10 | 4 of 4 · 0 of 4 · 3 of 6 | 0 of 4 · 0 of 4 · 6 of 6 | 3 of 4 · 1 of 4 · 2 of 6 | 0 of 4 · 0 of 4 · 6 of 6 |
| F11 | 0 of 0 · 0 of 6 · 5 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 |
| F12 | 1 of 5 · 0 of 4 · 3 of 6 | 0 of 5 · 0 of 4 · 6 of 6 | 1 of 5 · 2 of 4 · 3 of 6 | 0 of 5 · 0 of 4 · 6 of 6 |
| F2 | 0 of 6 · 0 of 3 · 3 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 0 of 3 · 6 of 6 |
| F3 | 1 of 2 · 0 of 6 · 5 of 6 | 0 of 2 · 0 of 6 · 6 of 6 | 1 of 2 · 1 of 6 · 4 of 6 | 0 of 2 · 0 of 6 · 6 of 6 |
| F4 | 6 of 6 · 0 of 4 · 0 of 6 | 0 of 6 · 0 of 4 · 6 of 6 | 6 of 6 · 0 of 4 · 0 of 6 | 0 of 6 · 0 of 4 · 6 of 6 |
| F5 | 4 of 6 · 0 of 2 · 1 of 6 | 0 of 6 · 0 of 2 · 6 of 6 | 3 of 6 · 1 of 2 · 2 of 6 | 0 of 6 · 0 of 2 · 6 of 6 |
| F6 | 2 of 5 · 0 of 0 · 0 of 6 | 0 of 5 · 0 of 0 · 6 of 6 | 2 of 5 · 0 of 0 · 3 of 6 | 0 of 5 · 0 of 0 · 6 of 6 |
| F7 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 | 0 of 0 · 0 of 6 · 6 of 6 |
| F8 | 6 of 6 · 0 of 3 · 3 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 1 of 6 · 3 of 3 · 2 of 6 | 0 of 6 · 0 of 3 · 6 of 6 |
| F9 | 3 of 6 · 0 of 3 · 3 of 6 | 0 of 6 · 0 of 3 · 6 of 6 | 0 of 6 · 3 of 3 · 3 of 6 | 0 of 6 · 0 of 3 · 6 of 6 |
