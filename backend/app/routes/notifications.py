"""
Notification routes — Phase 9

GET   /notifications            — list notifications + unread count
PATCH /notifications/{id}/read  — mark one as read
POST  /notifications/read-all   — mark all as read
"""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.agents.notification.notification_agent import (
    get_notifications,
    mark_all_read,
    mark_notification_read,
)
from app.middleware.auth import get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    unread_only: bool = Query(False),
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return notifications and unread count for the authenticated user."""
    return get_notifications(user_id, unread_only=unread_only)


@router.patch("/{notification_id}/read")
async def read_notification(
    notification_id: str,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Mark a single notification as read."""
    try:
        updated = mark_notification_read(notification_id, user_id)
        return {"notification": updated, "message": "Marked as read"}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/read-all")
async def read_all_notifications(
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Mark all notifications as read."""
    count = mark_all_read(user_id)
    return {"message": f"Marked {count} notification(s) as read", "count": count}
