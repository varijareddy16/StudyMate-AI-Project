"""
Q&A routes — Phase 8

POST /qa/ask
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.agents.qa.qa_agent import answer_question
from app.middleware.auth import get_current_user

router = APIRouter(prefix="/qa", tags=["qa"])


class AskRequest(BaseModel):
    question: str
    document_id: Optional[str] = None
    use_web: bool = True


@router.post("/ask")
async def ask(
    body: AskRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Answer a question using retrieved PDF and/or web context."""
    if not body.question.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question cannot be empty")

    result = answer_question(
        question=body.question,
        user_id=user_id,
        document_id=body.document_id,
        use_web=body.use_web,
    )
    return result
