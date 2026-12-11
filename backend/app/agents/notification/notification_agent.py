"""
Notification Agent — Phase 9

APScheduler background job checks:
- Near-term deadlines (timetable rows due within 24 h)
- Missed study sessions (no session logged yesterday)
- Daily digest reminder

Prevents duplicate notifications via ref_id deduplication.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.db.supabase_client import get_supabase_admin

logger = logging.getLogger(__name__)

DEADLINE_LOOKAHEAD_HOURS = 24
MISSED_SESSION_NOTIFY_HOUR = 20  # 8 PM UTC — nudge if no session logged today


# ─────────────────────────────────────────────
# Core check (called by scheduler)
# ─────────────────────────────────────────────

def run_notification_checks() -> None:
    """
    Main entry point for the APScheduler job.
    Runs all notification checks for all users.
    """
    logger.info("Running notification checks")
    try:
        _check_upcoming_deadlines()
        _check_missed_sessions()
    except Exception as exc:
        logger.error("Notification check failed: %s", exc)


# ─────────────────────────────────────────────
# Deadline notifications
# ─────────────────────────────────────────────

def _check_upcoming_deadlines() -> None:
    client = get_supabase_admin()
    now = datetime.now(timezone.utc)
    cutoff = (now + timedelta(hours=DEADLINE_LOOKAHEAD_HOURS)).isoformat()

    # Find incomplete tasks due within the next 24 h
    result = (
        client.table("timetable")
        .select("id, user_id, task, due_date, subject")
        .eq("completed", False)
        .lte("due_date", cutoff)
        .gte("due_date", now.isoformat())
        .execute()
    )

    tasks = result.data or []
    for task in tasks:
        ref_id = f"deadline:{task['id']}"
        # Check if notification already exists for this task
        existing = (
            client.table("notifications")
            .select("id")
            .eq("ref_id", ref_id)
            .eq("user_id", task["user_id"])
            .execute()
        )
        if existing.data:
            continue  # Already notified

        due = task.get("due_date", "soon")
        if due:
            try:
                due_dt = datetime.fromisoformat(due.replace("Z", "+00:00"))
                hours_left = round((due_dt - now).total_seconds() / 3600, 1)
                due_str = f"in {hours_left} hours"
            except ValueError:
                due_str = "soon"
        else:
            due_str = "soon"

        subject_part = f" ({task['subject']})" if task.get("subject") else ""
        message = f"⏰ Deadline approaching: '{task['task']}'{subject_part} is due {due_str}."

        _create_notification(task["user_id"], message, "deadline", ref_id)


# ─────────────────────────────────────────────
# Missed session notifications
# ─────────────────────────────────────────────

def _check_missed_sessions() -> None:
    client = get_supabase_admin()
    now = datetime.now(timezone.utc)

    # Only nudge after MISSED_SESSION_NOTIFY_HOUR UTC
    if now.hour < MISSED_SESSION_NOTIFY_HOUR:
        return

    today = date.today().isoformat()
    ref_id = f"missed_session:{today}"

    # Get all users who have ever had a study session
    all_users_result = (
        client.table("study_sessions")
        .select("user_id")
        .execute()
    )
    if not all_users_result.data:
        return

    user_ids = list({row["user_id"] for row in all_users_result.data})

    for user_id in user_ids:
        user_ref = f"{ref_id}:{user_id}"
        # Already notified today?
        existing = (
            client.table("notifications")
            .select("id")
            .eq("ref_id", user_ref)
            .eq("user_id", user_id)
            .execute()
        )
        if existing.data:
            continue

        # Did they study today?
        today_sessions = (
            client.table("study_sessions")
            .select("id")
            .eq("user_id", user_id)
            .eq("session_date", today)
            .execute()
        )
        if today_sessions.data:
            continue  # Studied today — no nudge needed

        message = "📚 You haven't logged any study time today. Keep your streak alive — even 20 minutes counts!"
        _create_notification(user_id, message, "missed_session", user_ref)


# ─────────────────────────────────────────────
# Notification CRUD
# ─────────────────────────────────────────────

def _create_notification(
    user_id: str, message: str, ntype: str, ref_id: Optional[str] = None
) -> Dict[str, Any]:
    client = get_supabase_admin()
    row = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "message": message,
        "type": ntype,
        "is_read": False,
        "ref_id": ref_id,
    }
    result = client.table("notifications").insert(row).execute()
    return result.data[0] if result.data else row


def get_notifications(user_id: str, unread_only: bool = False) -> Dict[str, Any]:
    """Retrieve notifications for a user with unread count."""
    client = get_supabase_admin()
    query = (
        client.table("notifications")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(50)
    )
    if unread_only:
        query = query.eq("is_read", False)

    result = query.execute()
    notifications = result.data or []

    # Unread count (always compute separately for accuracy)
    unread_result = (
        client.table("notifications")
        .select("id")
        .eq("user_id", user_id)
        .eq("is_read", False)
        .execute()
    )
    unread_count = len(unread_result.data or [])

    return {"notifications": notifications, "unread_count": unread_count}


def mark_notification_read(notification_id: str, user_id: str) -> Dict[str, Any]:
    client = get_supabase_admin()
    result = (
        client.table("notifications")
        .update({"is_read": True})
        .eq("id", notification_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not result.data:
        raise ValueError(f"Notification {notification_id} not found or access denied")
    return result.data[0]


def mark_all_read(user_id: str) -> int:
    """Mark all unread notifications as read. Returns count updated."""
    client = get_supabase_admin()
    result = (
        client.table("notifications")
        .update({"is_read": True})
        .eq("user_id", user_id)
        .eq("is_read", False)
        .execute()
    )
    return len(result.data or [])
