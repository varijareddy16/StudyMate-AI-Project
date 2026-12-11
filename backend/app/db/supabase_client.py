"""
Supabase client factory — compatible with both new (sb_publishable_ / sb_secret_)
and legacy (eyJ... JWT) key formats.

Two clients are provided:
- get_supabase()       — publishable/anon key, respects RLS
- get_supabase_admin() — secret/service-role key, bypasses RLS (server-only)
"""

from __future__ import annotations

import logging
from functools import lru_cache

from supabase import Client, create_client
from supabase.lib.client_options import ClientOptions

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _make_client(url: str, key: str) -> Client:
    """
    Create a Supabase client. Works with both new short keys (sb_publishable_xxx /
    sb_secret_xxx) and legacy long JWT keys (eyJ...).
    """
    return create_client(url, key)


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    """Publishable (anon) key client — respects Row Level Security."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_key:
        logger.warning("SUPABASE_URL or SUPABASE_KEY not configured")
    return _make_client(settings.supabase_url, settings.supabase_key)


@lru_cache(maxsize=1)
def get_supabase_admin() -> Client:
    """Secret (service-role) key client — bypasses RLS. Never expose to frontend."""
    settings = get_settings()
    if not settings.supabase_service_role_key:
        logger.warning("SUPABASE_SERVICE_ROLE_KEY not configured — falling back to publishable key")
        return get_supabase()
    return _make_client(settings.supabase_url, settings.supabase_service_role_key)
