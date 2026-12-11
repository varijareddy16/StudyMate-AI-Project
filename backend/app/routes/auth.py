"""
Auth routes — Phase 2

POST /auth/signup
POST /auth/login
GET  /auth/me  (protected — returns current user info)
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr

from app.db.supabase_client import get_supabase
from app.middleware.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


class SignUpRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str = ""


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/signup", status_code=status.HTTP_201_CREATED)
async def signup(body: SignUpRequest) -> Dict[str, Any]:
    """Create a new account via Supabase Auth."""
    client = get_supabase()
    try:
        result = client.auth.sign_up(
            {
                "email": body.email,
                "password": body.password,
                "options": {"data": {"full_name": body.full_name}},
            }
        )
        if result.user is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Signup failed — check your email for a confirmation link or try a different email.",
            )
        return {
            "message": "Account created. Check your email to confirm your address.",
            "user_id": result.user.id,
            "email": result.user.email,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Signup error: %s", exc)
        # Surface Supabase error messages (e.g. "Email already registered")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/login")
async def login(body: LoginRequest) -> Dict[str, Any]:
    """Authenticate and return a Supabase JWT."""
    client = get_supabase()
    try:
        result = client.auth.sign_in_with_password(
            {"email": body.email, "password": body.password}
        )
        if result.session is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )
        session = result.session
        user = result.user
        return {
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "token_type": "bearer",
            "expires_in": session.expires_in,
            "user": {
                "id": user.id,
                "email": user.email,
                "full_name": user.user_metadata.get("full_name", "") if user.user_metadata else "",
            },
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Login error: %s", exc)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication failed")


@router.get("/me")
async def get_me(user_id: str = Depends(get_current_user)) -> Dict[str, Any]:
    """Return the authenticated user's profile."""
    client = get_supabase()
    try:
        # Fetch user metadata from Supabase Auth admin
        from app.db.supabase_client import get_supabase_admin
        admin = get_supabase_admin()
        user_resp = admin.auth.admin.get_user_by_id(user_id)
        user = user_resp.user
        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.user_metadata.get("full_name", "") if user.user_metadata else "",
            "created_at": str(user.created_at),
        }
    except Exception as exc:
        logger.error("get_me error: %s", exc)
        return {"id": user_id, "email": "", "full_name": ""}


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/refresh")
async def refresh_token(body: RefreshRequest) -> Dict[str, Any]:
    """Exchange a refresh token for a new access token."""
    client = get_supabase()
    try:
        result = client.auth.refresh_session(body.refresh_token)
        if result.session is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
        return {
            "access_token": result.session.access_token,
            "refresh_token": result.session.refresh_token,
            "expires_in": result.session.expires_in,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))
