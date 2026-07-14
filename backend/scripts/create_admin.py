"""Provisioning one-off del primo admin dashboard.

Uso:
    cd backend && python -m scripts.create_admin admin@example.com "Nome"
(chiede la password interattivamente — mai passarla come argomento in chiaro)
"""
import asyncio
import getpass
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import admin_store  # noqa: E402
from auth import hash_password  # noqa: E402


async def main() -> None:
    if len(sys.argv) < 3:
        print("Uso: python -m scripts.create_admin <email> <nome>")
        sys.exit(1)
    email, name = sys.argv[1], sys.argv[2]

    existing = await admin_store.find_by_email(email)
    if existing:
        print(f"Admin già esistente per {email}")
        sys.exit(1)

    password = getpass.getpass("Password: ")
    password_confirm = getpass.getpass("Conferma password: ")
    if password != password_confirm:
        print("Le password non coincidono.")
        sys.exit(1)
    if len(password) < 8:
        print("Password troppo corta (minimo 8 caratteri).")
        sys.exit(1)

    await admin_store.ensure_indexes()
    admin_id = str(uuid.uuid4())
    await admin_store.create_admin(admin_id, email, hash_password(password), name)
    print(f"Admin creato: {email} (id={admin_id})")


if __name__ == "__main__":
    asyncio.run(main())
