from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user
from app.services import claude_client, gmail, sheets

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


class FollowupSettings(BaseModel):
    delay_days: int


@router.get("/queue")
async def get_queue(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("applications")
        .select("*")
        .eq("user_id", user_id)
        .eq("status", "applied")
        .eq("followup_sent", False)
        .not_.is_("followup_scheduled_date", "null")
        .execute()
    )
    return {"queue": result.data}


@router.post("/{application_id}/send")
async def send_followup(application_id: str, current_user=Depends(get_current_user)):
    user_id = current_user.id

    row = (
        _supabase.table("applications")
        .select("*")
        .eq("id", application_id)
        .eq("user_id", user_id)
        .single()
        .execute()
    )
    if not row.data:
        raise HTTPException(status_code=404, detail="Application not found")

    app = row.data
    if not app.get("hr_email"):
        raise HTTPException(status_code=400, detail="No HR email on file for this application")

    email_body = claude_client.call_claude(
        user_id=user_id,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Write a warm follow-up email for a job application.\n"
                    f"Role: {app['role']}\nCompany: {app['company']}\n"
                    "Requirements: under 100 words, reference the specific role, "
                    "soft CTA, no desperation. Output only the email body."
                ),
            }
        ],
        service="followup_email",
        max_tokens=300,
    )

    gmail.send_email(
        user_id,
        app["hr_email"],
        f"Following up — {app['role']} Application",
        email_body,
    )

    now = datetime.utcnow()
    _supabase.table("applications").update(
        {"followup_sent": True, "followup_sent_date": now.isoformat()}
    ).eq("id", application_id).execute()

    if app.get("sheet_row_index"):
        sheets.update_followup_status(user_id, app["sheet_row_index"], "sent")

    return {"message": "Follow-up sent", "email_body": email_body}


@router.patch("/settings")
async def update_settings(body: FollowupSettings, current_user=Depends(get_current_user)):
    _supabase.table("users").update(
        {"followup_delay_days": body.delay_days}
    ).eq("id", current_user.id).execute()
    return {"message": f"Follow-up delay updated to {body.delay_days} days"}
