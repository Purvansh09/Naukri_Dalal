from datetime import datetime

from fastapi import APIRouter, Depends
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user
from app.models.job import JobListing
from app.models.user import UserPreferences
from app.services.apify_client import scrape_linkedin_jobs

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


@router.post("/scrape")
async def scrape_jobs(preferences: UserPreferences, current_user=Depends(get_current_user)):
    user_id = current_user.id

    existing = (
        _supabase.table("applications")
        .select("company, role")
        .eq("user_id", user_id)
        .execute()
    )
    existing_keys = {
        (r["company"].lower().strip(), r["role"].lower().strip())
        for r in existing.data
    }

    jobs = scrape_linkedin_jobs(
        preferences=preferences.model_dump(),
        existing_keys=existing_keys,
    )

    return {
        "scraped": len(jobs),
        "jobs": [j.model_dump() for j in jobs],
    }


@router.post("/scrape/mock")
async def scrape_jobs_mock(preferences: UserPreferences, current_user=Depends(get_current_user)):
    """
    Mock scraper for testing without Apify.
    Returns realistic fake jobs based on your preferences.
    """
    roles = preferences.get("roles", ["Software Engineer"]) if isinstance(preferences, dict) else preferences.roles
    location = preferences.location if hasattr(preferences, "location") else "India"

    mock_jobs = [
        JobListing(
            job_id=f"mock-{i}",
            title=roles[i % len(roles)],
            company=company,
            description=f"We are looking for a skilled {roles[i % len(roles)]} to join our team in {location}. "
                        "You will work with Python, FastAPI, REST APIs, PostgreSQL, and cloud platforms. "
                        "Strong problem-solving skills and experience with agile development required. "
                        "Remote-friendly culture with competitive stipend.",
            location=location,
            stipend=f"₹{(i + 3) * 10000}/month",
            easy_apply=(i % 2 == 0),
            external_url=None if i % 2 == 0 else f"https://jobs.example.com/{i}",
            hr_name=f"HR Manager {i+1}",
            hr_email=f"hr{i+1}@{company.lower().replace(' ', '')}.com",
            company_website=f"https://{company.lower().replace(' ', '')}.com",
            scraped_at=datetime.utcnow(),
        )
        for i, company in enumerate([
            "TechCorp India", "StartupHub", "DataSystems Ltd",
            "CloudWorks", "AIVentures", "DevStudio"
        ])
    ]

    # Filter already-applied companies
    existing = (
        _supabase.table("applications")
        .select("company, role")
        .eq("user_id", current_user.id)
        .execute()
    )
    existing_keys = {
        (r["company"].lower().strip(), r["role"].lower().strip())
        for r in existing.data
    }

    net_new = [
        j for j in mock_jobs
        if (j.company.lower().strip(), j.title.lower().strip()) not in existing_keys
    ]

    return {
        "scraped": len(net_new),
        "mock": True,
        "jobs": [j.model_dump() for j in net_new],
    }


@router.get("/pending")
async def get_pending_jobs(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("applications")
        .select("*")
        .eq("user_id", user_id)
        .eq("status", "pending")
        .execute()
    )
    return {"jobs": result.data, "count": len(result.data)}
