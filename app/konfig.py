"""Konfiguration nur aus Umgebungsvariablen (Vorlage: .env.beispiel).

Schlüssel werden nie geloggt; `oeffentlich()` liefert nur, OB ein Schlüssel gesetzt ist.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent

# Variablen der Partner-Proben; Namen identisch mit .env.beispiel.
SCHLUESSEL_NAMEN = (
    "GEMINI_API_KEY", "GRADIUM_API_KEY", "TAVILY_API_KEY", "DISTIL_ACCESS_TOKEN",
    "VONAGE_API_KEY", "VONAGE_API_SECRET", "AIKIDO_CLIENT_ID", "AIKIDO_CLIENT_SECRET",
    "CLICKHOUSE_HOST", "CLICKHOUSE_PASSWORD",
)


def lade_env_datei(pfad: Path) -> None:
    """Liest NAME=wert-Zeilen, führt nichts aus; gesetzte Umgebung gewinnt."""
    if not pfad.is_file():
        return
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#") or "=" not in zeile:
            continue
        name, _, wert = zeile.partition("=")
        name, wert = name.strip(), wert.strip().strip('"').strip("'")
        if name and not os.environ.get(name):
            os.environ[name] = wert


@dataclass(frozen=True)
class Konfig:
    app_name: str = "Projektname"
    log_level: str = "INFO"
    schluessel_gesetzt: dict[str, bool] = field(default_factory=dict)

    @classmethod
    def aus_umgebung(cls) -> "Konfig":
        lade_env_datei(Path(os.environ.get("ENV_DATEI", WURZEL / ".env")))
        return cls(
            app_name=os.environ.get("APP_NAME", "Projektname"),
            log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
            schluessel_gesetzt={n: bool(os.environ.get(n)) for n in SCHLUESSEL_NAMEN},
        )

    def oeffentlich(self) -> dict:
        return {"app": self.app_name, "log_level": self.log_level,
                "schluessel_gesetzt": self.schluessel_gesetzt}
