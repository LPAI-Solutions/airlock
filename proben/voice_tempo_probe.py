"""Closing line: duration and whether the break tag is spoken literally (TTS realtime -> STT realtime).

Usage: GRADIUM_PADDING_BONUS=<x> .venv/bin/python -m proben.voice_tempo_probe <numbers.json> [<private answer.wav>]
Numbers only into the repo; the audio (cloned voice) only into the private folder given.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
import wave

from app import voice
from app.bausteine import gradium_live as g


async def main(out: str, wav: str | None):
    saetze = [voice.sprechfassung(s) for s in voice.SATZENDE.findall(voice.SCHLUSS + " ") and
              [m[0].strip() for m in voice.SATZENDE.findall(voice.SCHLUSS + " ")]]
    m = g.TTSMessung()
    pcm = b"".join([c async for c in g.tts(saetze, messung=m)])
    stt = await g.STTLive("en").start()
    for i in range(0, len(pcm), g.STT_CHUNK):
        await stt.send(pcm[i:i + g.STT_CHUNK]); await asyncio.sleep(0.02)
    await stt.send(b"\x00" * g.STT_CHUNK * 6)
    erg = await stt.finish()
    if wav:
        with wave.open(wav, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(g.TTS_RATE); w.writeframes(pcm)
    r = {"voice_is_default": g.stimme() == g.STIMME, "padding_bonus": g.tempo_bonus(), "saetze_an_tts": saetze,
         "audio_s": round(len(pcm) / 2 / g.TTS_RATE, 2), "first_audio_ms": round(m.t_first_audio_ms or -1, 1),
         "stt_text": erg.text, "break_gesprochen": "break" in erg.text.lower() or "time" in erg.text.lower(),
         "zeit": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    with open(out, "w") as f:
        json.dump(r, f, indent=1, ensure_ascii=False)
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
