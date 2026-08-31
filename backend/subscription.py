"""Subscription plans and admin-side plan assignment for the trico-admin-console.

Questo file era storicamente una copia byte-per-byte di
`AITricoProtocol/backend/subscription.py`. Da questo refactor (prezzi piani
in Mongo + collection `subscription_transactions`) è un **fork intenzionale**:
contiene solo la parte che questo backend usa davvero (creazione utente,
assegnazione/cambio piano da admin, generazione degli eventi transazione).

Il quota engine (rolling del periodo, calcolo quota residua,
cancellazione self-service) vive solo in AITricoProtocol — questa console
non applica mai gating di quota né espone un flusso di cancellazione
self-service, quindi quella logica non è duplicata qui.

Three tiers:
  - FREE  : 5 analyses TOTAL (lifetime — never resets)
  - BASIC : 50 analyses per monthly period (anchored to `plan_activated_at`)
  - PRO   : unlimited (soft-cap 200/period for monitoring only)

Subscription `status`:
  - none       : user never upgraded (FREE)
  - active     : paid plan currently active
  - cancelled  : user cancelled, retains access until `period_end`
  - expired    : past `period_end` and not renewed → treated as FREE for quota
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

PLAN_FREE = "free"
PLAN_BASIC = "basic"
PLAN_PRO = "pro"

STATUS_NONE = "none"
STATUS_ACTIVE = "active"
STATUS_CANCELLED = "cancelled"
STATUS_EXPIRED = "expired"

PERIOD_DAYS = 30
PERIOD_DAYS_YEARLY = 365

BILLING_MONTHLY = "monthly"
BILLING_YEARLY = "yearly"

EVENT_ACTIVATION = "activation"
EVENT_RENEWAL = "renewal"
EVENT_UPGRADE = "upgrade"
EVENT_DOWNGRADE = "downgrade"
EVENT_CANCELLATION = "cancellation"

SOURCE_ADMIN_MANUAL = "admin_manual"

_PLAN_RANK = {PLAN_FREE: 0, PLAN_BASIC: 1, PLAN_PRO: 2}


@dataclass(frozen=True)
class Plan:
    id: str
    label: str
    price_eur: float                 # monthly price (legacy, kept for compat)
    monthly_price_eur: float
    yearly_price_per_month_eur: float  # effective €/month when paid yearly
    yearly_total_eur: float            # annual upfront total
    monthly_limit: Optional[int]     # None = unlimited
    lifetime_limit: Optional[int]    # None = no lifetime cap
    soft_limit: Optional[int]        # for monitoring only (PRO)
    features: list[str]
    tagline: str = ""
    stripe_price_id_monthly: str = ""
    stripe_price_id_yearly: str = ""


# Popolato da `load_plans_from_db()` all'avvio dell'app, leggendo la stessa
# collection Mongo `plan_configs` scritta/letta da AITricoProtocol (stesso DB
# condiviso). Dict globale mutato in-place (mai riassegnato) così che
# `from subscription import PLANS` altrove nel backend veda sempre i valori
# correnti.
PLANS: dict[str, Plan] = {}

_REQUIRED_PLAN_IDS = {PLAN_FREE, PLAN_BASIC, PLAN_PRO}
_PLAN_FIELDS = {f.name for f in Plan.__dataclass_fields__.values()}


async def load_plans_from_db(collection) -> None:
    """Popola `PLANS` leggendo i piani dalla collection Mongo `plan_configs`.

    Chiamata una volta a startup. Solleva `RuntimeError` (fail-fast) se la
    collection è vuota o manca uno dei piani attesi (free/basic/pro), o se un
    documento ha campi mancanti/non validi per il dataclass `Plan`.
    """
    docs = [doc async for doc in collection.find({})]
    if not docs:
        raise RuntimeError(
            "Collection 'plan_configs' vuota: eseguire il seed dei piani "
            "(vedi AITricoProtocol/backend/scripts/seed_plan_configs.py) "
            "prima di avviare l'app."
        )

    plans: dict[str, Plan] = {}
    for doc in docs:
        plan_id = doc.get("_id")
        fields = {k: v for k, v in doc.items() if k in _PLAN_FIELDS}
        fields.setdefault("id", plan_id)
        try:
            plans[plan_id] = Plan(**fields)
        except TypeError as exc:
            raise RuntimeError(
                f"Documento plan_configs/{plan_id} non valido: {exc}"
            ) from exc

    missing = _REQUIRED_PLAN_IDS - plans.keys()
    if missing:
        raise RuntimeError(
            f"plan_configs: mancano i piani obbligatori {sorted(missing)}"
        )

    PLANS.clear()
    PLANS.update(plans)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def initial_subscription_fields(created_at: datetime) -> dict:
    """Fields stored on a freshly-registered user (FREE tier)."""
    return {
        "plan": PLAN_FREE,
        "subscription_status": STATUS_NONE,
        "billing_cycle": None,
        "analyses_used_total": 0,
        "analyses_used_current_period": 0,
        "period_start": created_at.isoformat(),
        "period_end": (created_at + timedelta(days=PERIOD_DAYS)).isoformat(),
        "subscription_start": None,
        "subscription_end": None,
        "plan_activated_at": None,
        "paypal_subscription_id": None,
        "stripe_subscription_id": None,
        "stripe_price_id": None,
        "cancelled_at": None,
    }


def build_activation_update(
    plan_id: str,
    *,
    billing_cycle: str = BILLING_MONTHLY,
) -> dict:
    """Build the Mongo `$set` dict to activate/upgrade a user to a paid plan.

    `billing_cycle` → "monthly" (30 day subscription) or "yearly" (365 day
    subscription with quota rolling every 30 days).
    """
    if plan_id not in (PLAN_BASIC, PLAN_PRO):
        raise ValueError(f"Cannot activate non-paid plan: {plan_id}")
    if billing_cycle not in (BILLING_MONTHLY, BILLING_YEARLY):
        raise ValueError(f"Invalid billing_cycle: {billing_cycle}")
    now = now_utc()
    plan = PLANS[plan_id]
    sub_days = PERIOD_DAYS_YEARLY if billing_cycle == BILLING_YEARLY else PERIOD_DAYS
    stripe_price_id = (
        plan.stripe_price_id_yearly if billing_cycle == BILLING_YEARLY
        else plan.stripe_price_id_monthly
    )
    return {
        "plan": plan_id,
        "subscription_status": STATUS_ACTIVE,
        "billing_cycle": billing_cycle,
        "subscription_start": now.isoformat(),
        "subscription_end": (now + timedelta(days=sub_days)).isoformat(),
        "period_start": now.isoformat(),
        "period_end": (now + timedelta(days=PERIOD_DAYS)).isoformat(),
        "analyses_used_current_period": 0,
        "plan_activated_at": now.isoformat(),
        "stripe_price_id": stripe_price_id,
        "cancelled_at": None,
    }


def plan_rank(plan_id: str) -> int:
    """Ordinal rank of a plan (free < basic < pro), used to tell upgrade from
    downgrade when the previous and new plan are both paid."""
    return _PLAN_RANK.get(plan_id, 0)


def build_transaction_event(
    user_id: str,
    event_type: str,
    plan_id: str,
    *,
    previous_plan_id: Optional[str] = None,
    billing_cycle: Optional[str] = None,
    period_start: Optional[str] = None,
    period_end: Optional[str] = None,
    source: str = SOURCE_ADMIN_MANUAL,
    stripe_price_id: Optional[str] = None,
) -> dict:
    """Build an immutable `subscription_transactions` document for the given
    event. `amount_eur` is frozen at call time from the current `PLANS`
    pricing — never recomputed later from a possibly-changed price."""
    if event_type == EVENT_CANCELLATION:
        amount_eur = 0.0
    else:
        plan = PLANS[plan_id]
        amount_eur = (
            plan.yearly_total_eur if billing_cycle == BILLING_YEARLY
            else plan.monthly_price_eur
        )
    return {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "event_type": event_type,
        "plan_id": plan_id,
        "previous_plan_id": previous_plan_id,
        "billing_cycle": billing_cycle,
        "amount_eur": amount_eur,
        "currency": "EUR",
        "period_start": period_start,
        "period_end": period_end,
        "source": source,
        "stripe_price_id": stripe_price_id,
        "created_at": now_utc().isoformat(),
    }
