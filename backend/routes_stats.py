"""Equivalente di GET /api/admin/stats in AITricoProtocol/backend/server.py:2682-2872
(_compute_admin_stats).

NOTA (2026-07-20): il costo AI non è più stimato qui — viene calcolato dallo
ScoreEngine e persistito per singola chiamata in usage_logs.cost_usd
(vedi routes_scoreengine.py, env.usage_db). Qui ci limitiamo a sommarlo.

NOTA (2026-07-13): "Analisi AI — Stato business" (ex POST /admin/health-check)
è stata rimossa da questa dashboard su indicazione esplicita dell'utente:
è una funzionalità della dashboard UTENTE di AITricoProtocol, non
dell'amministrazione piattaforma — resta quindi in AITricoProtocol
(per ora invariata, ancora sotto /api/admin/health-check lì) e non va
duplicata/migrata qui. Vedi HANDOFF.md per lo storico della decisione
(che aveva inizialmente concluso il contrario, poi corretta).
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from auth import get_current_admin
from environments import EnvironmentResources, get_environment
from subscription import PLANS

router = APIRouter()


async def _sum_usage_cost(env: EnvironmentResources, since_iso: str | None = None) -> float:
    match_stage = {"timestamp": {"$gte": since_iso}} if since_iso else {}
    pipeline = [
        *([{"$match": match_stage}] if match_stage else []),
        {"$group": {"_id": None, "total": {"$sum": {"$ifNull": ["$cost_usd", 0]}}}},
    ]
    async for row in env.usage_db.usage_logs.aggregate(pipeline):
        return row.get("total", 0.0) or 0.0
    return 0.0


async def _compute_admin_stats(env: EnvironmentResources) -> dict:
    db = env.platform_db
    total_users = await db.users.count_documents({})
    basic_users = await db.users.count_documents({"plan": "basic", "subscription_status": {"$in": ["active", "cancelled"]}})
    pro_users = await db.users.count_documents({"plan": "pro", "subscription_status": {"$in": ["active", "cancelled"]}})
    paid_users = basic_users + pro_users
    total_analyses = await db.analyses.count_documents({})
    total_products_sold = await db.sales.count_documents({})
    mrr = basic_users * PLANS["basic"].price_eur + pro_users * PLANS["pro"].price_eur

    now = datetime.now(timezone.utc)
    days30_ago_iso = (now - timedelta(days=30)).isoformat()
    days7_ago_iso = (now - timedelta(days=7)).isoformat()

    cancelled_users_count = await db.users.count_documents({"subscription_status": "cancelled"})
    churn_rate = round((cancelled_users_count / paid_users) * 100, 1) if paid_users else 0.0

    conversion_rate = round((paid_users / total_users) * 100, 1) if total_users else 0.0
    arpu = round(mrr / paid_users, 2) if paid_users else 0.0
    avg_analyses_per_user = round(total_analyses / total_users, 2) if total_users else 0.0

    recent_active_pipeline = [
        {"$match": {"created_at": {"$gte": days7_ago_iso}}},
        {"$group": {"_id": "$user_id"}},
    ]
    recent_active_ids = set()
    async for row in db.analyses.aggregate(recent_active_pipeline):
        if row.get("_id"):
            recent_active_ids.add(row["_id"])
    inactive_users = max(total_users - len(recent_active_ids), 0)

    new_paying_pipeline = [
        {"$match": {
            "plan": {"$in": ["basic", "pro"]},
            "subscription_status": {"$in": ["active", "cancelled"]},
            "$or": [
                {"plan_activated_at": {"$gte": days30_ago_iso}},
                {"$and": [{"plan_activated_at": {"$in": [None, ""]}}, {"subscription_start": {"$gte": days30_ago_iso}}]},
            ],
        }},
        {"$group": {"_id": "$plan", "n": {"$sum": 1}}},
    ]
    mrr_growth = 0.0
    async for row in db.users.aggregate(new_paying_pipeline):
        plan = row.get("_id")
        if plan in PLANS:
            mrr_growth += row.get("n", 0) * PLANS[plan].price_eur

    followups_done = await db.analyses.count_documents({"tipo_analisi": "followup"})
    followups_pending_pipeline = [
        {"$sort": {"created_at": -1}},
        {"$group": {
            "_id": {"client_id": "$client_id", "user_id": "$user_id"},
            "last_created": {"$first": "$created_at"},
            "last_type": {"$first": {"$ifNull": ["$tipo_analisi", "standard"]}},
        }},
        {"$match": {
            "last_created": {"$lt": days30_ago_iso},
            "last_type": {"$ne": "followup"},
        }},
        {"$count": "n"},
    ]
    followups_pending = 0
    async for row in db.analyses.aggregate(followups_pending_pipeline):
        followups_pending = row.get("n", 0)

    usage_by_plan_pipeline = [
        {"$match": {"plan": {"$in": ["basic", "pro"]}}},
        {"$lookup": {
            "from": "analyses",
            "let": {"uid": "$id"},
            "pipeline": [
                {"$match": {"$expr": {"$eq": ["$user_id", "$$uid"]}}},
                {"$count": "n"},
            ],
            "as": "_a",
        }},
        {"$project": {
            "_id": 0, "plan": 1,
            "n": {"$ifNull": [{"$arrayElemAt": ["$_a.n", 0]}, 0]},
        }},
        {"$group": {
            "_id": "$plan",
            "total": {"$sum": "$n"},
            "users": {"$sum": 1},
        }},
    ]
    avg_basic_usage = 0.0
    avg_pro_usage = 0.0
    async for row in db.users.aggregate(usage_by_plan_pipeline):
        plan = row.get("_id")
        users_n = row.get("users", 0) or 1
        avg = round(row.get("total", 0) / users_n, 2)
        if plan == "basic":
            avg_basic_usage = avg
        elif plan == "pro":
            avg_pro_usage = avg

    total_ai_cost_eur = await _sum_usage_cost(env)
    monthly_ai_cost_eur = await _sum_usage_cost(env, since_iso=days30_ago_iso)
    estimated_profit_eur = round(mrr - monthly_ai_cost_eur, 2)

    return {
        "total_users": total_users,
        "paid_users": paid_users,
        "basic_users": basic_users,
        "pro_users": pro_users,
        "total_analyses": total_analyses,
        "total_products_sold": total_products_sold,
        "mrr_eur": round(mrr, 2),
        "conversion_rate": conversion_rate,
        "churn_rate": churn_rate,
        "arpu_eur": arpu,
        "avg_analyses_per_user": avg_analyses_per_user,
        "inactive_users": inactive_users,
        "mrr_growth_eur": round(mrr_growth, 2),
        "followups_done": followups_done,
        "followups_pending": followups_pending,
        "avg_basic_usage": avg_basic_usage,
        "avg_pro_usage": avg_pro_usage,
        "ai_total_cost_eur": round(total_ai_cost_eur, 4),
        "ai_monthly_cost_eur": round(monthly_ai_cost_eur, 4),
        "estimated_profit_eur": estimated_profit_eur,
    }


@router.get("/stats")
async def get_stats(
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    return await _compute_admin_stats(env)
