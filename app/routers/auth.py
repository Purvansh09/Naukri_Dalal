from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from supabase import create_client

from app.config import settings
from app.middleware.auth import get_current_user

router = APIRouter()
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


class SignupRequest(BaseModel):
    email: str
    password: str
    full_name: str = ""


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/signup")
async def signup(body: SignupRequest):
    try:
        res = _supabase.auth.sign_up(
            {
                "email": body.email,
                "password": body.password,
                "options": {"data": {"full_name": body.full_name}},
            }
        )
        _supabase.table("users").insert(
            {
                "id": res.user.id,
                "email": body.email,
                "full_name": body.full_name,
                "tier": "starter",
                "sub_active": False,
                "created_at": datetime.utcnow().isoformat(),
            }
        ).execute()
        return {"message": "Signup successful. Check your email to verify.", "user_id": res.user.id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/login")
async def login(body: LoginRequest):
    try:
        res = _supabase.auth.sign_in_with_password(
            {"email": body.email, "password": body.password}
        )
        return {
            "access_token": res.session.access_token,
            "refresh_token": res.session.refresh_token,
            "user_id": res.user.id,
        }
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid credentials")


@router.get("/google/login")
async def google_login():
    res = _supabase.auth.sign_in_with_oauth(
        {
            "provider": "google",
            "options": {"redirect_to": f"{settings.app_url}/auth/google/callback"},
        }
    )
    return RedirectResponse(res.url)


@router.get("/google/callback")
async def google_callback():
    # Supabase handles the PKCE/token exchange. The frontend receives the
    # session via the redirect URL fragment; this endpoint is a no-op landing page.
    return {"message": "OAuth flow handled by Supabase. Use the session token returned in the redirect."}


@router.post("/refresh")
async def refresh_token(refresh_token: str):
    try:
        res = _supabase.auth.refresh_session(refresh_token)
        return {
            "access_token": res.session.access_token,
            "refresh_token": res.session.refresh_token,
        }
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid refresh token")


@router.get("/me")
async def get_me(current_user=Depends(get_current_user)):
    row = (
        _supabase.table("users")
        .select("*")
        .eq("id", current_user.id)
        .single()
        .execute()
    )
    return row.data
