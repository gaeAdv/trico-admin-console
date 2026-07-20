"""Equivalente di GET/PATCH /api/admin/settings in AITricoProtocol/backend/server.py:2585-2679.

Il documento `system_settings/global` resta condiviso con AITricoProtocol
(letto anche a runtime da server.py per il toggle cache osservazioni AI) —
qui si scrive sullo stesso documento nel Mongo piattaforma dell'ambiente
selezionato, senza duplicazione dati.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from auth import get_current_admin
from environments import EnvironmentResources, get_environment

router = APIRouter()

_SYSTEM_SETTINGS_DEFAULTS = {
    "observations_cache_enabled": True,
    "guida_consulenza_enabled": False,
}


class SettingsPatch(BaseModel):
    observations_cache_enabled: bool | None = None
    guida_consulenza_enabled: bool | None = None


async def _get_settings(env: EnvironmentResources) -> dict:
    doc = await env.platform_db.system_settings.find_one({"_id": "global"}) or {}
    return {**_SYSTEM_SETTINGS_DEFAULTS, **{k: v for k, v in doc.items() if k != "_id"}}


@router.get("/settings")
async def get_settings(
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    return await _get_settings(env)


@router.patch("/settings")
async def patch_settings(
    body: SettingsPatch,
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    updates = body.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Nessuna impostazione da aggiornare.")
    await env.platform_db.system_settings.update_one(
        {"_id": "global"}, {"$set": updates}, upsert=True,
    )
    return await _get_settings(env)
