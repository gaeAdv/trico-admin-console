"""CRUD sulla collection dashboard_admins (gli account che possono accedere
alla dashboard stessa), esposto alla dashboard: GET/POST/PATCH/DELETE /admins.
Stesso pattern di routes_users.py ma senza switch di ambiente, dato che
dashboard_admins vive in un DB proprio, non per-ambiente (db_dashboard.py) —
condiviso con ScoreEngine (TricoScoreEngine_<env>), non un cluster a sé."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import admin_store
from auth import get_current_admin, hash_password
from email_types import Email

router = APIRouter()


class AdminCreateBody(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=128)
    name: str


class AdminUpdateBody(BaseModel):
    email: Email | None = None
    name: str | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool | None = None


@router.get("/admins")
async def list_admins(admin=Depends(get_current_admin)):
    return {"admins": await admin_store.list_admins()}


@router.get("/admins/{admin_id}")
async def get_admin(admin_id: str, admin=Depends(get_current_admin)):
    doc = await admin_store.find_by_id(admin_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Admin non trovato")
    doc.pop("_id", None)
    doc.pop("password_hash", None)
    return doc


@router.post("/admins")
async def create_admin_endpoint(body: AdminCreateBody, admin=Depends(get_current_admin)):
    if await admin_store.find_by_email(body.email):
        raise HTTPException(status_code=409, detail="Email già registrata")
    doc = await admin_store.create_admin(
        admin_id=str(uuid.uuid4()),
        email=body.email,
        password_hash=hash_password(body.password),
        name=body.name,
    )
    doc.pop("_id", None)
    doc.pop("password_hash", None)
    return doc


@router.patch("/admins/{admin_id}")
async def update_admin_endpoint(admin_id: str, body: AdminUpdateBody, admin=Depends(get_current_admin)):
    target = await admin_store.find_by_id(admin_id)
    if not target:
        raise HTTPException(status_code=404, detail="Admin non trovato")

    updates = body.model_dump(exclude={"new_password", "email"}, exclude_none=True)

    if body.email is not None:
        new_email = body.email.lower().strip()
        if new_email != target["email"]:
            if await admin_store.find_by_email(new_email):
                raise HTTPException(status_code=409, detail="Email già in uso da un altro admin")
        updates["email"] = new_email

    if body.new_password:
        updates["password_hash"] = hash_password(body.new_password)

    if not updates:
        raise HTTPException(status_code=400, detail="Nessun campo da aggiornare")

    await admin_store.update_admin(admin_id, updates)
    doc = await admin_store.find_by_id(admin_id)
    doc.pop("_id", None)
    doc.pop("password_hash", None)
    return doc


@router.delete("/admins/{admin_id}")
async def delete_admin_endpoint(admin_id: str, admin=Depends(get_current_admin)):
    if admin_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Non puoi eliminare il tuo stesso account")
    target = await admin_store.find_by_id(admin_id)
    if not target:
        raise HTTPException(status_code=404, detail="Admin non trovato")
    await admin_store.delete_admin(admin_id)
    return {"ok": True}
