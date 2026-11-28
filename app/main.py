"""Web-Rahmen: Health, Info, statische Seiten, Designkit. Keine Fachlogik.

Start: ./start.sh  (oder: python -m uvicorn app.main:app --port 8000)
Eigene Endpunkte: neues Modul unter app/, Router hier mit app.include_router(...) einhängen.
"""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .konfig import WURZEL, Konfig
from .protokoll import richte_ein
from .airlock_api import router as airlock_router

KONFIG = Konfig.aus_umgebung()
LOG = richte_ein(KONFIG.log_level)
START = time.time()

app = FastAPI(title=KONFIG.app_name, version="0.0.0",
              description="Gerüst: Health, Info, statische Seiten. API-Doku unter /docs.")


@app.middleware("http")
async def anfrage_log(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    t0 = time.perf_counter()
    try:
        antwort = await call_next(request)
    except Exception:
        LOG.exception("anfrage_fehler", extra={"felder": {"rid": rid, "pfad": request.url.path}})
        return JSONResponse({"fehler": "intern", "rid": rid}, status_code=500)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    antwort.headers["x-request-id"] = rid
    LOG.info("anfrage", extra={"felder": {"rid": rid, "methode": request.method,
             "pfad": request.url.path, "status": antwort.status_code, "ms": ms}})
    return antwort


@app.get("/health", tags=["rahmen"])
def health() -> dict:
    """Lebenszeichen für Hoster und Start-Skript."""
    return {"status": "ok", "laufzeit_s": round(time.time() - START, 1)}


@app.get("/api/info", tags=["rahmen"])
def info() -> dict:
    """Name, Log-Stufe und welche Schlüssel gesetzt sind (nur ja/nein, nie der Wert)."""
    return KONFIG.oeffentlich()


app.include_router(airlock_router)
app.include_router(__import__("app.voice", fromlist=["router"]).router)  # voice page /voice + socket /api/voice/live


@app.get("/", include_in_schema=False)
def startseite() -> FileResponse:
    return FileResponse(WURZEL / "static" / "airlock.html")


app.mount("/design", StaticFiles(directory=WURZEL / "design"), name="design")
app.mount("/static", StaticFiles(directory=WURZEL / "static"), name="static")
logging.getLogger("app").info("gestartet", extra={"felder": {"app": KONFIG.app_name}})
