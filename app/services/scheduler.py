from datetime import date, datetime

from apscheduler.schedulers.background import BackgroundScheduler
from supabase import create_client

from app.config import settings

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)
_scheduler = BackgroundScheduler(timezone="Asia/Kolkata")


def _run_followups() -> None:
    today = date.today().isoformat()

    result = (
        _supabase.table("applications")
        .select("*")
        .eq("status", "applied")
        .eq("followup_scheduled_date", today)
        .eq("followup_sent", False)
        .not_.is_("hr_email", "null")
        .execute()
    )

    for app in result.data:
        user_id: str = app["user_id"]
        try:
            # Import inside function to avoid circular imports at module load
            from app.services import claude_client, gmail, sheets

            email_body = claude_client.call_claude(
                user_id=user_id,
                messages=[
                    {
                        "role": "user",
                        "content": (
                            f"Write a warm follow-up email for a job application.\n"
                            f"Role: {app['role']}\n"
                            f"Company: {app['company']}\n"
                            "Requirements: under 100 words, reference the specific role, "
                            "soft CTA, no desperation. Output only the email body."
                        ),
                    }
                ],
                service="followup_email",
                max_tokens=300,
            )

            subject = f"Following up — {app['role']} Application"
            gmail.send_email(user_id, app["hr_email"], subject, email_body)

            _supabase.table("applications").update(
                {
                    "followup_sent": True,
                    "followup_sent_date": datetime.utcnow().isoformat(),
                }
            ).eq("id", app["id"]).execute()

            if app.get("sheet_row_index"):
                sheets.update_followup_status(user_id, app["sheet_row_index"], "sent")

        except Exception as exc:
            print(f"[scheduler] follow-up failed for application {app['id']}: {exc}")


def start_scheduler() -> None:
    if _scheduler.running:
        return
    _scheduler.add_job(_run_followups, "cron", hour=8, minute=0)
    _scheduler.start()
