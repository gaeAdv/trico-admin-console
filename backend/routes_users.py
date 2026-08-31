"""Equivalente di GET /api/admin/users, POST /api/admin/set-plan,
POST /api/admin/add-analyses, DELETE /api/admin/users/{id} in
AITricoProtocol/backend/server.py:2938-3041, più le nuove GET/POST/PATCH
per creare ed editare un utente su TUTTI i campi del documento (schema
completo verificato contro AITricoProtocol/backend/server.py e subscription.py,
inclusi branding e placeholder Stripe/PayPal mai valorizzati nei flussi
correnti di AITricoProtocol ma presenti nello schema).

Query dirette sul MongoDB piattaforma dell'ambiente selezionato
(EnvironmentResources.platform_db) — nessun proxy verso AITricoProtocol.
"""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import brands
import photo_storage
from auth import get_current_admin, hash_password
from email_types import Email
from environments import EnvironmentResources, get_environment
from subscription import (
    BILLING_MONTHLY,
    BILLING_YEARLY,
    EVENT_ACTIVATION,
    EVENT_CANCELLATION,
    EVENT_DOWNGRADE,
    EVENT_RENEWAL,
    EVENT_UPGRADE,
    PLAN_BASIC,
    PLAN_FREE,
    PLAN_PRO,
    SOURCE_ADMIN_MANUAL,
    STATUS_ACTIVE,
    STATUS_CANCELLED,
    STATUS_EXPIRED,
    STATUS_NONE,
    build_activation_update,
    build_transaction_event,
    initial_subscription_fields,
    plan_rank,
)

router = APIRouter()

_VALID_PLANS = {PLAN_FREE, PLAN_BASIC, PLAN_PRO}
_VALID_STATUSES = {STATUS_NONE, STATUS_ACTIVE, STATUS_CANCELLED, STATUS_EXPIRED}
_VALID_BILLING = {BILLING_MONTHLY, BILLING_YEARLY}


def _event_type_for_plan_change(previous_plan: str, new_plan: str) -> str | None:
    """None significa "nessun evento da generare" (nessun cambio di piano
    rilevante, es. free→free)."""
    if previous_plan == new_plan:
        return EVENT_RENEWAL if new_plan != PLAN_FREE else None
    if new_plan == PLAN_FREE:
        return EVENT_CANCELLATION
    if previous_plan == PLAN_FREE:
        return EVENT_ACTIVATION
    return EVENT_UPGRADE if plan_rank(new_plan) > plan_rank(previous_plan) else EVENT_DOWNGRADE


class SetPlanBody(BaseModel):
    user_id: str
    plan: str  # free | basic | pro
    billing_cycle: str = "monthly"


class AddAnalysesBody(BaseModel):
    user_id: str
    count: int = 10


class BrandContactsBody(BaseModel):
    phone: str = ""
    email: str = ""
    address: str = ""
    instagram: str = ""


class UserFieldsBody(BaseModel):
    """Campi opzionali condivisi tra create e edit — copertura 1:1 con lo
    schema completo del documento `users` (vedi tabella in HANDOFF.md)."""
    name: str | None = None
    salon_name: str | None = None
    plan: str | None = None
    subscription_status: str | None = None
    billing_cycle: str | None = None
    analyses_used_total: int | None = None
    analyses_used_current_period: int | None = None
    period_start: str | None = None
    period_end: str | None = None
    subscription_start: str | None = None
    subscription_end: str | None = None
    plan_activated_at: str | None = None
    paypal_subscription_id: str | None = None
    stripe_subscription_id: str | None = None
    stripe_price_id: str | None = None
    cancelled_at: str | None = None
    brand_logo_base64: str | None = None
    brand_contacts: BrandContactsBody | None = None
    brand_id: str | None = None

    def validate_enums(self) -> None:
        if self.plan is not None and self.plan not in _VALID_PLANS:
            raise HTTPException(status_code=400, detail=f"plan non valido: {self.plan}")
        if self.subscription_status is not None and self.subscription_status not in _VALID_STATUSES:
            raise HTTPException(status_code=400, detail=f"subscription_status non valido: {self.subscription_status}")
        if self.billing_cycle is not None and self.billing_cycle not in _VALID_BILLING:
            raise HTTPException(status_code=400, detail=f"billing_cycle non valido: {self.billing_cycle}")
        if self.brand_id is not None and not brands.is_valid_brand(self.brand_id):
            raise HTTPException(status_code=400, detail=f"brand_id non valido: {self.brand_id}")


class UserCreateBody(UserFieldsBody):
    email: Email
    password: str = Field(min_length=8, max_length=128)
    name: str


