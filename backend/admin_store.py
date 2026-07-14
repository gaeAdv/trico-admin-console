"""CRUD credenziali admin della dashboard (collection dashboard_admins).
Nessun endpoint pubblico di registrazione: il primo admin è creato via
scripts/create_admin.py."""
from datetime import datetime, timezone
from typing import Optional

from db_dashboard import dashboard_db


async def find_by_email(email: str) -> Optional[dict]:
    return await dashboard_db.dashboard_admins.find_one({"email": email.lower().strip()})


async def find_by_id(admin_id: str) -> Optional[dict]:
    return await dashboard_db.dashboard_admins.find_one({"id": admin_id})


async def create_admin(admin_id: str, email: str, password_hash: str, name: str) -> dict:
    doc = {
        "id": admin_id,
        "email": email.lower().strip(),
        "password_hash": password_hash,
        "name": name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "is_active": True,
        "last_login_at": None,
    }
    await dashboard_db.dashboard_admins.insert_one(doc)
    return doc


async def touch_last_login(admin_id: str) -> None:
    await dashboard_db.dashboard_admins.update_one(
        {"id": admin_id},
        {"$set": {"last_login_at": datetime.now(timezone.utc).isoformat()}},
    )


async def list_admins() -> list[dict]:
    cursor = dashboard_db.dashboard_admins.find({}, {"_id": 0, "password_hash": 0}).sort("created_at", -1)
    return await cursor.to_list(1000)


async def update_admin(admin_id: str, updates: dict) -> None:
    await dashboard_db.dashboard_admins.update_one({"id": admin_id}, {"$set": updates})


async def delete_admin(admin_id: str) -> None:
    await dashboard_db.dashboard_admins.delete_one({"id": admin_id})


async def ensure_indexes() -> None:
    await dashboard_db.dashboard_admins.create_index("email", unique=True)
    await dashboard_db.dashboard_admins.create_index("id", unique=True)
