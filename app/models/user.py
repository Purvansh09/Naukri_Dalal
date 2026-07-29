from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class UserProfile(BaseModel):
    id: str
    email: str
    full_name: Optional[str] = None
    tier: str = "starter"
    sub_active: bool = False
    sub_start_date: Optional[datetime] = None
    followup_delay_days: int = 7
    relevance_threshold: int = 75
    sheets_url: Optional[str] = None


class UserPreferences(BaseModel):
    roles: list[str]
    keywords: list[str]
    location: str
    work_mode: list[str]  # remote, hybrid, onsite
    min_stipend: Optional[int] = None
    blacklisted_companies: list[str] = []