class UserUpdateBody(UserFieldsBody):
    email: Email | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


@router.get("/brands")
async def list_brands(admin=Depends(get_current_admin)):
    """Brand disponibili per il selettore nel form utente — vedi brands.py
    (config statica, pochi brand gestiti a mano)."""
    return {"brands": brands.available_brands()}


@router.get("/users")
async def list_users(
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    cursor = env.platform_db.users.find({}, {"_id": 0, "password_hash": 0}).sort("created_at", -1)
    users = []
    async for u in cursor:
        plan = u.get("plan", "free")
        billing_cycle = u.get("billing_cycle")
        subscription_end = u.get("subscription_end")
        subscription_start = u.get("subscription_start")

        if plan in ("basic", "pro") and not subscription_end:
            base_start = subscription_start or u.get("plan_activated_at") or u.get("created_at")
            try:
                dt = datetime.fromisoformat(base_start) if base_start else datetime.now(timezone.utc)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                dt = datetime.now(timezone.utc)
            days = 365 if billing_cycle == "yearly" else 30
            subscription_end = (dt + timedelta(days=days)).isoformat()
            if not billing_cycle:
                billing_cycle = "monthly"

        users.append({
            "id": u.get("id"),
            "email": u.get("email"),
            "name": u.get("name"),
            "salon_name": u.get("salon_name"),
            "brand_id": u.get("brand_id") or brands.DEFAULT_BRAND_ID,
            "plan": plan,
            "subscription_status": u.get("subscription_status", "none"),
            "billing_cycle": billing_cycle,
            "subscription_start": subscription_start,
            "subscription_end": subscription_end,
            "analyses_used_total": u.get("analyses_used_total", 0),
            "analyses_used_current_period": u.get("analyses_used_current_period", 0),
            "period_end": u.get("period_end"),
            "created_at": u.get("created_at"),
        })
    return {"users": users}


@router.get("/users/{user_id}")
async def get_user(
    user_id: str,
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    """Documento utente completo (tutti i campi salvo password_hash) — usato
    dal form di Edit nel frontend, a differenza di GET /users (lista) che
    ritorna solo il sottoinsieme mostrato in tabella."""
    doc = await env.platform_db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    return doc


@router.post("/users")
async def create_user(
    body: UserCreateBody,
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    body.validate_enums()
    email = body.email.lower().strip()
    if await env.platform_db.users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="Email già registrata")

    now = datetime.now(timezone.utc)
    doc = {
        "id": str(uuid.uuid4()),
        "email": email,
        "name": body.name,
        "salon_name": body.salon_name,
        "password_hash": hash_password(body.password),
        "created_at": now.isoformat(),
        "brand_id": body.brand_id or brands.DEFAULT_BRAND_ID,
        **initial_subscription_fields(now),
    }
    overrides = body.model_dump(
        exclude={"email", "password", "name", "salon_name", "brand_id"}, exclude_none=True,
    )
    doc.update(overrides)

    new_plan = doc.get("plan", PLAN_FREE)
    event_type = _event_type_for_plan_change(PLAN_FREE, new_plan)
    if event_type is not None:
        tx_event = build_transaction_event(
            doc["id"], event_type, new_plan,
            previous_plan_id=None,
            billing_cycle=doc.get("billing_cycle"),
            period_start=doc.get("subscription_start"),
            period_end=doc.get("subscription_end"),
            source=SOURCE_ADMIN_MANUAL,
            stripe_price_id=doc.get("stripe_price_id"),
        )
        await env.platform_db.subscription_transactions.insert_one(tx_event)

    await env.platform_db.users.insert_one(doc)  # muta `doc` aggiungendo "_id" (ObjectId di Mongo)
    return {k: v for k, v in doc.items() if k not in ("_id", "password_hash")}


@router.patch("/users/{user_id}")
async def update_user(
    user_id: str,
    body: UserUpdateBody,
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    """Edit completo su ogni campo del documento (a differenza di
    set-plan/add-analyses, che restano scorciatoie rapide per le azioni più
    comuni). Solo i campi presenti nel body vengono aggiornati."""
    body.validate_enums()
    user = await env.platform_db.users.find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")

    updates = body.model_dump(exclude={"new_password", "email"}, exclude_none=True)

    if body.email is not None:
        new_email = body.email.lower().strip()
        if new_email != user["email"]:
            if await env.platform_db.users.find_one({"email": new_email}):
                raise HTTPException(status_code=409, detail="Email già in uso da un altro utente")
        updates["email"] = new_email

    if body.new_password:
        updates["password_hash"] = hash_password(body.new_password)

    if not updates:
        raise HTTPException(status_code=400, detail="Nessun campo da aggiornare")

    # Genera un evento transazione solo se il piano cambia davvero — questo
    # endpoint è un edit generico (nome, brand, contatori, ecc.) e non deve
    # produrre rumore nello storico per modifiche non correlate al billing.
    if body.plan is not None and body.plan != user.get("plan", PLAN_FREE):
        previous_plan = user.get("plan", PLAN_FREE)
        event_type = _event_type_for_plan_change(previous_plan, body.plan)
        if event_type is not None:
            tx_event = build_transaction_event(
                user_id, event_type, body.plan,
                previous_plan_id=previous_plan,
                billing_cycle=updates.get("billing_cycle") or user.get("billing_cycle") or BILLING_MONTHLY,
                period_start=updates.get("subscription_start"),
                period_end=updates.get("subscription_end"),
                source=SOURCE_ADMIN_MANUAL,
                stripe_price_id=updates.get("stripe_price_id"),
            )
            await env.platform_db.subscription_transactions.insert_one(tx_event)

    await env.platform_db.users.update_one({"id": user_id}, {"$set": updates})
    return await env.platform_db.users.find_one({"id": user_id}, {"_id": 0, "password_hash": 0})


@router.post("/users/set-plan")
async def set_plan(
    body: SetPlanBody,
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    user = await env.platform_db.users.find_one({"id": body.user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    plan = body.plan.lower().strip()
    previous_plan = user.get("plan", PLAN_FREE)
    if plan in ("basic", "pro"):
        billing = body.billing_cycle.lower().strip()
        if billing not in ("monthly", "yearly"):
            billing = "monthly"
        update = build_activation_update(plan, billing_cycle=billing)
    elif plan == "free":
        billing = None
        update = initial_subscription_fields(datetime.now(timezone.utc))
        update["analyses_used_total"] = user.get("analyses_used_total", 0)
    else:
        raise HTTPException(status_code=400, detail="Piano non valido")

    event_type = _event_type_for_plan_change(previous_plan, plan)
    if event_type is not None:
        tx_event = build_transaction_event(
            body.user_id, event_type, plan,
            previous_plan_id=previous_plan,
            billing_cycle=billing,
            period_start=update.get("subscription_start"),
            period_end=update.get("subscription_end"),
            source=SOURCE_ADMIN_MANUAL,
            stripe_price_id=update.get("stripe_price_id"),
        )
        await env.platform_db.subscription_transactions.insert_one(tx_event)

    await env.platform_db.users.update_one({"id": body.user_id}, {"$set": update})
    return {"ok": True, "plan": plan}


@router.post("/users/add-analyses")
async def add_analyses(
    body: AddAnalysesBody,
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    """Concede `count` analisi extra RIDUCENDO i contatori di utilizzo
    (mai sotto 0). FREE → analyses_used_total; BASIC/PRO → analyses_used_current_period."""
    user = await env.platform_db.users.find_one({"id": body.user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")
    plan = user.get("plan", "free")
    if plan == "free":
        new_total = max(0, int(user.get("analyses_used_total", 0)) - int(body.count))
        await env.platform_db.users.update_one({"id": body.user_id}, {"$set": {"analyses_used_total": new_total}})
    else:
        new_period = max(0, int(user.get("analyses_used_current_period", 0)) - int(body.count))
        await env.platform_db.users.update_one(
            {"id": body.user_id}, {"$set": {"analyses_used_current_period": new_period}},
        )
    return {"ok": True, "added": body.count}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    admin=Depends(get_current_admin),
    env: EnvironmentResources = Depends(get_environment),
):
    if user_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Non puoi eliminare il tuo stesso account")
    user = await env.platform_db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="Utente non trovato")

    analyses_docs = await env.platform_db.analyses.find(
        {"user_id": user_id}, {"_id": 0, "photos": 1},
    ).to_list(1000)
    await env.platform_db.analyses.delete_many({"user_id": user_id})
    for ad in analyses_docs:
        await photo_storage.delete_photos(env, ad.get("photos"))

    await env.platform_db.sales.delete_many({"user_id": user_id})
    await env.platform_db.clients.delete_many({"user_id": user_id})
    await env.platform_db.coach_reports.delete_many({"user_id": user_id})
    await env.platform_db.observations_cache.delete_many({"user_id": user_id})
    await env.platform_db.password_reset_tokens.delete_many({"user_id": user_id})
    await env.platform_db.users.delete_one({"id": user_id})
    return {"ok": True}
