"""Connessione Mongo dedicata allo store credenziali della dashboard
(collection `dashboard_admins`). Unica, non per-ambiente: l'autenticazione
della dashboard non dipende da quale ambiente dati (PROD/TEST) si sta
visualizzando — vedi environments.py per quello."""
import os

from motor.motor_asyncio import AsyncIOMotorClient

_client = AsyncIOMotorClient(os.environ["DASHBOARD_MONGO_URL"])
dashboard_db = _client.get_default_database()
