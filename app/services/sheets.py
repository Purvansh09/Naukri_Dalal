import json
from datetime import datetime

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from supabase import create_client

from app.config import settings

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)

COLUMNS = [
    "Company",
    "Role",
    "JD Summary",
    "Key Requirements",
    "Stipend",
    "HR Contact",
    "Company Website",
    "Applied Date",
    "Status",
    "External URL",
    "Resume Version",
    "Relevance Score",
    "Follow-up Status",
]


def _credentials_and_sheet_id(user_id: str) -> tuple[Credentials, str]:
    row = (
        _supabase.table("users")
        .select("gmail_token, sheets_url")
        .eq("id", user_id)
        .single()
        .execute()
    )
    token_data = row.data.get("gmail_token")
    sheets_url = row.data.get("sheets_url", "")

    if not token_data or not sheets_url:
        raise ValueError("Google Sheets not configured for this user")

    if isinstance(token_data, str):
        token_data = json.loads(token_data)

    creds = Credentials(
        token=token_data.get("access_token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    sheet_id = sheets_url.split("/d/")[1].split("/")[0]
    return creds, sheet_id


def append_application_row(user_id: str, application: dict) -> int | None:
    """Append a row and return its 1-based row index (None on failure)."""
    try:
        creds, sheet_id = _credentials_and_sheet_id(user_id)
    except ValueError:
        return None

    service = build("sheets", "v4", credentials=creds)

    req_list = application.get("requirements") or []
    hr = f"{application.get('hr_name', '')} <{application.get('hr_email', '')}>".strip(" <>")

    row = [
        application.get("company", ""),
        application.get("role", ""),
        application.get("jd_summary", ""),
        ", ".join(req_list),
        application.get("stipend", ""),
        hr,
        application.get("company_website", ""),
        application.get("applied_date") or datetime.utcnow().isoformat(),
        application.get("status", "pending"),
        application.get("external_url", ""),
        application.get("resume_version_id", ""),
        str(application.get("relevance_score", "")),
        application.get("followup_status", "pending"),
    ]

    result = (
        service.spreadsheets()
        .values()
        .append(
            spreadsheetId=sheet_id,
            range="Sheet1!A1",
            valueInputOption="RAW",
            insertDataOption="INSERT_ROWS",
            body={"values": [row]},
        )
        .execute()
    )

    updated_range = result.get("updates", {}).get("updatedRange", "")
    try:
        return int(updated_range.split("!")[-1].split(":")[0][1:])
    except Exception:
        return None


def update_followup_status(user_id: str, row_index: int, status: str) -> None:
    try:
        creds, sheet_id = _credentials_and_sheet_id(user_id)
    except ValueError:
        return

    service = build("sheets", "v4", credentials=creds)
    # Follow-up Status is column M (13th column)
    service.spreadsheets().values().update(
        spreadsheetId=sheet_id,
        range=f"Sheet1!M{row_index}",
        valueInputOption="RAW",
        body={"values": [[status]]},
    ).execute()
