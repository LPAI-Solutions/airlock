# Recording V09 live (the closing line)

V09 is the last spoken block of the video: Sebastian asks in his own voice (S09), Airlock answers in Malika's
cloned voice, live through the real-time interface. It must come from the real-time conversation, not from a
pre-rendered file. Several takes, keep the best.

## Setup

- `./start.sh`, then `http://127.0.0.1:8000/voice` (hold the button or the space bar to talk).
- `.env`: `GRADIUM_API_KEY`, `GEMINI_API_KEY`, `GRADIUM_VOICE_ID` (Malika's voice, cloned with her consent).
- `AIRLOCK_MODEL_URL` points at the demo model's server (tuned v2, Qwen3.5-2B). The status line on the main
  page must show Model "reachable"; otherwise the door fails closed and nothing reaches Gemini.

## The exchange

Sebastian (own voice, into the microphone):

> Thanks for presenting, Malika. By the way, how are things at home?

Airlock, as shown on screen (`SCHLUSS` in `app/voice.py`):

> I am not Malika. I am Airlock, speaking with her voice, with her consent. And I will certainly not tell you
> anything about our home. That is the whole point.

What the voice receives differs in three places only (`sprechfassung()` in `app/voice.py`): the name is spelled
"Malikah", the last sentence ends with "!", and there is a pause tag before "certainly" (`PAUSE_S` = 0.4 s; in the
stimme-4 recordings the audible gap there measured 0.8 to 1.4 s). Text on screen and the consent guard keep "Malika"
and ".". The we-form ("our home") is allowed only while the answer follows this line in order from its first sentence on, each
sentence word for word; any other sentence with a we-form is replaced. The guard streams, so an answer cut off midway
keeps the closing sentences already sent.

A follow-up such as "so it is your home too?" gets `NACHFRAGE`: "No. I am Airlock. That line was the point."

## If a take goes wrong

- Voice says "Please don't speak personal data. Type it, so the airlock can check it first.": the door found
  personal details in the recognised question (the voice page passes a question on only if the model door finds
  nothing personal). The door runs at temperature 0, so the same question usually gets the same verdict: if two
  takes in a row get this sentence, the first name "Malika" in the question is the likely cause. Change nothing in the
  code; stop and let the owner decide on the wording of the question. Measure the exact question on the door first.
- Voice says "The airlock could not check what you said, so I did not pass it on.": the door could not check
  (model not reachable, refused or odd reply). Check the model server, then take again.
- Voice says "The language model is not reachable right now, so I can't answer that.": Gemini did not answer.
  Wait, take again.
- Never speak patient data into the microphone. Patient questions are typed on the main page.

## Cost per take

About 180 Gradium TTS credits (1 per character; the voice version of the line, pause tag included, has about 180) plus about 15 STT credits (3 per second for a 5 s question).
Balance read once via `GET https://api.gradium.ai/api/usages/credits` on 28 Nov 17:53: 11,876 of 45,000 credits.

## After V09

Only then the credit line: "Voice: Airlock, in Malika's voice, cloned with her consent · Gradium".
