"""trico-admin-console backend — FastAPI app.

Dashboard di monitoraggio scorporata da AITricoProtocol: gestione
piattaforma (utenti/piani/stats/settings) + monitoraggio utilizzo API
ScoreEngine/TricoProtocol, con switch runtime PROD/TEST (vedi environments.py).
"""
import logging

from dotenv import load_dotenv

load_dotenv()  # deve girare prima degli import sotto: auth.py/db_dashboard.py leggono os.environ a import-time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import admin_store
from environments import DEFAULT_ENVIRONMENT, available_environments, load_environments
from routes_admins import router as admins_router
from routes_auth import router as auth_router
from routes_scoreengine import router as scoreengine_router
from routes_settings import router as settings_router
from routes_stats import router as stats_router
from routes_users import router as users_router
from subscription import load_plans_from_db

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Trico Admin Console API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(admins_router, prefix="/api")
app.include_router(settings_router, prefix="/api")
app.include_router(stats_router, prefix="/api")
app.include_router(scoreengine_router, prefix="/api")


@app.on_event("startup")
async def on_startup():
    registry = load_environments()
    logging.info("Ambienti configurati: %s", available_environments())
    await admin_store.ensure_indexes()

    # I prezzi/piani (`plan_configs`) sono configurazione di business, non
    # dato scoped per ambiente: si caricano una sola volta dall'ambiente di
    # default (prod) e restano validi anche quando le richieste selezionano
    # un altro ambiente via header X-Environment. Fail-fast: senza prezzi
    # validi ogni assegnazione di piano da admin sarebbe rotta.
    await load_plans_from_db(registry[DEFAULT_ENVIRONMENT].platform_db.plan_configs)


@app.get("/api/health")
async def health():
    return {"status": "ok", "environments": available_environments()}
