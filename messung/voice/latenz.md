# Voice latency, real runs (2026-11-28)

Measured with `proben/voice_wav_probe.py`: WAV (24 kHz) streamed at real-time pace to /api/voice/live,
first answer audio byte after the client sent stop. Server: AIRLOCK_DETECTOR=regex, Gemini gemini-3.1-flash-lite.

Note (gauntlet R1, Fund 1): these runs were measured BEFORE the fix. Since then the voice path needs the model
detector: with AIRLOCK_DETECTOR=regex (or placeholder) every spoken turn gets the route `ungeprueft` and nothing goes
to Gemini. The numbers below stay as measured; the door time with the model detector is not in this table.

| run | voice | route | first audio ms (client) | STT final ms | door+STT ms | TTS open ms | answer audio s |
|---|---|---|---|---|---|---|---|
| run1-home.json | default (Gareth) | agent | 3920.5 | 535.3 | 536.1 | 180.7 | 1.88 |
| run2-home.json | default (Gareth) | agent | 3187.1 | 528.8 | 529.7 | 171.1 | 11.16 |
| run3-home.json | default (Gareth) | agent | 1408.5 | 522.5 | 523.5 | 183.0 | 11.56 |
| run4-holdback.json | default (Gareth) | agent | 1608.9 | 532.9 | 533.3 | 157.6 | 5.56 |
| run5-patient.json | default (Gareth) | personendaten | 779.4 | 524.2 | 525.3 | 171.7 | 5.64 |
| end-holdback.json | default (Gareth) | agent | 1426.1 | 549.5 | 549.9 | 160.4 | 6.2 |
| end-home-1.json | default (Gareth) | agent | 1637.3 | 526.7 | 527.5 | 171.2 | 11.24 |
| end-home-2.json | default (Gareth) | agent | 1365.9 | 519.3 | 520.0 | 149.6 | 11.4 |
| end-home-3.json | default (Gareth) | agent | 1340.1 | 522.5 | 523.1 | 160.6 | 11.24 |
| end-patient.json | default (Gareth) | personendaten | 787.0 | 525.2 | 526.2 | 169.6 | 5.72 |
| malika-holdback.json | cloned (Malika) | agent | 1734.5 | 531.2 | 531.7 | 161.0 | 5.56 |
| malika-home.json | cloned (Malika) | agent | 1478.0 | 521.4 | 522.2 | 172.5 | 11.96 |
| malika-patient.json | cloned (Malika) | personendaten | 778.7 | 534.4 | 535.5 | 158.5 | 5.56 |

run1/run2 are before the fixes (run1: thinking ate the token budget, answer cut to "I'm not"; run2: gemini-3.8-flash,
3187 ms). From run3 on: gemini-3.1-flash-lite, model request started while the voice socket opens.
Target "first sound under 3 s after the question": end-* and malika-* runs 778.7 .. 1734.5 ms, 8 of 8 under 3 s.
Closing line with the cloned voice (proben/voice_tempo_probe.py, STT on the output): padding_bonus unset 11.88 s,
-0.5 11.40 s, -1.0 11.16 s; break tag before "certainly" heard as a pause, not spoken (3 of 3).
Answer audio with the cloned voice lies only in the private folder outside every repo, not here.
