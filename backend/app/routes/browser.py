"""
Browser routes — Phase 5

POST /browser/search  — search or scrape via Firecrawl
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.agents.browser.browser_agent import fetch_content
from app.middleware.auth import get_current_user

router = APIRouter(prefix="/browser", tags=["browser"])


class SearchRequest(BaseModel):
    query: str  # Can be a URL or a plain search query


@router.post("/search")
async def browser_search(
    body: SearchRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Search the web or scrape a URL using Firecrawl."""
    return fetch_content(body.query)
