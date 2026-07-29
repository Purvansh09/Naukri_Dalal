from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class UsageLog(BaseModel):
    id: Optional[str] = None
    user_id: str
    service: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    created_at: Optional[datetime] = None


class UsageSummary(BaseModel):
    tokens_used: int
    token_limit: int
    tier: str
    period_start: Optional[datetime] = None
    next_reset: Optional[datetime] = None
