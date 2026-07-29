from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user
from app.services.pdf_parser import parse_resume_pdf

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


class ResumeUpload(BaseModel):
    raw_json: dict


# ── Upload via JSON ──────────────────────────────────────────────────────────
@router.post("")
async def upload_resume(body: ResumeUpload, current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("base_resumes")
        .insert(
            {
                "user_id": user_id,
                "raw_json": body.raw_json,
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        .execute()
    )
    return {"message": "Resume uploaded successfully", "resume": result.data[0]}


# ── Upload via PDF ───────────────────────────────────────────────────────────
@router.post("/upload-pdf")
async def upload_resume_pdf(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
):
    user_id = current_user.id

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    pdf_bytes = await file.read()
    if len(pdf_bytes) > 5 * 1024 * 1024:  # 5MB limit
        raise HTTPException(status_code=400, detail="PDF too large. Max size is 5MB")

    try:
        parsed = parse_resume_pdf(user_id=user_id, pdf_bytes=pdf_bytes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse PDF: {str(e)}")

    result = (
        _supabase.table("base_resumes")
        .insert(
            {
                "user_id": user_id,
                "raw_json": parsed,
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        .execute()
    )

    return {
        "message": "PDF parsed and resume saved successfully",
        "parsed_resume": parsed,
        "resume_id": result.data[0]["id"],
    }


# ── List all resumes ─────────────────────────────────────────────────────────
@router.get("")
async def get_resumes(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("base_resumes")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return {"resumes": result.data}


# ── Get latest resume ────────────────────────────────────────────────────────
@router.get("/latest")
async def get_latest_resume(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("base_resumes")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="No resume found. Upload one first.")
    return result.data[0]


# ── Delete a resume ──────────────────────────────────────────────────────────
@router.delete("/{resume_id}")
async def delete_resume(resume_id: str, current_user=Depends(get_current_user)):
    user_id = current_user.id
    check = (
        _supabase.table("base_resumes")
        .select("id")
        .eq("id", resume_id)
        .eq("user_id", user_id)
        .single()
        .execute()
    )
    if not check.data:
        raise HTTPException(status_code=404, detail="Resume not found")

    _supabase.table("base_resumes").delete().eq("id", resume_id).execute()
    return {"message": "Resume deleted"}
