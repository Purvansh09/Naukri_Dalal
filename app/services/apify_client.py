from datetime import datetime

from apify_client import ApifyClient

from app.config import settings
from app.models.job import JobListing

# bebity/linkedin-jobs-scraper is the correct public actor on Apify
ACTOR_ID = "bebity/linkedin-jobs-scraper"

_client = ApifyClient(settings.apify_api_token)


def scrape_linkedin_jobs(
    preferences: dict,
    existing_keys: set[tuple[str, str]],
) -> list[JobListing]:
    """
    Trigger the Apify LinkedIn scraper and return only net-new jobs
    (not already present in existing_keys as (company_lower, title_lower) tuples).
    """
    roles = preferences.get("roles", [])
    location = preferences.get("location", "India")

    # bebity actor expects a list of search query strings
    search_queries = [f"{role} {location}" for role in roles] if roles else [location]

    run_input = {
        "searchQueries": search_queries,
        "count": 25,
        "proxy": {"useApifyProxy": True},
    }

    run = _client.actor(ACTOR_ID).call(run_input=run_input)

    blacklisted = {c.lower() for c in preferences.get("blacklisted_companies", [])}
    min_stipend: int | None = preferences.get("min_stipend")

    jobs: list[JobListing] = []
    for item in _client.dataset(run["defaultDatasetId"]).iterate_items():
        job = _parse_item(item)
        if job is None:
            continue

        key = (job.company.lower().strip(), job.title.lower().strip())
        if key in existing_keys:
            continue

        if job.company.lower() in blacklisted:
            continue

        if min_stipend and job.stipend:
            try:
                numeric = int("".join(filter(str.isdigit, job.stipend.split("-")[0])))
                if numeric < min_stipend:
                    continue
            except (ValueError, AttributeError):
                pass

        jobs.append(job)

    return jobs


def _parse_item(item: dict) -> JobListing | None:
    try:
        return JobListing(
            job_id=str(
                item.get("id")
                or item.get("jobId")
                or item.get("trackingId")
                or ""
            ),
            title=item.get("title", ""),
            company=item.get("companyName") or item.get("company", ""),
            description=item.get("description") or item.get("descriptionText", ""),
            location=item.get("location") or item.get("place"),
            stipend=item.get("salary") or item.get("salaryRange"),
            easy_apply=bool(item.get("easyApply", False)),
            external_url=item.get("externalApplyLink") or item.get("applyUrl"),
            hr_name=item.get("hrName") or item.get("posterName"),
            hr_email=item.get("hrEmail") or item.get("posterEmail"),
            company_website=item.get("companyUrl") or item.get("companyWebsite"),
            scraped_at=datetime.utcnow(),
        )
    except Exception:
        return None
