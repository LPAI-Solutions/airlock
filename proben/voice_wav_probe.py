"""Real run without a microphone: stream a WAV (24 kHz mono 16-bit) to our /api/voice/live like a browser would.

Usage: .venv/bin/python -m proben.voice_wav_probe <wav> <out.json> [ws-url] [--ask "<typed text>"] [--save-audio <answer.wav>]
Measures on the client side: stop sent -> first audio byte (ms), and keeps every event (text only, no audio).
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
import wave

import websockets


async def main(wav: str, out: str, url: str, ask: str | None, save: str | None = None) -> dict:
    ev, audio, t_stop, t_first, pcm_back = [], 0, None, None, []
    async with websockets.connect(url, max_size=2 ** 22) as ws:
        ev.append(json.loads(await ws.recv()))
        if ask:
            t_stop = time.perf_counter()
            await ws.send(json.dumps({"type": "ask", "text": ask}))
        else:
            with wave.open(wav) as w:
                assert w.getframerate() == 24000 and w.getnchannels() == 1 and w.getsampwidth() == 2, "need 24 kHz mono 16-bit"
                pcm = w.readframes(w.getnframes())
            await ws.send(json.dumps({"type": "start"}))
            for i in range(0, len(pcm), 3840):           # 80 ms frames at real-time pace
                await ws.send(pcm[i:i + 3840])
                await asyncio.sleep(0.08)
            await ws.send(b"\x00" * 3840 * 4)
            t_stop = time.perf_counter()
            await ws.send(json.dumps({"type": "stop"}))
        while True:
            m = await asyncio.wait_for(ws.recv(), 30)
            if isinstance(m, bytes):
                audio += len(m)
                pcm_back.append(m)
                t_first = t_first or time.perf_counter()
                continue
            d = json.loads(m)
            ev.append(d)
            if d.get("type") == "timing":
                break
    r = {"wav": wav, "ask": ask, "client_first_audio_ms": round((t_first - t_stop) * 1000, 1) if t_first else None,
         "audio_bytes": audio, "audio_s": round(audio / 48000, 2), "events": ev,
         "zeit": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    with open(out, "w") as f:
        json.dump(r, f, indent=1, ensure_ascii=False)
    if save:                                   # answer audio, only where asked (cloned voice: private folder)
        with wave.open(save, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"".join(pcm_back))
    return r


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = {k: a[a.index(k) + 1] for k in ("--ask", "--save-audio") if k in a}
    pos = [x for i, x in enumerate(a) if x not in opt and x not in opt.values()]
    url = pos[2] if len(pos) > 2 else "ws://127.0.0.1:8765/api/voice/live"
    r = asyncio.run(main(pos[0], pos[1], url, opt.get("--ask"), opt.get("--save-audio")))
    print(json.dumps({k: v for k, v in r.items() if k != "events"}, ensure_ascii=False))
    for e in r["events"]:
        if e.get("type") in ("heard", "door", "say", "timing", "error"):
            print(json.dumps(e, ensure_ascii=False))
