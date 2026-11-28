# Video sentence (spoken), measured at 931b428

Source: pruef-15 `WORTLAUT-endlauf-pruef-15.md` (B3 and §6), verbatim. All numbers come from tag measured-2026-11-28 (code `931b428`).

## Spoken sentence (demo model tuned v2, Qwen3.5-2B, confirmed by the blind run)

> “On 50 test cases written by a colleague who never saw our code or training data, Airlock decided 49 correctly with our fine-tuned model – with the original, 15.”

Footnote (required): The original Qwen3.5-2B holds back every text that may go out (35 of 35); its 15 correct decisions are the cases that had to stay inside. Source: blind run at 931b428, measured once by the reception, counts only.

## Versions from the final run on devtest v2 (one per model; `messung/devtest-v2-endlauf-931b428`, tool readme_vergleich.py, pruef-15)

- Tuned v1 (Qwen3-0.6B, seed v1): “On 85 test cases unlike the seed examples, Airlock decided 65 correctly with our fine-tuned model – with the original, 47.”
- Tuned v2 (Qwen3.5-2B): “On 85 test cases unlike the seed examples, Airlock decided 80 correctly with our fine-tuned model – with the original, 15.” The original Qwen3.5-2B keeps almost every text inside (119 of 120).
