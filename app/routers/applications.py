from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user
from app.models.application import ApplyRequest, ApplicationStatusUpdate
from app.services.resume_tailor import tailor_resume
from app.services.scoring import score_job
from app.services.sheets import append_application_row

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


@router.post("/apply")
async def apply(body: ApplyRequest, current_user=Depends(get_current_user)):
    user_id = current_user.id

    user_row = (
        _supabase.table("users").select("*").eq("id", user_id).single().execute()
    )
    user_data = user_row.data
    threshold = user_data.get("relevance_threshold", 75)
    followup_delay = user_data.get("followup_delay_days", 7)

    resume_row = (
        _supabase.table("base_resumes")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    if not resume_row.data:
        raise HTTPException(status_code=400, detail="No base resume found. Upload one first.")
    base_resume = resume_row.data[0]

    score_result = score_job(
        user_id=user_id,
        job_description=body.description,
        user_profile={"resume": base_resume.get("raw_json", {}), "preferences": user_data},
    )

    app_data: dict = {
        "user_id": user_id,
        "job_id": body.job_id,
        "company": body.company,
        "role": body.title,
        "jd_summary": body.description[:500],
        "stipend": body.stipend,
        "hr_name": body.hr_name,
        "hr_email": body.hr_email,
        "company_website": body.company_website,
        "external_url": body.external_url,
        "easy_apply": body.easy_apply,
        "relevance_score": score_result.score,
        "created_at": datetime.utcnow().isoformat(),
    }

    # External URL — always manual
    if body.external_url:
        app_data["status"] = "manual_required"
        inserted = _supabase.table("applications").insert(app_data).execute()
        _try_log_sheet(user_id, app_data)
        return {"status": "manual_required", "score": score_result.score, "application": inserted.data[0]}

    if score_result.score >= threshold:
        tailored = tailor_resume(
            user_id=user_id,
            base_resume=base_resume.get("raw_json", {}),
            job_description=body.description,
            job_title=body.title,
            company=body.company,
        )
        rv = (
            _supabase.table("resume_versions")
            .insert({"user_id": user_id, "tailored_json": tailored, "created_at": datetime.utcnow().isoformat()})
            .execute()
        )
        rv_id = rv.data[0]["id"]

        app_data.update(
            {
                "status": "applied",
                "resume_version_id": rv_id,
                "applied_date": datetime.utcnow().isoformat(),
                "followup_scheduled_date": (
                    datetime.utcnow() + timedelta(days=followup_delay)
                ).date().isoformat(),
            }
        )
        inserted = _supabase.table("applications").insert(app_data).execute()
        app_id = inserted.data[0]["id"]

        _supabase.table("resume_versions").update({"application_id": app_id}).eq("id", rv_id).execute()

        row_idx = _try_log_sheet(user_id, {**app_data, "resume_version_id": rv_id})
        if row_idx:
            _supabase.table("applications").update({"sheet_row_index": row_idx}).eq("id", app_id).execute()

        return {"status": "applied", "score": score_result.score, "application": inserted.data[0]}

    if 55 <= score_result.score < threshold:
        app_data["status"] = "borderline"
        inserted = _supabase.table("applications").insert(app_data).execute()
        app_id = inserted.data[0]["id"]
        _supabase.table("borderline_approvals").insert(
            {
                "user_id": user_id,
                "application_id": app_id,
                "score": score_result.score,
                "reasons": score_result.reasons,
                "missing_skills": score_result.missing_skills,
                "created_at": datetime.utcnow().isoformat(),
            }
        ).execute()
        return {"status": "borderline", "score": score_result.score, "reasons": score_result.reasons}

    # score < 55 — skip
    app_data["status"] = "skipped"
    _supabase.table("applications").insert(app_data).execute()
    return {"status": "skipped", "score": score_result.score, "reasons": score_result.reasons}


def _try_log_sheet(user_id: str, application: dict) -> int | None:
    try:
        return append_application_row(user_id, application)
    except Exception:
        return None


@router.get("")
async def list_applications(status: str | None = None, current_user=Depends(get_current_user)):
    user_id = current_user.id
    q = _supabase.table("applications").select("*").eq("user_id", user_id)
    if status:
        q = q.eq("status", status)
    result = q.order("created_at", desc=True).execute()
    return {"applications": result.data}


@router.patch("/{application_id}/status")
async def update_status(
    application_id: str,
    body: ApplicationStatusUpdate,
    current_user=Depends(get_current_user),
):
    user_id = current_user.id
    check = (
        _supabase.table("applications")
        .select("id")
        .eq("id", application_id)
        .eq("user_id", user_id)
        .single()
        .execute()
    )
    if not check.data:
        raise HTTPException(status_code=404, detail="Application not found")

    _supabase.table("applications").update({"status": body.status}).eq("id", application_id).execute()
    return {"message": "Status updated"}
