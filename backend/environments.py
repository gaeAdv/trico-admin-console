"""Registry multi-ambiente (PROD/TEST): connessioni Mongo + client R2.

Configurazione con due modalità (mutuamente esclusive, la prima vince):
1. `ENVIRONMENTS_CONFIG_FILE` — path a un file JSON esterno (consigliato:
   evita di dover comprimere/escapare un JSON grande in una singola riga
   di env var, più comodo da editare/versionare separatamente — es. montato
   come volume/secret file su Railway).
2. `ENVIRONMENTS_CONFIG` — lo stesso JSON inline come stringa in una env var
   (retrocompatibile con la configurazione precedente).

Schema JSON (identico in entrambi i casi):
{
  "prod": {
    "mongo_url": "...", "db_name": "...",
    "usage_mongo_url": "...", "usage_db_name": "...",
    "r2_account_id": "...", "r2_access_key_id": "...",
    "r2_secret_access_key": "...", "r2_bucket": "..."
  },
  "test": { ... stessa struttura ... }
}

Ogni richiesta HTTP seleziona l'ambiente attivo tramite header X-Environment
(default "prod"); le route leggono le risorse da questo registry, mai da
un singolo MONGO_URL fisso.
"""
from __future__ import annotations

import json
import os
from typing import Optional

from fastapi import Header, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient

DEFAULT_ENVIRONMENT = "prod"


class EnvironmentResources:
    def __init__(self, name: str, config: dict):
        self.name = name
        self.mongo_client = AsyncIOMotorClient(config["mongo_url"])
        self.platform_db = self.mongo_client[config.get("db_name") or self.mongo_client.get_default_database().name]
        self.usage_mongo_client = AsyncIOMotorClient(config["usage_mongo_url"])
        self.usage_db = self.usage_mongo_client[
            config.get("usage_db_name") or self.usage_mongo_client.get_default_database().name
        ]
        self._r2_config = {
            "account_id": config.get("r2_account_id"),
            "access_key_id": config.get("r2_access_key_id"),
            "secret_access_key": config.get("r2_secret_access_key"),
            "bucket": config.get("r2_bucket"),
        }
        self._r2_client = None

    @property
    def r2_bucket(self) -> Optional[str]:
        return self._r2_config.get("bucket")

    def r2_client(self):
        """Client boto3 pigro, uno per ambiente (thread-safe per operazioni)."""
        if self._r2_client is not None:
            return self._r2_client
        if not self._r2_config.get("account_id"):
            return None
        import boto3

        self._r2_client = boto3.client(
            "s3",
            endpoint_url=f"https://{self._r2_config['account_id']}.r2.cloudflarestorage.com",
            aws_access_key_id=self._r2_config["access_key_id"],
            aws_secret_access_key=self._r2_config["secret_access_key"],
            region_name="auto",
        )
        return self._r2_client


_REGISTRY: dict[str, EnvironmentResources] = {}


def _read_config_source() -> tuple[str, str]:
    """Ritorna (raw_json, sorgente_descrittiva). ENVIRONMENTS_CONFIG_FILE ha
    precedenza su ENVIRONMENTS_CONFIG se entrambe sono presenti."""
    file_path = os.environ.get("ENVIRONMENTS_CONFIG_FILE")
    if file_path:
        if not os.path.isfile(file_path):
            raise RuntimeError(f"ENVIRONMENTS_CONFIG_FILE punta a un file inesistente: {file_path}")
        with open(file_path, encoding="utf-8") as f:
            return f.read(), f"file {file_path}"
    raw = os.environ.get("ENVIRONMENTS_CONFIG")
    if raw:
        return raw, "env var ENVIRONMENTS_CONFIG"
    raise RuntimeError(
        "Nessuna configurazione ambienti trovata: impostare ENVIRONMENTS_CONFIG_FILE "
        "(path a un JSON esterno) oppure ENVIRONMENTS_CONFIG (JSON inline)."
    )


def load_environments() -> dict[str, EnvironmentResources]:
    """Carica la configurazione ambienti una sola volta all'avvio dell'app."""
    global _REGISTRY
    if _REGISTRY:
        return _REGISTRY
    raw, source = _read_config_source()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Configurazione ambienti non valida ({source}): {e}") from e
    if not parsed:
        raise RuntimeError(f"Configurazione ambienti vuota ({source})")
    _REGISTRY = {name: EnvironmentResources(name, cfg) for name, cfg in parsed.items()}
    return _REGISTRY


def available_environments() -> list[str]:
    return sorted(load_environments().keys())


async def get_environment(x_environment: str = Header(default=DEFAULT_ENVIRONMENT)) -> EnvironmentResources:
    """FastAPI dependency: risolve l'ambiente richiesto dall'header X-Environment."""
    registry = load_environments()
    env_name = (x_environment or DEFAULT_ENVIRONMENT).strip().lower()
    if env_name not in registry:
        raise HTTPException(
            status_code=400,
            detail=f"Ambiente '{env_name}' non configurato. Disponibili: {sorted(registry.keys())}",
        )
    return registry[env_name]
