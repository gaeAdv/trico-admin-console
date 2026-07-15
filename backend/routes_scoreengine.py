"""Lettura degli usage log ScoreEngine/TricoProtocol, scritti dal middleware
di logging in ScoreEngine/TricoProtocol/main.py nella collection
`usage_logs` del Mongo dedicato `usage_mongo_url` dell'ambiente selezionato
(vedi environments.py). Filtro/aggregazione per brand_id fin da subito
(multi-brand-ready anche con un solo brand reale oggi, "medavita")."""
from fastapi import APIRouter, Depends, Query

from auth import get_current_admin
from environments import EnvironmentResources, get_environment

router = APIRouter()


def _month_range(year: int, month: int) -> tuple[str, str]:
    """ISO start (incluso) e fine (escluso) del mese, per confronto lessicografico su timestamp stringa."""
    start = f"{year:04d}-{month:02d}-01T00:00:00"
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    end = f"{next_year:04d}-{next_month:02d}-01T00:00:00"
    return start, end


@router.get("/scoreengine/usage")
async def list_usage(
    since_ts: str | None = Query(default=None),
    brand_id: str | None = Query(default=None),
    limit: int = Query(default=200, le=2000),
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    query: dict = {}
    if since_ts:
        query["timestamp"] = {"$gte": since_ts}
    if brand_id:
        query["brand_id"] = brand_id
    cursor = env.usage_db.usage_logs.find(query, {"_id": 0}).sort("timestamp", -1).limit(limit)
    entries = [doc async for doc in cursor]
    return {"count": len(entries), "entries": entries}


@router.get("/scoreengine/usage/summary")
async def usage_summary(
    since_ts: str | None = Query(default=None),
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    """Aggregazione per brand_id + endpoint: conteggio chiamate, errori, latenza media.

    Con year+month filtra sul mese di riferimento (per estrarre le numeriche di
    billing per brand); since_ts resta disponibile per finestre libere."""
    match_stage: dict = {}
    if year and month:
        start, end = _month_range(year, month)
        match_stage["timestamp"] = {"$gte": start, "$lt": end}
    elif since_ts:
        match_stage["timestamp"] = {"$gte": since_ts}
    pipeline = [
        *([{"$match": match_stage}] if match_stage else []),
        {"$group": {
            "_id": {"brand_id": "$brand_id", "endpoint": "$endpoint"},
            "count": {"$sum": 1},
            "errors": {"$sum": {"$cond": [{"$gte": ["$status_code", 400]}, 1, 0]}},
            "rate_limited": {"$sum": {"$cond": ["$rate_limited", 1, 0]}},
            "avg_latency_ms": {"$avg": "$latency_ms"},
        }},
        {"$project": {
            "_id": 0,
            "brand_id": "$_id.brand_id",
            "endpoint": "$_id.endpoint",
            "count": 1,
            "errors": 1,
            "rate_limited": 1,
            "avg_latency_ms": {"$round": ["$avg_latency_ms", 1]},
        }},
        {"$sort": {"count": -1}},
    ]
    rows = [row async for row in env.usage_db.usage_logs.aggregate(pipeline)]
    return {"rows": rows}
