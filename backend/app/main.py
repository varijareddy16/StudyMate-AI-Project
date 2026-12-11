"""
StudyMate AI — FastAPI application entry point
"""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.logging_config import configure_logging

# Configure logging before importing anything else that logs
settings = get_settings()
configure_logging(debug=settings.debug)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# App instance
# ─────────────────────────────────────────────

app = FastAPI(
    title="StudyMate AI",
    description="AI-powered personal learning assistant",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─────────────────────────────────────────────
# CORS
# ─────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# Routers
# ─────────────────────────────────────────────

from app.routes.auth import router as auth_router
from app.routes.browser import router as browser_router
from app.routes.chat import router as chat_router
from app.routes.notifications import router as notifications_router
from app.routes.pdf import router as pdf_router
from app.routes.planner import router as planner_router
from app.routes.qa import router as qa_router
from app.routes.study import router as study_router

app.include_router(auth_router)
app.include_router(pdf_router)
app.include_router(browser_router)
app.include_router(planner_router)
app.include_router(study_router)
app.include_router(qa_router)
app.include_router(notifications_router)
app.include_router(chat_router)

# ─────────────────────────────────────────────
# Scheduler (Notification Agent)
# ─────────────────────────────────────────────

from apscheduler.schedulers.background import BackgroundScheduler
from app.agents.notification.notification_agent import run_notification_checks

_scheduler = BackgroundScheduler()


@app.on_event("startup")
async def startup_event() -> None:
    logger.info("StudyMate AI starting up — env=%s", settings.app_env)

    # Pre-warm the embedding model so the first QA/PDF request isn't slow
    try:
        import asyncio
        from app.agents.pdf.pdf_agent import _get_embedder
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _get_embedder)
        logger.info("Embedding model pre-warmed")
    except Exception as exc:
        logger.warning("Embedding pre-warm failed (non-fatal): %s", exc)

    interval = settings.notification_check_interval_minutes
    _scheduler.add_job(
        run_notification_checks,
        "interval",
        minutes=interval,
        id="notification_checks",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Notification scheduler started (every %d min)", interval)


@app.on_event("shutdown")
async def shutdown_event() -> None:
    _scheduler.shutdown(wait=False)
    logger.info("StudyMate AI shutting down")


# ─────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────

@app.get("/health", tags=["health"])
async def health() -> dict:
    return {
        "status": "ok",
        "version": "1.0.0",
        "env": settings.app_env,
        "supabase_configured": bool(settings.supabase_url),
        "gemini_configured": bool(settings.gemini_api_key),
        "firecrawl_configured": bool(settings.firecrawl_api_key),
    }


@app.get("/", include_in_schema=False)
async def root() -> dict:
    return {"message": "StudyMate AI API — visit /docs for the interactive API reference"}
