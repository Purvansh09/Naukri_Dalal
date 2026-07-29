from collections import defaultdict

from fastapi import APIRouter, Depends
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


@router.get("/funnel")
async def funnel(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = _supabase.table("applications").select("status").eq("user_id", user_id).execute()

    counts: dict[str, int] = defaultdict(int)
    for row in result.data:
        counts[row["status"]] += 1

    return {
        "total": len(result.data),
        "applied": counts["applied"],
        "borderline": counts["borderline"],
        "skipped": counts["skipped"],
        "manual_required": counts["manual_required"],
        "pending": counts["pending"],
    }


@router.get("/resume-performance")
async def resume_performance(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("applications")
        .select("relevance_score, status")
        .eq("user_id", user_id)
        .not_.is_("relevance_score", "null")
        .execute()
    )

    scores = [r["relevance_score"] for r in result.data if r["relevance_score"] is not None]
    avg = round(sum(scores) / len(scores), 1) if scores else 0

    return {
        "average_relevance_score": avg,
        "total_scored": len(scores),
        "score_distribution": {
            "high_75_plus": sum(1 for s in scores if s >= 75),
            "borderline_55_74": sum(1 for s in scores if 55 <= s < 75),
            "low_under_55": sum(1 for s in scores if s < 55),
        },
    }


@router.get("/role-performance")
async def role_performance(current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("applications")
        .select("role, status, relevance_score")
        .eq("user_id", user_id)
        .execute()
    )

    by_role: dict = defaultdict(lambda: {"count": 0, "applied": 0, "scores": []})
    for row in result.data:
        role = row["role"]
        by_role[role]["count"] += 1
        if row["status"] == "applied":
            by_role[role]["applied"] += 1
        if row.get("relevance_score") is not None:
            by_role[role]["scores"].append(row["relevance_score"])

    return {
        role: {
            "total": data["count"],
            "applied": data["applied"],
            "avg_score": round(sum(data["scores"]) / len(data["scores"]), 1) if data["scores"] else 0,
        }
        for role, data in by_role.items()
    }


@router.get("/activity-feed")
async def activity_feed(limit: int = 20, current_user=Depends(get_current_user)):
    user_id = current_user.id
    result = (
        _supabase.table("applications")
        .select("company, role, status, relevance_score, applied_date, created_at")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return {"activities": result.data}
