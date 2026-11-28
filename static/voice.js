// Airlock voice page: microphone -> server (PCM 24 kHz 16-bit mono) -> streamed PCM audio back.
// The Gradium key never reaches the browser: this page only talks to our own server.
(() => {
  const RATE = 24000;
  const $ = (id) => document.getElementById(id);
  const mic = $("mic"), ask = $("ask"), typed = $("typed");
  const TOGGLE_ = new URLSearchParams(location.search).has("toggle");
  const TALK = TOGGLE_ ? "Click to talk" : "Hold to talk", LISTEN = TOGGLE_ ? "Listening… click to send" : "Listening… release to send";
  let ws, ctx, src, proc, stream, state = "idle", abort = false, playAt = 0;
  let playing = [];                              // scheduled sources of the current answer

  const log = (t) => { $("log").textContent = (new Date().toLocaleTimeString() + "  " + t + "\n" + $("log").textContent).slice(0, 4000); };
  const ROUTE = { agent: "no personal details: answered from the project knowledge",
                  personendaten: "personal details detected: nothing passed on",
                  ungeprueft: "could not be checked: nothing passed on", leer: "nothing recognised" };

  function audioCtx() {
    if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: RATE });
    if (ctx.state === "suspended") ctx.resume();
    return ctx;
  }

  // Playback buffer (28 Nov, owner heard hitches live that the recorded stream did not have): chunks are collected
  // into pieces of at least PIECE_S and playback starts LEAD_S ahead, so a late chunk, an odd byte count or a
  // chunk boundary in the middle of a word can no longer be heard.
  const LEAD_S = 0.3, PIECE_S = 0.25;
  let pend = [], pendLen = 0, flushT = null;

  function schedule(bytes) {                    // even number of bytes -> one scheduled AudioBuffer
    const c = audioCtx(), pcm = new Int16Array(bytes.buffer, bytes.byteOffset, bytes.byteLength >> 1);
    const f = new Float32Array(pcm.length);
    for (let i = 0; i < pcm.length; i++) f[i] = pcm[i] / 32768;
    const b = c.createBuffer(1, f.length, RATE); b.copyToChannel(f, 0);
    const s = c.createBufferSource(); s.buffer = b; s.connect(c.destination);
    s.onended = () => { playing = playing.filter((x) => x !== s); };
    if (playAt < c.currentTime + 0.02) playAt = c.currentTime + LEAD_S;      // fresh start or ran dry: build the lead again
    s.start(playAt); playAt += b.duration;
    playing.push(s);
  }

  function flush(all) {
    clearTimeout(flushT); flushT = null;
    if (!pendLen || (!all && pendLen < RATE * 2 * PIECE_S)) return;
    const joined = new Uint8Array(pendLen); let o = 0;
    for (const p of pend) { joined.set(p, o); o += p.length; }
    const even = pendLen - (pendLen % 2);
    pend = even < pendLen ? [joined.slice(even)] : []; pendLen = pendLen - even;   // odd byte waits for the next chunk
    if (even) schedule(joined.slice(0, even));
  }

  function play(buf) {                          // PCM chunk from the server -> buffer -> scheduled pieces
    const u = new Uint8Array(buf); pend.push(u); pendLen += u.length;
    flush(false);
    clearTimeout(flushT); flushT = setTimeout(() => flush(true), 400);          // tail, if audio_end got lost
  }

  function stopPlayback() {                     // a new question silences the old answer (no two voices at once)
    playing.forEach((s) => { try { s.stop(); } catch (e) {} });
    playing = []; playAt = 0; pend = []; pendLen = 0; clearTimeout(flushT); flushT = null;
  }

  function connect() {
    ws = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/api/voice/live");
    ws.binaryType = "arraybuffer";
    ws.onopen = () => { mic.disabled = false; ask.disabled = false; $("state").textContent = "ready"; };
    ws.onclose = () => { mic.disabled = true; ask.disabled = true; $("state").textContent = "disconnected, retrying…";
                   if (state === "pending") abort = true; else { state = "idle"; release(); }
                   setTimeout(connect, 1500); };
    ws.onmessage = (ev) => {
      if (typeof ev.data !== "string") { play(ev.data); return; }
      const m = JSON.parse(ev.data);
      if (m.type === "ready") $("note").textContent = m.note;
      else if (m.type === "heard_part") $("heard").textContent += ($("heard").textContent ? " " : "") + m.text;
      else if (m.type === "heard") { $("heard").textContent = m.text || "(nothing)"; $("say").textContent = ""; }
      else if (m.type === "door") {
        $("door").innerHTML = `<span class="route-${m.route}">${ROUTE[m.route] || m.route}</span>`;
        const l = m.last || {};
        $("last").textContent = !l.vorhanden ? "no typed question yet" :
          `${l.entscheidung} · ${l.zurueckgehalten} held back · ` +
          (Object.entries(l.arten || {}).map(([k, n]) => `${n}× ${k}`).join(", ") || "none") +
          ` · released: ${l.freigegeben ? "yes" : "no"}`;
      }
      else if (m.type === "audio_end") flush(true);
      else if (m.type === "say") $("say").textContent += ($("say").textContent ? " " : "") + m.text;
      else if (m.type === "timing") $("timing").textContent =
        `first sound ${m.first_audio_ms ?? "–"} ms after you stopped · door ${m.door_ms} ms · ${m.tts_chars} characters spoken`;
      else if (m.type === "error") log(`error (${m.where}): ${m.text}`);
      else if (m.type === "mic_off") {             // server cut the recording (time limit): microphone off now
        if (state === "pending") abort = true; else { state = "idle"; release(); }
        log(`microphone off (${m.reason}${m.max_s ? ", " + m.max_s + " s limit" : ""}): nothing was passed on`);
      }
    };
  }

  // Microphone state: idle -> pending (waiting for getUserMedia / permission) -> recording -> idle.
  // Releasing during pending aborts: the stream that arrives later is stopped at once and nothing is sent.
  function micShown(on) { $("micstate").textContent = on ? "mic on" : "mic off"; $("micstate").classList.toggle("on", on); }

  function release() {                          // end every track and disconnect the processor, always safe
    if (proc) { proc.onaudioprocess = null; try { proc.disconnect(); } catch (e) {} }
    if (src) { try { src.disconnect(); } catch (e) {} }
    if (stream) stream.getTracks().forEach((t) => t.stop());
    proc = src = stream = null;
    mic.classList.remove("rec"); mic.textContent = TALK; micShown(false);
  }

  async function start() {
    if (state !== "idle" || !ws || ws.readyState !== 1) return;   // second start while pending/recording: refused
    state = "pending"; abort = false;
    stopPlayback();
    const c = audioCtx();
    let s;
    // No echo cancellation / noise suppression: they put the sound device into a call mode, and leaving that mode
    // when the microphone closes caused a hitch at a fixed time in the answer (owner, 28 Nov 21:35). Push-to-talk
    // stops playback while recording, so there is no echo to cancel.
    try { s = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } }); }
    catch (e) { state = "idle"; log("microphone refused: " + e.name); return; }
    if (abort || state !== "pending" || !ws || ws.readyState !== 1) {   // released before the device opened
      s.getTracks().forEach((t) => t.stop()); state = "idle"; abort = false; micShown(false); return;
    }
    stream = s; state = "recording"; micShown(true);
    mic.classList.add("rec"); mic.textContent = LISTEN;
    $("heard").textContent = ""; $("say").textContent = ""; $("timing").textContent = "";
    ws.send(JSON.stringify({ type: "start" }));
    src = c.createMediaStreamSource(stream);
    proc = c.createScriptProcessor(2048, 1, 1);      // context runs at 24 kHz, so samples are already 24 kHz
    proc.onaudioprocess = (e) => {
      if (state !== "recording" || !ws || ws.readyState !== 1) return;
      const f = e.inputBuffer.getChannelData(0), out = new Int16Array(f.length);
      for (let i = 0; i < f.length; i++) out[i] = Math.max(-1, Math.min(1, f[i])) * 32767;
      ws.send(out.buffer);
    };
    src.connect(proc); proc.connect(c.destination);
  }

  function stop() {
    if (state === "pending") { abort = true; return; }
    if (state !== "recording") return;
    state = "idle"; release();
    if (ws && ws.readyState === 1) ws.send(JSON.stringify({ type: "stop" }));
  }

  // ?toggle in the address: one click (or one press of the space bar) starts, the next one stops. Default: hold.
  const TOGGLE = TOGGLE_;
  const flip = () => { if (state === "idle") start(); else stop(); };
  if (TOGGLE) {
    mic.textContent = "Click to talk";
    mic.addEventListener("click", (e) => { e.preventDefault(); flip(); });
    document.addEventListener("keydown", (e) => { if (e.code === "Space" && e.target !== typed && !e.repeat) { e.preventDefault(); flip(); } });
  } else {
    mic.addEventListener("pointerdown", (e) => { e.preventDefault(); start(); });
    ["pointerup", "pointerleave", "pointercancel"].forEach((n) => mic.addEventListener(n, stop));
    document.addEventListener("keydown", (e) => { if (e.code === "Space" && e.target !== typed && !e.repeat) { e.preventDefault(); start(); } });
    document.addEventListener("keyup", (e) => { if (e.code === "Space" && e.target !== typed) { e.preventDefault(); stop(); } });
  }
  ask.addEventListener("click", () => {
    if (!typed.value.trim()) return;
    audioCtx(); stopPlayback(); $("say").textContent = ""; $("timing").textContent = "";
    ws.send(JSON.stringify({ type: "ask", text: typed.value })); typed.value = "";
  });
  typed.addEventListener("keydown", (e) => { if (e.key === "Enter") ask.click(); });
  connect();
})();
