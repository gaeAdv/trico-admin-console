"""Connessione Mongo per lo store credenziali della dashboard
(collection `dashboard_admins`). Unica, non per-ambiente: l'autenticazione
della dashboard non dipende da quale ambiente dati (PROD/TEST) si sta
visualizzando — vedi environments.py per quello.

Vive nello stesso MongoDB di ScoreEngine (TricoScoreEngine_<env>, vedi
DASHBOARD_MONGO_URL), non in un cluster/DB dedicato: non giustificato
l'effort di propagare/replicare un DB per una singola collection."""
import os

from motor.motor_asyncio import AsyncIOMotorClient

_client = AsyncIOMotorClient(os.environ["DASHBOARD_MONGO_URL"])
dashboard_db = _client.get_default_database()
