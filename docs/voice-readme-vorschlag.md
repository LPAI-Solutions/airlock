# README proposal for the voice page (for bau-4 to merge; README itself untouched here)

## Voice (Gradium realtime)

`/voice` lets you talk to Airlock about the project and the door status. **Never speak patient data. Speech
recognition runs in the cloud (Gradium); for a fully local setup swap in a local speech recognizer.**
Patient questions are typed on the main page and go through the door as before.

- The browser streams microphone audio to our server only; the server relays it to Gradium speech recognition
  over WebSocket (`app/bausteine/gradium_live.py`). The Gradium key never reaches the browser.
- The recognised text goes through the door first (`core/gate.py` `check`, unchanged). If the door sees personal
  details, or cannot check, the voice says one fixed sentence ("Please don't speak personal details. Type it, so the
  airlock can check it first.") and nothing is passed on.
- Otherwise Gemini phrases a short answer from `app/voice_wissen.md` plus the last typed door run reduced to counts
  and kinds (never values, never the original text). It streams sentence by sentence into Gradium realtime TTS.
- The voice is Malika's, cloned with her consent (`GRADIUM_VOICE_ID`). It never claims to be Malika and refuses
  questions about family, home, health, other people, politics, prices or promises.
- Measured (`messung/voice/latenz.md`): first sound 0.8 to 1.7 s after you stop speaking, 8 of 8 runs under 3 s.

Start: `./start.sh`, then open `http://127.0.0.1:8000/voice` (hold the button or the space bar to talk).
Env: `GRADIUM_API_KEY`, `GEMINI_API_KEY`, optional `GRADIUM_VOICE_ID`, `GRADIUM_PADDING_BONUS`, `GEMINI_VOICE_MODELL`.
Needs `websockets==17.4` (in `requirements.txt`).
