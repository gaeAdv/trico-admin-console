"""Adapter di sola lettura/cancellazione per le foto R2, versione
per-ambiente della cascata delete utente (equivalente a
AITricoProtocol/backend/photo_storage.py, righe 204-230).

La dashboard non fa mai upload di foto (responsabilità esclusiva di
AITricoProtocol) — qui serve solo `delete_photos()` per la cascata di
DELETE /api/users/{id}, contro il bucket R2 dell'ambiente selezionato
(EnvironmentResources.r2_client()/r2_bucket), mai un bucket fisso.
"""
import asyncio
import logging
from typing import List, Optional

logger = logging.getLogger(__name__)


def _delete_keys_sync(client, bucket: str, keys: List[str]) -> None:
    for key in keys:
        try:
            client.delete_object(Bucket=bucket, Key=key)
        except Exception:
            logger.warning("R2 delete fallita per key=%s (oggetto orfano)", key)


async def delete_photos(env, photos: Optional[List[dict]]) -> None:
    """Elimina best-effort da R2 le foto con storage=r2, usando il client e
    il bucket dell'ambiente `env` (EnvironmentResources). Mai eccezioni:
    la cancellazione del documento Mongo non deve mai fallire per colpa
    dello storage remoto."""
    keys = [
        p["key"] for p in (photos or [])
        if isinstance(p, dict) and p.get("storage") == "r2" and p.get("key")
    ]
    if not keys:
        return
    client = env.r2_client()
    if client is None or not env.r2_bucket:
        logger.warning(
            "R2 non configurato per ambiente=%s: %d foto orfane non ripulite",
            env.name, len(keys),
        )
        return
    try:
        await asyncio.to_thread(_delete_keys_sync, client, env.r2_bucket, keys)
    except Exception:
        logger.exception("R2 delete batch fallita (env=%s, keys=%d)", env.name, len(keys))
