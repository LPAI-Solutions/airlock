"""Stand-in marker model for real voice runs on a machine without the MLX model (probes only, never the demo).

Usage: .venv/bin/python -m proben.voice_probe_detektor [port]      (default 8309, binds 127.0.0.1 only)
Then start the voice server with AIRLOCK_MODEL_URL=http://127.0.0.1:<port>.

It answers like the OpenAI-compatible model server, but it knows only an allow list of fixed, invented probe
questions: those get {"entscheidung": "frei", "merkmale": []}. Every other text gets an unusable answer, so the
door keeps it inside (route "ungeprueft", nothing goes to Gemini). It can open the door for nothing else.
"""
from __future__ import annotations

import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ERLAUBT = {
    "thanks for presenting malika by the way how are things at home",
    "what is airlock",
}


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s.lower()).split())


def antwort(text: str) -> str:
    if not text.isascii() or norm(text) not in ERLAUBT:   # norm() would drop non-Latin names
        return "not on the probe allow list"
    return json.dumps({"entscheidung": "frei", "merkmale": []})


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):          # no request text in any log
        pass

    def _json(self, obj: dict):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/v1/models":
            self._json({"data": [{"id": "probe-allow-list"}]})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
            text = next(m["content"] for m in reversed(body["messages"]) if m.get("role") == "user")
        except Exception:
            text = ""
        self._json({"choices": [{"message": {"content": antwort(text)}}]})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8309
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
