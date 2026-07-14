"""Subscription plans, billing periods and quota engine for AI TricoProtocol.

Three tiers:
  - FREE  : 5 analyses TOTAL (lifetime — never resets)
  - BASIC : 50 analyses per monthly period (anchored to `plan_activated_at`)
  - PRO   : unlimited (soft-cap 200/period for monitoring only)

Period anchor = the date the user activated the paid plan. On every access we
"roll" the period forward by 30 days until `period_end > now`, zeroing the
per-period counter each roll.

Subscription `status`:
  - none       : user never upgraded (FREE)
  - active     : paid plan currently active
  - cancelled  : user cancelled, retains access until `period_end`
  - expired    : past `period_end` and not renewed → treated as FREE for quota
"""
from __future__ import annotations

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


PLANS: dict[str, Plan] = {
    PLAN_FREE: Plan(
        id=PLAN_FREE,
        label="Free",
        price_eur=0.0,
        monthly_price_eur=0.0,
        yearly_price_per_month_eur=0.0,
        yearly_total_eur=0.0,
        monthly_limit=None,
        lifetime_limit=5,
        soft_limit=None,
        features=[
            "5 analisi totali gratuite",
            "Accesso limitato alle funzioni del protocollo AI",
            "Nessun download PDF professionale",
            "Storico cliente visualizzabile una sola volta per analisi",
            "Dopo la chiusura, l'analisi non è più riapribile fino al piano Basic",
        ],
    ),
    PLAN_BASIC: Plan(
        id=PLAN_BASIC,
        label="Basic",
        price_eur=29.0,
        monthly_price_eur=29.0,
        yearly_price_per_month_eur=24.0,
        yearly_total_eur=288.0,
        monthly_limit=50,
        lifetime_limit=None,
        soft_limit=None,
        features=[
            "50 analisi al mese",
            "Tutte le funzionalità del piano Free",
            "Accesso completo allo storico clienti (analisi sempre riapribili)",
            "Download PDF professionale abilitato",
            "Rinnovo mensile automatico",
            "Supporto prioritario via email",
            "✗ Portale cliente non condivisibile",
            "✗ Nessun branding salone",
        ],
        tagline="Versione interattiva cliente disponibile nel piano Pro.",
        # To be replaced with real Stripe IDs when the integration lands.
        stripe_price_id_monthly="price_basic_monthly_placeholder",
        stripe_price_id_yearly="price_basic_yearly_placeholder",
    ),
    PLAN_PRO: Plan(
        id=PLAN_PRO,
        label="Pro",
        price_eur=59.0,
        monthly_price_eur=59.0,
        yearly_price_per_month_eur=50.0,
        yearly_total_eur=600.0,
        monthly_limit=None,
        lifetime_limit=None,
        soft_limit=200,
        features=[
            "Analisi illimitate (fair-use)",
            "Tutte le funzionalità del piano Basic",
            "Portale cliente condivisibile (link personalizzato)",
            "Branding salone personalizzato (logo + contatti nei report)",
            "Prenotazione diretta via WhatsApp dal portale cliente",
            "AI Performance Coach™ — suggerimenti per consulenza e vendita",
            "Supporto prioritario dedicato",
            "Accesso anticipato alle nuove funzionalità",
        ],
        tagline="Progettato per aumentare il ritorno clienti e le vendite in salone.",
        stripe_price_id_monthly="price_pro_monthly_placeholder",
        stripe_price_id_yearly="price_pro_yearly_placeholder",
    ),
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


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


def roll_period_if_needed(user: dict, now: Optional[datetime] = None) -> dict:
    """Return a copy of `user` with period rolled forward if expired.

    - BASIC: period aligned to the quota cycle (30 days) regardless of billing.
    - PRO:   same (monthly quota reset).
    - YEARLY billing: the `subscription_end` is 365 days away but quota still
      rolls every 30 days (user gets their monthly allotment each period).
    """
    now = now or now_utc()
    plan = user.get("plan", PLAN_FREE)
    if plan == PLAN_FREE:
        return user

    period_end = _parse_iso(user.get("period_end"))
    if not period_end:
        return user

    if now < period_end:
        return user

    status = user.get("subscription_status")
    subscription_end = _parse_iso(user.get("subscription_end"))

    # Yearly subscribers: if subscription_end is in the future, roll quota
    # period forward. If subscription_end is past → expire (renewal needed).
    if subscription_end and now >= subscription_end:
        updated = dict(user)
        updated["subscription_status"] = STATUS_EXPIRED
        return updated

    # If cancelled and quota period expired → mark expired, do not roll
    if status == STATUS_CANCELLED:
        updated = dict(user)
        updated["subscription_status"] = STATUS_EXPIRED
        return updated

    # Active: roll quota period forward until it contains now
    new_start = period_end
    new_end = new_start + timedelta(days=PERIOD_DAYS)
    while new_end <= now:
        new_start = new_end
        new_end = new_start + timedelta(days=PERIOD_DAYS)

    updated = dict(user)
    updated["period_start"] = new_start.isoformat()
    updated["period_end"] = new_end.isoformat()
    updated["analyses_used_current_period"] = 0
    return updated


@dataclass(frozen=True)
class QuotaInfo:
    plan: str                       # free | basic | pro
    status: str                     # none | active | cancelled | expired
    allowed: bool                   # can the user create a new analysis now?
    reason: str                     # '' | 'free_limit_reached' | 'monthly_limit_reached' | 'subscription_expired'
    used_total: int                 # lifetime
    used_period: int                # current period
    limit_total: Optional[int]      # FREE lifetime cap
    limit_period: Optional[int]     # BASIC monthly cap (None if unlimited)
    remaining: Optional[int]        # remaining analyses (None = unlimited)
    period_end: Optional[str]       # ISO
    soft_limit_exceeded: bool       # PRO fair-use threshold crossed

    def to_dict(self) -> dict:
        return {
            "plan": self.plan,
            "status": self.status,
            "allowed": self.allowed,
            "reason": self.reason,
            "used_total": self.used_total,
            "used_period": self.used_period,
            "limit_total": self.limit_total,
            "limit_period": self.limit_period,
            "remaining": self.remaining,
            "period_end": self.period_end,
            "soft_limit_exceeded": self.soft_limit_exceeded,
        }


def compute_quota(user: dict) -> QuotaInfo:
    """Compute current quota status for a user (after any period roll)."""
    plan_id = user.get("plan", PLAN_FREE)
    plan = PLANS.get(plan_id, PLANS[PLAN_FREE])
    status = user.get("subscription_status", STATUS_NONE)
    used_total = int(user.get("analyses_used_total", 0) or 0)
    used_period = int(user.get("analyses_used_current_period", 0) or 0)
    period_end = user.get("period_end")

    # Expired paid plan → treat as FREE (lifetime counter still the anchor).
    # This makes the UX consistent: the user can still do any leftover FREE
    # analyses they had (most likely 0 if they were already on a paid plan).
    if plan_id in (PLAN_BASIC, PLAN_PRO) and status == STATUS_EXPIRED:
        free = PLANS[PLAN_FREE]
        remaining = max(0, (free.lifetime_limit or 0) - used_total)
        allowed = remaining > 0
        return QuotaInfo(
            plan=PLAN_FREE, status=STATUS_EXPIRED, allowed=allowed,
            reason="" if allowed else "subscription_expired",
            used_total=used_total, used_period=used_period,
            limit_total=free.lifetime_limit, limit_period=None,
            remaining=remaining, period_end=period_end,
            soft_limit_exceeded=False,
        )

    if plan_id == PLAN_FREE:
        remaining = max(0, (plan.lifetime_limit or 0) - used_total)
        allowed = remaining > 0
        return QuotaInfo(
            plan=PLAN_FREE, status=status, allowed=allowed,
            reason="" if allowed else "free_limit_reached",
            used_total=used_total, used_period=used_period,
            limit_total=plan.lifetime_limit, limit_period=None,
            remaining=remaining, period_end=period_end,
            soft_limit_exceeded=False,
        )

    if plan_id == PLAN_BASIC:
        limit = plan.monthly_limit or 0
        remaining = max(0, limit - used_period)
        allowed = remaining > 0
        return QuotaInfo(
            plan=PLAN_BASIC, status=status, allowed=allowed,
            reason="" if allowed else "monthly_limit_reached",
            used_total=used_total, used_period=used_period,
            limit_total=None, limit_period=limit,
            remaining=remaining, period_end=period_end,
            soft_limit_exceeded=False,
        )

    # PRO: unlimited with soft cap for monitoring
    soft = plan.soft_limit or 0
    return QuotaInfo(
        plan=PLAN_PRO, status=status, allowed=True, reason="",
        used_total=used_total, used_period=used_period,
        limit_total=None, limit_period=None,
        remaining=None, period_end=period_end,
        soft_limit_exceeded=(used_period >= soft),
    )


def build_activation_update(
    plan_id: str,
    *,
    billing_cycle: str = BILLING_MONTHLY,
    paypal_subscription_id: Optional[str] = None,
    stripe_subscription_id: Optional[str] = None,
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
        **({"paypal_subscription_id": paypal_subscription_id} if paypal_subscription_id else {}),
        **({"stripe_subscription_id": stripe_subscription_id} if stripe_subscription_id else {}),
    }


def build_cancellation_update() -> dict:
    """Build the Mongo `$set` dict when a user cancels — keeps access until period_end."""
    return {
        "subscription_status": STATUS_CANCELLED,
        "cancelled_at": now_utc().isoformat(),
    }
