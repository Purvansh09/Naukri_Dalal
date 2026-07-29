import base64
import json
from email.mime.text import MIMEText

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from supabase import create_client

from app.config import settings

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


def _credentials(user_id: str) -> Credentials:
    row = (
        _supabase.table("users")
        .select("gmail_token")
        .eq("id", user_id)
        .single()
        .execute()
    )
    token_data = row.data.get("gmail_token")
    if not token_data:
        raise ValueError(f"Gmail not connected for user {user_id}")

    if isinstance(token_data, str):
        token_data = json.loads(token_data)

    return Credentials(
        token=token_data.get("access_token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=token_data.get("scopes", ["https://mail.google.com/"]),
    )


def send_email(user_id: str, to: str, subject: str, body: str) -> str:
    """Send email on behalf of the user and return the Gmail message ID."""
    creds = _credentials(user_id)
    service = build("gmail", "v1", credentials=creds)

    msg = MIMEText(body)
    msg["to"] = to
    msg["subject"] = subject
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

    result = service.users().messages().send(userId="me", body={"raw": raw}).execute()
    return result["id"]


def store_gmail_token(user_id: str, token_data: dict) -> None:
    _supabase.table("users").update(
        {"gmail_token": token_data}
    ).eq("id", user_id).execute()
