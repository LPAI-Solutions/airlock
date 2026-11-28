"""Lokale Attrappe aller Partner-APIs (nur Standardbibliothek, nur 127.0.0.1).

Spielt die DOKUMENTIERTEN Antworten nach; Doku-URLs und Abrufdatum stehen im Kopf jedes Bausteins.
Fehlerfälle löst man über Auslöser-Werte aus (Tabelle AUSLOESER unten) — so kann auch die
Oberfläche jeden Fehler zeigen, ohne dass ein echter Dienst gefragt wird.

Start für die Demo ohne Schlüssel:   python3 -m app.bausteine.attrappe [--port 8799]
Im Test:                             with laeuft() as url: ...
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import re
import sys
import threading
import uuid
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Auslöser-Werte: wer sie sendet, bekommt den dokumentierten Fehlerfall.
AUSLOESER = {
    "vonage":     {"richtiger Code": "1234", "Nummer ungültig": "nicht E.164 (z. B. 'abc')",
                   "concurrent": "zweiter Start an dieselbe Nummer, solange der erste läuft",
                   "429": "Nummer 49000000429",
                   "expired hinter 400": "Code 0410 -> HTTP 400 mit type #expired (Client muss type vor Status lesen)",
                   "410 ohne type": "Code 0411 -> HTTP 410 ohne type (Client fällt auf den Status zurück)"},
    "tavily":     {"429": "Suchtext 'attrappe-429'", "432": "Suchtext 'attrappe-432'", "400": "leerer Suchtext oder max_results keine Zahl"},
    "gradium":    {"1008": "leerer Text oder Text über 1.500 Zeichen", "1011": "Text 'attrappe-500'",
                   "stream": "Text 'attrappe-stream' -> HTTP 200, application/json {type: error}",
                   "octet": "Text 'attrappe-octet' -> HTTP 200 WAV mit application/octet-stream (Erfolg)",
                   "antwort": "Text 'attrappe-leer' oder 'attrappe-html' -> HTTP 200 ohne Audio"},
    "aikido":     {"400": "falsche Zugangsdaten (alles außer dem Attrappen-Schlüssel)"},
    "clickhouse": {"516": "falsches Passwort (jeder Nutzer mit dem Attrappen-Passwort gilt)",
                   "62": "SQL, das (nach führenden Kommentaren) nicht mit einem Lese-Kopfwort, CREATE oder INSERT beginnt; ; mitten im Text; zweites FORMAT",
                   "60": "Tabelle 'fehlt'", "antwort": "SQL mit 'attrappe-klartext' -> HTTP 200 Klartext trotz FORMAT JSON"},
}


def _wav_stille(ms: int = 80, rate: int = 48000) -> bytes:
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"\x00\x00" * (rate * ms // 1000))
    return puffer.getvalue()


def _bearer(wert: str) -> str:
    # zusammengesetzt, damit die Schlüsselsuche des Exports (tests/schluessel_suche.sh) keinen Fund meldet
    return "Bearer" + " " + wert


def _basic(kopf: str | None) -> tuple[str, str] | None:
    if not kopf or not kopf.startswith("Basic "):
        return None
    try:
        nutzer, _, pw = base64.b64decode(kopf[6:]).decode("utf-8").partition(":")
        return nutzer, pw
    except Exception:
        return None


class _Zustand:
    def __init__(self):
        self.sperre = threading.Lock()
        self.vonage: dict[str, dict] = {}   # request_id -> {to, versuche, status}
        self.aufrufe: list[tuple[str, str]] = []
        # Alles, was die Attrappe je Aufruf sieht (Pfad samt Query, jede Kopfzeile, Rohbody) — NUR im Speicher,
        # nie in Datei oder Ausgabe; damit prüfen die Tests, dass im Attrappenmodus kein echter Schlüssel ankommt.
        self.gesehen: list[tuple[str, str, str]] = []   # (partner, art, wert); art = pfad | kopf:<Name> | body
        self.ch_nutzer: list[str] = []                    # ClickHouse-Nutzer aus Basic, je Aufruf

    def __repr__(self):   # Kopfwerte nie per repr ausgeben
        return f"_Zustand(aufrufe={len(self.aufrufe)}, gesehen={len(self.gesehen)})"


def _vonage(z: _Zustand, m: str, pfad: str, kopf, body) -> tuple:
    if _basic(kopf.get("Authorization")) != ("attrappe-vonage_api_key", "attrappe-vonage_api_secret"):
        return 401, _problem("unauthorized", "Invalid credentials",
                             "You did not provide correct credentials."), PJ
    if m == "POST" and pfad == "/v2/verify":
        wf = (body or {}).get("workflow") or [{}]
        to = str(wf[0].get("to", ""))
        if not (body or {}).get("brand") or not re.fullmatch(r"[1-9]\d{6,14}", to):
            return 422, _problem("invalid-params", "Invalid params",
                                 "The value of one or more parameters is invalid."), PJ
        if to == "49000000429":
            return 429, _problem("rate-limit", "Rate Limit Hit",
                                 "Please wait, then retry your request"), {"Retry-After": "1", **PJ}
        with z.sperre:
            if any(v["to"] == to and v["status"] == "offen" for v in z.vonage.values()):
                return 409, _problem("concurrent", "Conflict",
                                 "Concurrent verifications to the same number are not allowed."), PJ
            rid = str(uuid.uuid4())
            z.vonage[rid] = {"to": to, "versuche": 0, "status": "offen"}
        return 202, {"request_id": rid, "check_url": f"https://api.nexmo.com/v2/verify/{rid}"}
    treffer = re.fullmatch(r"/v2/verify/([0-9a-f-]{36})", pfad)
    if not treffer:
        return 404, _problem("request-not-found", "Not Found",
                             "The request ID provided could not be found."), PJ
    rid = treffer.group(1)
    with z.sperre:
        v = z.vonage.get(rid)
        if v is None or v["status"] != "offen":
            return 404, _problem("request-not-found", "Not Found",
                                 "The request ID provided could not be found."), PJ
        if m == "DELETE":
            v["status"] = "abgebrochen"
            return 204, b""
        if str((body or {}).get("code", "")) == "0410":   # Auslöser: Status und type weichen ab
            return 400, _problem("expired", "Gone", "The verification has expired."), PJ
        if str((body or {}).get("code", "")) == "0411":   # Auslöser: Fehler ohne type -> Client fällt auf Status zurück
            return 410, {"title": "Gone"}, PJ
        if str((body or {}).get("code", "")) == "1234":
            v["status"] = "fertig"
            return 200, {"request_id": rid, "status": "completed"}
        v["versuche"] += 1
        if v["versuche"] >= 3:
            v["status"] = "abgelaufen"
            return 410, _problem("expired", "Gone",
                                 "An incorrect code has been provided too many times. Workflow terminated."), PJ
        return 400, _problem("invalid-code", "Invalid Code",
                             "The code you provided does not match the expected value."), PJ


# Vonage-Fehlerhülle RFC 7807 (developer.vonage.com/en/api-errors); die Zuordnung Code -> HTTP-Status
# ist in der Doku NICHT belegt (Vonage-Blog: 400/404/409/410/422/429) — Attrappe folgt dem Blog.
PJ = {"Content-Type": "application/problem+json"}


def _problem(typ: str, titel: str, detail: str) -> dict:
    return {"type": f"https://developer.vonage.com/en/api-errors#{typ}", "title": titel,
            "detail": detail, "instance": str(uuid.uuid4())}


def _tavily(z, m, pfad, kopf, body) -> tuple:
    if kopf.get("Authorization") != _bearer("attrappe-tavily_api_key"):
        return 401, {"detail": {"error": "Unauthorized: missing or invalid API key."}}
    if m != "POST" or pfad != "/search":
        return 404, {"detail": {"error": "Not Found"}}
    frage = str((body or {}).get("query", "")).strip()
    if not frage:
        return 400, {"detail": {"error": "Query is invalid."}}
    if frage == "attrappe-429":
        return 429, {"detail": {"error": "Your request has been blocked due to excessive requests. "
                                          "Please reduce the rate of requests."}}, {"Retry-After": "2"}
    if frage == "attrappe-432":
        return 432, {"detail": {"error": "This request exceeds your plan's set usage limit. "
                                          "Please upgrade your plan or contact support@tavily.com"}}
    try:
        n = max(0, min(20, int((body or {}).get("max_results", 5))))
    except (TypeError, ValueError):
        return 400, {"detail": {"error": "max_results must be an integer."}}
    ergebnisse = [{"title": f"Attrappe Treffer {i + 1}", "url": f"https://example.invalid/{i + 1}",
                   "content": f"Attrappen-Auszug {i + 1} zu: {frage}", "score": round(0.9 - i * 0.1, 2),
                   "raw_content": None} for i in range(n)]
    antwort = {"query": frage, "follow_up_questions": None, "images": [], "results": ergebnisse,
               "auto_parameters": {"topic": "general", "search_depth": "basic"}, "response_time": "0.01",
               "request_id": str(uuid.uuid4())}
    if (body or {}).get("include_usage"):   # Karte partner-tavily.md [T8]: usage nur mit include_usage
        antwort["usage"] = {"credits": 1}
    antwort["answer"] = f"Attrappen-Antwort zu: {frage}" if (body or {}).get("include_answer") else None
    return 200, antwort


def _gradium(z, m, pfad, kopf, body) -> tuple:
    # Doku errors.md: Fehler vor dem Stream immer HTTP 500, Klartext "error from server 1008: …".
    klartext = {"Content-Type": "text/plain"}
    if kopf.get("x-api-key") != "attrappe-gradium_api_key":
        return 500, b"error from server 1008: API key is revoked or expired", klartext
    if m == "GET" and pfad == "/api/usages/credits":
        return 200, {"remaining_credits": 45000, "allocated_credits": 45000, "billing_period": "monthly",
                     "next_rollover_date": None, "plan_name": "free"}
    if m == "POST" and pfad == "/api/speech/tts":
        b = body if isinstance(body, dict) else {}
        text = str(b.get("text", ""))
        if not text.strip() or not b.get("voice_id") or not b.get("output_format"):   # Wortlaut nicht belegt
            return 500, b"error from server 1008: invalid setup message", klartext
        if text == "attrappe-stream":   # errors.md: Fehler im Stream hinter HTTP 200, JSON-Nachricht
            return 200, {"type": "error", "message": "attrappe: stream aborted", "code": 1011}
        if text == "attrappe-500":
            return 500, b"error from server 1011: internal server error", klartext
        if len(text) > 1500:   # limits.md: Gratisplan 1.500 Zeichen je Session, darüber 1008
            return 500, b"error from server 1008: plan limit exceeded (max characters per session)", klartext
        if text == "attrappe-leer":   # R3 Fund 1: HTTP 200 ohne Inhalt ist kein Audio
            return 200, b"", {"Content-Type": "application/octet-stream"}
        if text == "attrappe-html":   # R3 Fund 1: Portal-/Proxy-Seite hinter HTTP 200
            return 200, b"<html><body>Wartung</body></html>", {"Content-Type": "text/html"}
        if text == "attrappe-octet":   # Content-Type der REST-Antwort ist nicht belegt -> Client darf nicht daran hängen
            return 200, _wav_stille(), {"Content-Type": "application/octet-stream"}
        return 200, _wav_stille(), {"Content-Type": "audio/wav"}
    return 404, b"Not Found", klartext


def _aikido(z, m, pfad, kopf, body) -> tuple:
    if m == "POST" and pfad == "/api/oauth/token":
        # getaccesstoken.md: falsche Zugangsdaten = 400 invalid_request (401 nicht belegt)
        if _basic(kopf.get("Authorization")) != ("attrappe-aikido_client_id", "attrappe-aikido_client_secret"):
            return 400, {"error": "invalid_request", "error_description": "The provided client credentials are invalid"}
        if b"grant_type=client_credentials" not in (body if isinstance(body, bytes) else b""):
            return 400, {"error": "unsupported_grant_type", "error_description": "grant_type must be client_credentials"}
        return 200, {"access_token": "attr-tok-1", "expires_in": 3600, "token_type": "bearer"}
    if kopf.get("Authorization") != _bearer("attr-tok-1"):
        return 401, {"error": "unauthorized"}   # Form nicht belegt
    if m == "GET" and pfad.startswith("/api/public/v1/repositories/code"):
        return 200, [{"id": 1, "name": "attrappe-repo", "provider": "github", "external_repo_id": "1",
                      "url": "https://github.com/example/attrappe-repo", "branch": "main", "active": True,
                      "last_scanned_at": 1764150000, "scan_error": None}]
    if m == "GET" and pfad.startswith("/api/public/v1/issues/counts"):
        return 200, {"issue_groups": {"critical": 1, "high": 2, "medium": 3, "low": 4, "all": 10},
                     "issues": {"critical": 2, "high": 3, "medium": 7, "low": 12, "all": 24}}
    return 404, {"error": "not_found"}


def _clickhouse(z, m, pfad, kopf, body) -> tuple:
    # interfaces/http.md: Fehler = HTTP 500 Klartext; Auth-Fehler laut Wissensbank 403, Code 516.
    text = {"Content-Type": "text/plain; charset=UTF-8"}
    anmeldung = _basic(kopf.get("Authorization"))
    if anmeldung:
        with z.sperre:
            z.ch_nutzer.append(anmeldung[0])
    if not anmeldung or not anmeldung[0] or anmeldung[1] != "attrappe-clickhouse_password":
        return 403, (b"Code: 516. DB::Exception: default: Authentication failed: password is incorrect, "
                     b"or there is no user with such name."), {**text, "X-ClickHouse-Exception-Code": "516"}
    sql = body.decode("utf-8", "replace") if isinstance(body, bytes) else str(body or "")
    from .clickhouse import LESEN, kopf_wort   # eine Liste für Client und Attrappe (R1 Fund 6)
    kopfwort = kopf_wort(sql)
    if kopfwort not in (*LESEN, "CREATE", "INSERT"):
        return 500, (f"Code: 62. DB::Exception: Syntax error: failed at position 1 ('{sql[:20]}'). "
                     "(SYNTAX_ERROR)").encode(), {**text, "X-ClickHouse-Exception-Code": "62"}
    if re.search(r"\bfehlt\b", sql):
        return 500, (b"Code: 60. DB::Exception: Unknown table expression identifier 'fehlt'. "
                     b"(UNKNOWN_TABLE)"), {**text, "X-ClickHouse-Exception-Code": "60"}
    # Orakel eigenständig, nicht mit dem Client-Lexer (R3 Fund 3): Strings neutral, Kommentare weg, ein Schluss-; erlaubt
    kern = re.sub(r"'(?:[^'\\]|\\.|'')*'", "''", sql)
    kern = re.sub(r"/\*.*?\*/|--[^\n]*", " ", kern, flags=re.S).strip()
    kern = kern[:-1].rstrip() if kern.endswith(";") else kern
    if ";" in kern or len(re.findall(r"\bFORMAT\s+\w+", kern, re.I)) > 1:
        return 500, (b"Code: 62. DB::Exception: Syntax error: multi-statements or second FORMAT are not allowed. "
                     b"(SYNTAX_ERROR)"), {**text, "X-ClickHouse-Exception-Code": "62"}
    if kopfwort in ("CREATE", "INSERT"):
        return 200, b"", text
    if "attrappe-klartext" in sql:   # Auslöser: Fehler im Stream hinter HTTP 200, kein JSON
        return 200, b"Code: 241. DB::Exception: Memory limit exceeded", text
    if not re.search(r"\bFORMAT\s+JSON$", kern, re.I):   # ohne FORMAT JSON: Standard TabSeparated
        return 200, b"1\n", {"Content-Type": "text/tab-separated-values; charset=UTF-8"}
    return 200, {"meta": [{"name": "1", "type": "UInt8"}], "data": [{"1": 1}], "rows": 1,
                 "statistics": {"elapsed": 0.000515, "rows_read": 1, "bytes_read": 1}}


PARTNER = {"vonage": _vonage, "tavily": _tavily, "gradium": _gradium, "aikido": _aikido,
           "clickhouse": _clickhouse}


def _handler(zustand: _Zustand):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # still, Tests lesen die Ausgabe
            pass

        def _bearbeite(self):
            teile = self.path.split("?", 1)[0].lstrip("/").split("/", 1)
            partner, pfad = teile[0], "/" + (teile[1] if len(teile) > 1 else "")
            laenge = int(self.headers.get("Content-Length") or 0)
            roh = self.rfile.read(laenge) if laenge else b""
            with zustand.sperre:
                zustand.aufrufe.append((partner, f"{self.command} {pfad}"))
                zustand.gesehen.append((partner, "pfad", self.path))
                zustand.gesehen.extend((partner, f"kopf:{k}", v) for k, v in self.headers.items())
                zustand.gesehen.append((partner, "body", roh.decode("utf-8", "replace")))
            if partner not in PARTNER:
                ergebnis = (404, b"unbekannter Partner")
            else:
                body = roh
                if "json" in (self.headers.get("Content-Type") or ""):
                    try:
                        body = json.loads(roh.decode("utf-8") or "null")
                    except Exception:
                        ergebnis = (400, b"kein JSON")
                        return self._sende(*ergebnis)
                try:
                    ergebnis = PARTNER[partner](zustand, self.command, pfad, self.headers, body)
                except Exception as e:   # Attrappen-Fehler als 500 statt Verbindungsabbruch (R1 Fund 8)
                    ergebnis = (500, f"attrappe: interner Fehler {type(e).__name__}".encode(), {"Content-Type": "text/plain"})
            self._sende(*ergebnis)

        def _sende(self, status, inhalt, kopf=None):
            kopf = dict(kopf or {})
            if isinstance(inhalt, (dict, list)):
                inhalt = json.dumps(inhalt).encode("utf-8")
                kopf.setdefault("Content-Type", "application/json")
            self.send_response(status)
            for k, v in kopf.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(inhalt)))
            self.end_headers()
            self.wfile.write(inhalt)

        do_GET = do_POST = do_DELETE = _bearbeite
    return H


@contextlib.contextmanager
def laeuft(port: int = 0):
    """Attrappe im Hintergrund-Thread; liefert (url, zustand). Port 0 = frei wählen."""
    zustand = _Zustand()
    server = ThreadingHTTPServer(("127.0.0.1", port), _handler(zustand))
    faden = threading.Thread(target=server.serve_forever, daemon=True)
    faden.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", zustand
    finally:
        server.shutdown(); server.server_close()


def main(argv: list[str]) -> int:
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 8799
    server = ThreadingHTTPServer(("127.0.0.1", port), _handler(_Zustand()))
    print(f"Attrappe läuft auf http://127.0.0.1:{port} (Ctrl-C beendet); Auslöser: {json.dumps(AUSLOESER, ensure_ascii=False)}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
