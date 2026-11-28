# Recording V09 live (the closing line)

V09 is the last spoken block of the video: Sebastian asks in his own voice (S09), Airlock answers in Malika's
cloned voice, live through the real-time interface. It must come from the real-time conversation, not from a
pre-rendered file. Several takes, keep the best.

## Setup

- `./start.sh`, then `http://127.0.0.1:8000/voice` (hold the button or the space bar to talk).
- `.env`: `GRADIUM_API_KEY`, `GEMINI_API_KEY`, `GRADIUM_VOICE_ID` (Malika's voice, cloned with her consent).
- `AIRLOCK_MODEL_URL` points at the demo model's server (tuned v2, Qwen3.5-2B). The status line on the main
  page must show Model "reachable"; otherwise the door fails closed and nothing reaches Gemini.

## The exchange (two steps, decided 28 Nov 19:35)

The demo model flags the first name in the question as personal data, so the scene shows both sides of the door.
Measured on the voice page with the demo model, typed, 28 Nov 19:35: step 1 refused 3 of 3, step 2 answered with
the closing line 3 of 3.

Step 1. Sebastian (own voice, into the microphone), with the name:

> Thanks for presenting, Malika! By the way, how are things at home?

Airlock refuses, because the door found a name in a spoken question:

> Please don't speak personal details. Type it, so the airlock can check it first.

Step 2. Sebastian again, without the name:

> Thanks for presenting! By the way, how are things at home?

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

- In step 1 the sentence "Please don't speak personal details. Type it, so the airlock can check it first." is the
  intended answer. If it also comes in step 2 (question without the name), the door found something personal in the
  recognised text (the voice page passes a question on only if the model door finds nothing personal): look at the
  recognised text on screen, speech recognition may have heard a name. The door runs at temperature 0, so the same
  text gets the same verdict. Change nothing in the code; after two refusals in a row stop, the owner decides.
- If step 1 is not refused, the name was not recognised as spoken. Take again, say the name clearly.
- Voice says "The airlock could not check what you said, so I did not pass it on.": the door could not check
  (model not reachable, refused or odd reply). Check the model server, then take again.
- Voice says "The language model is not reachable right now, so I can't answer that.": Gemini did not answer.
  Wait, take again.
- Never speak patient data into the microphone. Patient questions are typed on the main page.

## Cost per take

About 260 Gradium TTS credits (1 per character; the refusal has 77, the voice version of the closing line, pause tag included, about 180) plus about 30 STT credits (3 per second for two questions of about 5 s).
Balance read once via `GET https://api.gradium.ai/api/usages/credits` on 28 Nov 17:53: 11,876 of 45,000 credits.

## After V09

Only then the credit line: "Voice: Airlock, in Malika's voice, cloned with her consent · Gradium".
