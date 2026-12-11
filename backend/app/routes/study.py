"""
Study routes — Phase 7

POST /study/generate-quiz
POST /study/generate-flashcards
POST /study/save-quiz-result
GET  /study/dashboard
POST /study/log-session
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.agents.study.study_agent import (
    generate_flashcards,
    generate_quiz,
    get_dashboard,
    save_quiz_result,
)
from app.db.supabase_client import get_supabase_admin
from app.middleware.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/study", tags=["study"])


class QuizRequest(BaseModel):
    subject: str
    topic: Optional[str] = None
    document_id: Optional[str] = None
    num_questions: int = 5


class FlashcardRequest(BaseModel):
    subject: str
    topic: Optional[str] = None
    document_id: Optional[str] = None
    num_cards: int = 10


class QuizResultRequest(BaseModel):
    subject: str
    topic: Optional[str] = None
    score: float
    total_questions: int
    correct_questions: int


class LogSessionRequest(BaseModel):
    subject: Optional[str] = None
    duration_minutes: int


@router.post("/generate-quiz")
async def generate_quiz_route(
    body: QuizRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Generate a multiple-choice quiz."""
    try:
        result = generate_quiz(
            subject=body.subject,
            user_id=user_id,
            topic=body.topic,
            document_id=body.document_id,
            num_questions=body.num_questions,
        )
        return result
    except Exception as exc:
        logger.error("Quiz generation error: %s", exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/generate-flashcards")
async def generate_flashcards_route(
    body: FlashcardRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Generate flashcards for a subject/topic."""
    try:
        result = generate_flashcards(
            subject=body.subject,
            user_id=user_id,
            topic=body.topic,
            document_id=body.document_id,
            num_cards=body.num_cards,
        )
        return result
    except Exception as exc:
        logger.error("Flashcard generation error: %s", exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/save-quiz-result", status_code=status.HTTP_201_CREATED)
async def save_quiz_result_route(
    body: QuizResultRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Persist a completed quiz result."""
    try:
        result = save_quiz_result(
            user_id=user_id,
            subject=body.subject,
            topic=body.topic,
            score=body.score,
            total_q=body.total_questions,
            correct_q=body.correct_questions,
        )
        return {"result": result, "message": "Quiz result saved"}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/dashboard")
async def study_dashboard(
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return the full study dashboard for a user."""
    try:
        return get_dashboard(user_id)
    except Exception as exc:
        logger.error("Dashboard error: %s", exc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.post("/log-session", status_code=status.HTTP_201_CREATED)
async def log_study_session(
    body: LogSessionRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Log a study session for streak and time tracking."""
    from datetime import date
    client = get_supabase_admin()
    row = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "subject": body.subject,
        "duration_min": body.duration_minutes,
        "session_date": date.today().isoformat(),
    }
    result = client.table("study_sessions").insert(row).execute()
    if hasattr(result, "error") and result.error:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(result.error))
    return {"message": f"Logged {body.duration_minutes} minute(s) of study", "session": result.data[0] if result.data else row}
