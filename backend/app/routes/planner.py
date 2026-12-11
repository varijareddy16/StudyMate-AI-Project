"""
Planner routes — Phase 6

POST   /planner/tasks          — create a task (structured or NL)
GET    /planner/tasks          — list tasks (filterable)
PATCH  /planner/tasks/{id}     — update a task
DELETE /planner/tasks/{id}     — delete a task
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.agents.planner.planner_agent import (
    create_task,
    delete_task,
    get_tasks,
    parse_task_from_text,
    update_task,
)
from app.middleware.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/planner", tags=["planner"])


class CreateTaskRequest(BaseModel):
    # Either supply structured fields OR a natural_language description
    natural_language: Optional[str] = None
    task: Optional[str] = None
    subject: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[str] = "medium"


class UpdateTaskRequest(BaseModel):
    task: Optional[str] = None
    subject: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[str] = None
    completed: Optional[bool] = None


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
async def create_task_route(
    body: CreateTaskRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Create a task from structured data or natural language."""
    if body.natural_language:
        try:
            task_data = parse_task_from_text(body.natural_language)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    elif body.task:
        task_data = {
            "task": body.task,
            "subject": body.subject,
            "description": body.description,
            "due_date": body.due_date,
            "priority": body.priority or "medium",
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either 'natural_language' or 'task' field",
        )

    try:
        created = create_task(task_data, user_id)
        return {"task": created, "message": f"Task '{created['task']}' created successfully"}
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/tasks")
async def list_tasks(
    completed: Optional[bool] = Query(None),
    subject: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """List tasks for the authenticated user with optional filters."""
    tasks = get_tasks(user_id, completed=completed, subject=subject, priority=priority)
    return {"tasks": tasks, "count": len(tasks)}


@router.patch("/tasks/{task_id}")
async def update_task_route(
    task_id: str,
    body: UpdateTaskRequest,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Update a task's fields."""
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    try:
        updated = update_task(task_id, updates, user_id)
        return {"task": updated, "message": "Task updated"}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.delete("/tasks/{task_id}")
async def delete_task_route(
    task_id: str,
    user_id: str = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete a task."""
    deleted = delete_task(task_id, user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return {"message": "Task deleted"}
