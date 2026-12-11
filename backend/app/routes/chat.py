"""
Orchestrator chat route — Phase 10

POST /chat
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.middleware.auth import get_current_user
from app.orchestrator.orchestrator import process_chat

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str


@router.post("")
async def chat(
    body: ChatRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Main AI chat endpoint. Routes to one or more agents via the Orchestrator.
    """
    if not body.message.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message cannot be empty")

    result = process_chat(message=body.message, user_id=user_id)
    return result
