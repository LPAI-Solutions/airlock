"""Strukturiertes Logging: eine JSON-Zeile je Ereignis auf stdout."""
from __future__ import annotations

import json
import logging
import sys
import time


class JsonFormat(logging.Formatter):
    def format(self, rec: logging.LogRecord) -> str:
        daten = {
            "zeit": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(rec.created)),
            "stufe": rec.levelname,
            "quelle": rec.name,
            "text": rec.getMessage(),
        }
        daten.update(getattr(rec, "felder", {}) or {})
        if rec.exc_info:
            daten["fehler"] = self.formatException(rec.exc_info)
        return json.dumps(daten, ensure_ascii=False)


def richte_ein(stufe: str = "INFO") -> logging.Logger:
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(JsonFormat())
    wurzel = logging.getLogger()
    wurzel.handlers[:] = [h]
    wurzel.setLevel(stufe)
    # uvicorns eigenes Zugriffslog abschalten: die Middleware loggt jede Anfrage selbst.
    logging.getLogger("uvicorn.access").handlers[:] = []
    logging.getLogger("uvicorn.access").propagate = False
    return logging.getLogger("app")
