from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class Application(BaseModel):
    id: Optional[str] = None
    user_id: str
    job_id: str
    company: str
    role: str
    jd_summary: Optional[str] = None
    requirements: Optional[list[str]] = None
    stipend: Optional[str] = None
    hr_name: Optional[str] = None
    hr_email: Optional[str] = None
    company_website: Optional[str] = None
    status: str = "pending"
    relevance_score: Optional[int] = None
    resume_version_id: Optional[str] = None
    external_url: Optional[str] = None
    easy_apply: bool = False
    applied_date: Optional[datetime] = None
    followup_scheduled_date: Optional[datetime] = None
    followup_sent: bool = False
    followup_sent_date: Optional[datetime] = None
    sheet_row_index: Optional[int] = None
    created_at: Optional[datetime] = None


class ScoreResult(BaseModel):
    score: int
    reasons: list[str]
    missing_skills: list[str]


class ApplicationStatusUpdate(BaseModel):
    status: str


class ApplyRequest(BaseModel):
    job_id: str
    title: str
    company: str
    description: str
    stipend: Optional[str] = None
    hr_name: Optional[str] = None
    hr_email: Optional[str] = None
    company_website: Optional[str] = None
    external_url: Optional[str] = None
    easy_apply: bool = False
    location: Optional[str] = None
