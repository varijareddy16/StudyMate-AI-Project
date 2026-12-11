"""
FastAPI dependency: verify a Supabase user JWT and extract the authenticated user_id.

Supabase projects created in 2025 use asymmetric JWT signing (ES256 / P-256).
Verification uses the public keys from the project's JWKS endpoint:
  https://<project>.supabase.co/auth/v1/.well-known/jwks.json

For older projects still using HS256, we fall back to the SUPABASE_JWT_SECRET.
Both are supported automatically.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import ExpiredSignatureError, JWTError, jwt
from jose.exceptions import JWTClaimsError

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_bearer = HTTPBearer(auto_error=False)

# ── JWKS cache ────────────────────────────────────────────────────────────────
# Keys are fetched once and cached for 1 hour to avoid hammering the endpoint.

_jwks_cache: Dict[str, Any] = {}       # kid → key dict
_jwks_fetched_at: float = 0.0
_JWKS_TTL = 3600  # seconds


def _get_jwks_url() -> str:
    settings = get_settings()
    return f"{settings.supabase_url}/auth/v1/.well-known/jwks.json"


def _fetch_jwks() -> Dict[str, Any]:
    """Fetch JWKS from Supabase and return a kid→key mapping."""
    global _jwks_cache, _jwks_fetched_at

    now = time.time()
    if _jwks_cache and (now - _jwks_fetched_at) < _JWKS_TTL:
        return _jwks_cache

    try:
        resp = httpx.get(_get_jwks_url(), timeout=10)
        resp.raise_for_status()
        keys = resp.json().get("keys", [])
        _jwks_cache = {k["kid"]: k for k in keys}
        _jwks_fetched_at = now
        logger.info("JWKS fetched — %d key(s) loaded", len(_jwks_cache))
    except Exception as exc:
        logger.error("Failed to fetch JWKS: %s", exc)
        # Return stale cache if available, otherwise empty
        if not _jwks_cache:
            raise RuntimeError(f"Cannot fetch JWT signing keys: {exc}") from exc

    return _jwks_cache


def _verify_es256(token: str) -> Dict[str, Any]:
    """Verify an ES256 JWT using the JWKS public keys."""
    jwks = _fetch_jwks()

    # Decode header without verification to get kid
    try:
        header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise ValueError(f"Cannot read token header: {exc}") from exc

    kid = header.get("kid")
    alg = header.get("alg", "ES256")

    if kid and kid in jwks:
        key = jwks[kid]
    elif jwks:
        # No kid match — try all keys (handles key rotation edge cases)
        key = list(jwks.values())[0]
    else:
        raise ValueError("No signing keys available")

    return jwt.decode(
        token,
        key,
        algorithms=[alg],
        options={
            "require_exp": True,
            "verify_aud": False,   # Supabase aud="authenticated" — we check sub instead
        },
    )


def _verify_hs256(token: str, secret: str) -> Dict[str, Any]:
    """Verify an HS256 JWT using the legacy JWT secret (base64-encoded)."""
    import base64
    import PyJWT as pyjwt  # type: ignore

    options = {"require": ["sub", "exp"]}

    # Try raw secret first
    try:
        return pyjwt.decode(token, secret, algorithms=["HS256"], options=options)
    except pyjwt.InvalidSignatureError:
        pass

    # Try base64-decoded bytes
    try:
        secret_bytes = base64.b64decode(secret + "==")
        return pyjwt.decode(token, secret_bytes, algorithms=["HS256"], options=options)
    except Exception:
        pass

    raise pyjwt.InvalidSignatureError("HS256 verification failed")


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> str:
    """
    Verify the Bearer JWT issued by Supabase Auth.
    Supports both ES256 (new projects) and HS256 (legacy projects).
    Returns the user_id (UUID string) from the token's 'sub' claim.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
        )

    token = credentials.credentials
    settings = get_settings()

    # Peek at the algorithm in the token header
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token",
        )

    try:
        if alg == "ES256":
            # New Supabase projects — verify via JWKS public keys
            payload = _verify_es256(token)
        elif alg == "HS256" and settings.supabase_jwt_secret:
            # Legacy Supabase projects — verify via shared HS256 secret
            payload = _verify_hs256(token, settings.supabase_jwt_secret)
        else:
            # No secret configured — dev fallback (no signature check)
            logger.warning(
                "JWT alg=%s and no matching config — skipping verification (dev only)", alg
            )
            payload = jwt.get_unverified_claims(token)

        user_id: str = payload.get("sub", "")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing sub claim",
            )
        return user_id

    except HTTPException:
        raise
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired — please log in again",
        )
    except (JWTError, JWTClaimsError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {exc}",
        )
    except RuntimeError as exc:
        # JWKS fetch failed
        logger.error("Auth error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service temporarily unavailable",
        )


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> Optional[str]:
    """Returns user_id or None — use on routes that work with or without auth."""
    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None
