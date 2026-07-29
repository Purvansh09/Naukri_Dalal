from datetime import datetime

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)

TIER_LIMITS = {"starter": 100_000, "pro": 400_000, "power": 1_500_000}
TIER_PRICES = {"pro": "₹699/mo", "power": "₹1,499/mo"}


class UpgradeRequest(BaseModel):
    tier: str


# ── Razorpay webhook (stubbed until payments are wired up) ──────────────────
@router.post("/webhook")
async def razorpay_webhook():
    return {"status": "payments not enabled yet"}


# ── Upgrade (stubbed) ────────────────────────────────────────────────────────
@router.post("/upgrade")
async def upgrade(body: UpgradeRequest, current_user=Depends(get_current_user)):
    if body.tier not in TIER_PRICES:
        raise HTTPException(status_code=400, detail="Invalid tier. Choose 'pro' or 'power'")
    return {
        "message": "Payments not enabled yet — coming soon.",
        "tier": body.tier,
        "price": TIER_PRICES[body.tier],
    }


# ── Usage (fully working) ────────────────────────────────────────────────────
@router.get("/usage")
async def usage(current_user=Depends(get_current_user)):
    user_id = current_user.id
    user = (
        _supabase.table("users")
        .select("tier, sub_start_date")
        .eq("id", user_id)
        .single()
        .execute()
        .data
    )

    tier = user.get("tier", "starter")
    limit = TIER_LIMITS[tier]

    raw_start = user.get("sub_start_date")
    if raw_start:
        sub_start = datetime.fromisoformat(raw_start)
        today = datetime.utcnow()
        period_start = sub_start.replace(year=today.year, month=today.month)
        if period_start > today:
            period_start -= relativedelta(months=1)
    else:
        period_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    next_reset = period_start + relativedelta(months=1)

    logs = (
        _supabase.table("usage_logs")
        .select("total_tokens")
        .eq("user_id", user_id)
        .gte("created_at", period_start.isoformat())
        .execute()
    )
    tokens_used = sum(r["total_tokens"] for r in logs.data)

    return {
        "tier": tier,
        "tokens_used": tokens_used,
        "token_limit": limit,
        "tokens_remaining": max(0, limit - tokens_used),
        "usage_pct": round(tokens_used / limit * 100, 1),
        "period_start": period_start.isoformat(),
        "next_reset": next_reset.isoformat(),
    }
