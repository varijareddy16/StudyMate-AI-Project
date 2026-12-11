"""
Planner Agent — Phase 6

Responsibilities:
- parse_task_from_text(text): uses Gemini to convert natural language into structured task data
- CRUD operations for timetable rows, scoped to user_id
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.core.gemini import call_gemini
from app.db.supabase_client import get_supabase_admin

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# NL → structured task
# ─────────────────────────────────────────────

_TASK_SYSTEM = """You are a study task parser for a student planner app.
Convert the user's natural-language description into a structured task.
Today's date/time (UTC): {now}

Return a JSON object with these fields:
{{
  "task": "short task title (required)",
  "subject": "subject area or null",
  "description": "expanded description or null",
  "due_date": "ISO 8601 datetime string (UTC) or null",
  "priority": "low|medium|high"
}}

Rules:
- If the user says "tomorrow", compute from today's date.
- If no time specified, default to 23:59:00 UTC of that day.
- If no due date mentioned, set due_date to null.
- If no priority mentioned, default to "medium".
- Keep the task title concise (under 10 words).
"""


def parse_task_from_text(text: str) -> Dict[str, Any]:
    """
    Convert natural-language task description to structured dict.
    Returns validated dict ready for DB insert.
    Raises ValueError if LLM returns invalid data.
    """
    now = datetime.now(timezone.utc).isoformat()
    system = _TASK_SYSTEM.format(now=now)

    result = call_gemini(text, system_instruction=system, json_mode=True)

    if not isinstance(result, dict):
        raise ValueError(f"Expected dict from Gemini, got {type(result)}")
    if not result.get("task"):
        raise ValueError("Gemini did not return a task title")

    # Validate priority
    priority = result.get("priority", "medium")
    if priority not in ("low", "medium", "high"):
        priority = "medium"
    result["priority"] = priority

    # Validate due_date
    due_date = result.get("due_date")
    if due_date:
        try:
            datetime.fromisoformat(due_date.replace("Z", "+00:00"))
        except ValueError:
            logger.warning("Invalid due_date from Gemini: %s — setting to None", due_date)
            result["due_date"] = None

    return result


# ─────────────────────────────────────────────
# CRUD helpers
# ─────────────────────────────────────────────

def create_task(task_data: Dict[str, Any], user_id: str) -> Dict[str, Any]:
    """Insert a task into timetable. Returns the created row."""
    client = get_supabase_admin()
    row = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "task": task_data["task"],
        "subject": task_data.get("subject"),
        "description": task_data.get("description"),
        "due_date": task_data.get("due_date"),
        "priority": task_data.get("priority", "medium"),
        "completed": False,
    }
    result = client.table("timetable").insert(row).execute()
    if hasattr(result, "error") and result.error:
        raise RuntimeError(f"DB insert error: {result.error}")
    return result.data[0] if result.data else row


def get_tasks(
    user_id: str,
    completed: Optional[bool] = None,
    subject: Optional[str] = None,
    priority: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieve tasks for a user with optional filters."""
    client = get_supabase_admin()
    query = client.table("timetable").select("*").eq("user_id", user_id)

    if completed is not None:
        query = query.eq("completed", completed)
    if subject:
        query = query.eq("subject", subject)
    if priority:
        query = query.eq("priority", priority)

    result = query.order("due_date", desc=False, nullsfirst=False).execute()
    return result.data or []


def update_task(task_id: str, updates: Dict[str, Any], user_id: str) -> Dict[str, Any]:
    """Update a task row. user_id check prevents cross-user edits."""
    client = get_supabase_admin()

    # Ensure we only touch rows belonging to this user
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()

    result = (
        client.table("timetable")
        .update(updates)
        .eq("id", task_id)
        .eq("user_id", user_id)
        .execute()
    )
    if hasattr(result, "error") and result.error:
        raise RuntimeError(f"DB update error: {result.error}")
    if not result.data:
        raise ValueError(f"Task {task_id} not found or access denied")
    return result.data[0]


def delete_task(task_id: str, user_id: str) -> bool:
    """Delete a task. Returns True if deleted."""
    client = get_supabase_admin()
    result = (
        client.table("timetable")
        .delete()
        .eq("id", task_id)
        .eq("user_id", user_id)
        .execute()
    )
    return bool(result.data)
