"""One single probe against Gradium realtime (no load): TTS WebSocket -> WAV, then STT WebSocket on that WAV.

Usage: .venv/bin/python -m proben.voice_live_probe "<invented english sentence>" messung/voice/<name>
Writes <name>.wav (24 kHz mono 16-bit) and <name>.json (latencies in ms, byte counts, transcript). Never prints the key.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
import wave
from pathlib import Path

from app.bausteine import gradium_live as g


async def main(text: str, ziel: Path) -> dict:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    m = g.TTSMessung()
    t0 = time.perf_counter()
    pcm = b"".join([c async for c in g.tts([text], messung=m)])
    tts_total = (time.perf_counter() - t0) * 1000
    with wave.open(str(ziel.with_suffix(".wav")), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(g.TTS_RATE); w.writeframes(pcm)
    stt = await g.STTLive("en").start()
    # real-time pacing like a microphone: 80 ms frames, 80 ms apart
    for i in range(0, len(pcm), g.STT_CHUNK):
        await stt.send(pcm[i:i + g.STT_CHUNK])
        await asyncio.sleep(0.08)
    await stt.send(b"\x00" * g.STT_CHUNK * 6)       # 0.5 s silence, as after speaking
    erg = await stt.finish()
    out = {"text_in": text, "voice_id": g.stimme(), "tts_open_ms": round(m.t_open_ms, 1),
           "tts_first_audio_after_text_ms": round(m.t_first_audio_ms or -1, 1), "tts_total_ms": round(tts_total, 1),
           "tts_bytes": m.bytes, "audio_s": round(m.bytes / 2 / g.TTS_RATE, 2),
           "stt_final_after_eos_ms": round(erg.t_final_ms or -1, 1), "stt_text": erg.text,
           "zeit": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    ziel.with_suffix(".json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return out


if __name__ == "__main__":
    print(json.dumps(asyncio.run(main(sys.argv[1], Path(sys.argv[2]))), indent=1, ensure_ascii=False))
