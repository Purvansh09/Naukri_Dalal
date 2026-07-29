"""
Central Claude API wrapper — every Claude call in the codebase must go through here.

Flow:
  1. Fetch user's tier + sub_start_date from Supabase
  2. Compute current billing period (anniversary-based, not calendar month)
  3. Sum tokens already used in that period
  4. Estimate tokens for this request (chars / 4 * 1.3 safety buffer)
  5. Reject with 429 if budget would be exceeded
  6. Call Claude claude-sonnet-4-6
  7. Write actual usage to usage_logs
  8. Return response text
"""

import anthropic
from datetime import datetime

from dateutil.relativedelta import relativedelta
from fastapi import HTTPException
from supabase import create_client

from app.config import settings

TIER_LIMITS: dict[str, int] = {
    "starter": 100_000,
    "pro": 400_000,
    "power": 1_500_000,
}

MODEL = "claude-sonnet-4-6"

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)
_anthropic = anthropic.Anthropic(api_key=settings.anthropic_api_key)


def _billing_period_start(sub_start_date: datetime) -> datetime:
    today = datetime.utcnow()
    candidate = sub_start_date.replace(year=today.year, month=today.month)
    if candidate > today:
        candidate -= relativedelta(months=1)
    return candidate


def _tokens_used_this_period(user_id: str, period_start: datetime) -> int:
    result = (
        _supabase.table("usage_logs")
        .select("total_tokens")
        .eq("user_id", user_id)
        .gte("created_at", period_start.isoformat())
        .execute()
    )
    return sum(row["total_tokens"] for row in result.data)


def _estimate_tokens(messages: list[dict], system: str | None) -> int:
    text = system or ""
    for m in messages:
        content = m.get("content", "")
        text += content if isinstance(content, str) else str(content)
    return int(len(text) / 4 * 1.3)


def call_claude(
    user_id: str,
    messages: list[dict],
    system: str | None = None,
    service: str = "general",
    max_tokens: int = 2048,
) -> str:
    # 1. Fetch user
    user_row = (
        _supabase.table("users")
        .select("tier, sub_start_date, sub_active")
        .eq("id", user_id)
        .single()
        .execute()
    )
    if not user_row.data:
        raise HTTPException(status_code=404, detail="User not found")

    user = user_row.data
    tier = user.get("tier", "starter")
    tier_limit = TIER_LIMITS.get(tier, TIER_LIMITS["starter"])

    raw_start = user.get("sub_start_date")
    sub_start = datetime.fromisoformat(raw_start) if raw_start else datetime.utcnow()

    # 2. Billing period
    period_start = _billing_period_start(sub_start)

    # 3. Tokens already used
    tokens_used = _tokens_used_this_period(user_id, period_start)

    # 4. Estimate cost of this request
    estimated = _estimate_tokens(messages, system)

    # 5. Budget check
    if tokens_used + estimated > tier_limit:
        raise HTTPException(
            status_code=429,
            detail="Monthly limit reached, upgrade to continue",
        )

    # 6. Call Claude
    kwargs: dict = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "messages": messages,
    }
    if system:
        kwargs["system"] = system

    response = _anthropic.messages.create(**kwargs)

    # 7. Log actual usage
    usage = response.usage
    _supabase.table("usage_logs").insert(
        {
            "user_id": user_id,
            "service": service,
            "prompt_tokens": usage.input_tokens,
            "completion_tokens": usage.output_tokens,
            "total_tokens": usage.input_tokens + usage.output_tokens,
            "created_at": datetime.utcnow().isoformat(),
        }
    ).execute()

    # 8. Return text
    return response.content[0].text
