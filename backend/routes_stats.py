"""Equivalente di GET /api/admin/stats in AITricoProtocol/backend/server.py:2682-2872
(_compute_admin_stats). Costanti AI cost duplicate qui (non importate
cross-repo) per mantenere i due progetti disaccoppiati — tenerle allineate
manualmente a server.py se cambiano lì.

NOTA (2026-07-13): "Analisi AI — Stato business" (ex POST /admin/health-check)
è stata rimossa da questa dashboard su indicazione esplicita dell'utente:
è una funzionalità della dashboard UTENTE di AITricoProtocol, non
dell'amministrazione piattaforma — resta quindi in AITricoProtocol
(per ora invariata, ancora sotto /api/admin/health-check lì) e non va
duplicata/migrata qui. Vedi HANDOFF.md per lo storico della decisione
(che aveva inizialmente concluso il contrario, poi corretta).
"""
import os
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from auth import get_current_admin
from environments import EnvironmentResources, get_environment
from subscription import PLANS

router = APIRouter()

AI_COST_PER_1K_INPUT_EUR = float(os.environ.get("AI_COST_PER_1K_INPUT_EUR", "0.003"))
AI_COST_PER_1K_OUTPUT_EUR = float(os.environ.get("AI_COST_PER_1K_OUTPUT_EUR", "0.015"))
AI_AVG_INPUT_TOKENS = int(os.environ.get("AI_AVG_INPUT_TOKENS", "10500"))
AI_AVG_OUTPUT_TOKENS = int(os.environ.get("AI_AVG_OUTPUT_TOKENS", "4500"))
AI_FOLLOWUP_EXTRA_INPUT_TOKENS = int(os.environ.get("AI_FOLLOWUP_EXTRA_INPUT_TOKENS", "1500"))
AI_FOLLOWUP_EXTRA_OUTPUT_TOKENS = int(os.environ.get("AI_FOLLOWUP_EXTRA_OUTPUT_TOKENS", "1500"))


def _cost_for_tokens(input_tokens: int, output_tokens: int) -> float:
    return (
        (input_tokens / 1000.0) * AI_COST_PER_1K_INPUT_EUR
        + (output_tokens / 1000.0) * AI_COST_PER_1K_OUTPUT_EUR
    )


def _ai_cost_model() -> dict:
    std_cost = _cost_for_tokens(AI_AVG_INPUT_TOKENS, AI_AVG_OUTPUT_TOKENS)
    fup_cost = _cost_for_tokens(
        AI_AVG_INPUT_TOKENS + AI_FOLLOWUP_EXTRA_INPUT_TOKENS,
        AI_AVG_OUTPUT_TOKENS + AI_FOLLOWUP_EXTRA_OUTPUT_TOKENS,
    )
    return {
        "model": "claude-sonnet-4-5-20250929",
        "cost_per_1k_input_eur": AI_COST_PER_1K_INPUT_EUR,
        "cost_per_1k_output_eur": AI_COST_PER_1K_OUTPUT_EUR,
        "avg_input_tokens": AI_AVG_INPUT_TOKENS,
        "avg_output_tokens": AI_AVG_OUTPUT_TOKENS,
        "standard_cost_eur": round(std_cost, 4),
        "followup_cost_eur": round(fup_cost, 4),
    }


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

    std_analyses = max(total_analyses - followups_done, 0)
    total_input_tokens = (
        std_analyses * AI_AVG_INPUT_TOKENS
        + followups_done * (AI_AVG_INPUT_TOKENS + AI_FOLLOWUP_EXTRA_INPUT_TOKENS)
    )
    total_output_tokens = (
        std_analyses * AI_AVG_OUTPUT_TOKENS
        + followups_done * (AI_AVG_OUTPUT_TOKENS + AI_FOLLOWUP_EXTRA_OUTPUT_TOKENS)
    )
    total_ai_cost_eur = _cost_for_tokens(total_input_tokens, total_output_tokens)
    avg_cost_per_analysis_eur = total_ai_cost_eur / total_analyses if total_analyses else 0.0
    ai_cost_per_user_eur = total_ai_cost_eur / total_users if total_users else 0.0

    last_30d_iso = (now - timedelta(days=30)).isoformat()
    analyses_last_30d = await db.analyses.count_documents({"created_at": {"$gte": last_30d_iso}})
    followups_last_30d = await db.analyses.count_documents(
        {"created_at": {"$gte": last_30d_iso}, "tipo_analisi": "followup"},
    )
    std_last_30d = max(analyses_last_30d - followups_last_30d, 0)
    monthly_ai_cost_eur = _cost_for_tokens(
        std_last_30d * AI_AVG_INPUT_TOKENS
        + followups_last_30d * (AI_AVG_INPUT_TOKENS + AI_FOLLOWUP_EXTRA_INPUT_TOKENS),
        std_last_30d * AI_AVG_OUTPUT_TOKENS
        + followups_last_30d * (AI_AVG_OUTPUT_TOKENS + AI_FOLLOWUP_EXTRA_OUTPUT_TOKENS),
    )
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
        "ai_avg_cost_per_analysis_eur": round(avg_cost_per_analysis_eur, 4),
        "ai_total_cost_eur": round(total_ai_cost_eur, 4),
        "ai_cost_per_user_eur": round(ai_cost_per_user_eur, 4),
        "ai_monthly_cost_eur": round(monthly_ai_cost_eur, 4),
        "estimated_profit_eur": estimated_profit_eur,
        "ai_cost_model": _ai_cost_model(),
    }


@router.get("/stats")
async def get_stats(
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    return await _compute_admin_stats(env)
