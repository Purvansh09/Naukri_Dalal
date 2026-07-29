from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class JobListing(BaseModel):
    job_id: str
    title: str
    company: str
    description: str
    location: Optional[str] = None
    stipend: Optional[str] = None
    easy_apply: bool = False
    external_url: Optional[str] = None
    hr_name: Optional[str] = None
    hr_email: Optional[str] = None
    company_website: Optional[str] = None
    scraped_at: datetime
