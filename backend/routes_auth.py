from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import admin_store
from auth import create_access_token, verify_password
from email_types import Email

router = APIRouter()


class LoginBody(BaseModel):
    email: Email
    password: str


@router.post("/auth/login")
async def login(body: LoginBody):
    admin = await admin_store.find_by_email(body.email)
    if not admin or not admin.get("is_active", True):
        raise HTTPException(status_code=401, detail="Credenziali non valide")
    if not verify_password(body.password, admin["password_hash"]):
        raise HTTPException(status_code=401, detail="Credenziali non valide")
    await admin_store.touch_last_login(admin["id"])
    token = create_access_token(admin["id"], admin["email"])
    return {
        "token": token,
        "admin": {"id": admin["id"], "email": admin["email"], "name": admin.get("name")},
    }
