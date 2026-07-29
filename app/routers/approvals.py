from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user
from app.services.resume_tailor import tailor_resume

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


@router.get("/borderline")
async def list_borderline(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("borderline_approvals")
        .select("*, applications(*)")
        .eq("user_id", user_id)
        .is_("actioned_at", "null")
        .execute()
    )
    return {"approvals": result.data}


@router.post("/{approval_id}/approve")
async def approve(approval_id: str, current_user=Depends(get_current_user)):
    user_id = current_user.id

    row = (
        _supabase.table("borderline_approvals")
        .select("*, applications(*)")
        .eq("id", approval_id)
        .eq("user_id", user_id)
        .single()
        .execute()
    )
    if not row.data:
        raise HTTPException(status_code=404, detail="Approval not found")

    app_data = row.data.get("applications") or {}
    followup_delay = (
        _supabase.table("users")
        .select("followup_delay_days")
        .eq("id", user_id)
        .single()
        .execute()
        .data.get("followup_delay_days", 7)
    )

    resume_row = (
        _supabase.table("base_resumes")
        .select("raw_json")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    base_resume = resume_row.data[0].get("raw_json", {}) if resume_row.data else {}

    tailored = tailor_resume(
        user_id=user_id,
        base_resume=base_resume,
        job_description=app_data.get("jd_summary", ""),
        job_title=app_data.get("role", ""),
        company=app_data.get("company", ""),
    )

    now = datetime.utcnow()
    rv = (
        _supabase.table("resume_versions")
        .insert(
            {
                "user_id": user_id,
                "application_id": app_data["id"],
                "tailored_json": tailored,
                "created_at": now.isoformat(),
            }
        )
        .execute()
    )

    _supabase.table("applications").update(
        {
            "status": "applied",
            "resume_version_id": rv.data[0]["id"],
            "applied_date": now.isoformat(),
            "followup_scheduled_date": (now + timedelta(days=followup_delay)).date().isoformat(),
        }
    ).eq("id", app_data["id"]).execute()

    _supabase.table("borderline_approvals").update(
        {"actioned_at": now.isoformat(), "action": "approved"}
    ).eq("id", approval_id).execute()

    return {"message": "Application approved and submitted"}


@router.post("/{approval_id}/skip")
async def skip(approval_id: str, current_user=Depends(get_current_user)):
    user_id = current_user.id

    row = (
        _supabase.table("borderline_approvals")
        .select("application_id")
        .eq("id", approval_id)
        .eq("user_id", user_id)
        .single()
        .execute()
    )
    if not row.data:
        raise HTTPException(status_code=404, detail="Approval not found")

    now = datetime.utcnow()
    _supabase.table("applications").update({"status": "skipped"}).eq(
        "id", row.data["application_id"]
    ).execute()
    _supabase.table("borderline_approvals").update(
        {"actioned_at": now.isoformat(), "action": "skipped"}
    ).eq("id", approval_id).execute()

    return {"message": "Application skipped"}
