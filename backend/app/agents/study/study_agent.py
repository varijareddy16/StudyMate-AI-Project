"""
Study Agent — Phase 7

Responsibilities:
- generate_quiz(subject, topic, user_id, document_id=None, num_questions=5)
- generate_flashcards(subject, topic, user_id, document_id=None, num_cards=10)
- get_dashboard(user_id) → subjects, weak_topics, quiz_performance, study_streak, etc.
- save_quiz_result(user_id, subject, topic, score, total_q, correct_q)
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.agents.pdf.pdf_agent import search_chunks
from app.core.gemini import call_gemini
from app.db.supabase_client import get_supabase_admin

logger = logging.getLogger(__name__)

# Weak topic threshold: average score below this % is "weak"
WEAK_TOPIC_THRESHOLD = 60.0


# ─────────────────────────────────────────────
# Quiz generation
# ─────────────────────────────────────────────

_QUIZ_SYSTEM = """You are an expert tutor creating multiple-choice quiz questions.
Generate exactly {num_q} multiple-choice questions about {subject}{topic_part}.

{context_section}

Return a JSON array where each element has:
{{
  "question": "the question text",
  "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
  "correct_answer": "A",
  "explanation": "brief explanation of why this is correct"
}}

Rules:
- If context is provided, base questions strictly on that content.
- If no context, generate educationally sound questions on the topic.
- Questions must be clear and unambiguous.
- Distractors must be plausible but clearly wrong.
- Do NOT include questions you cannot answer accurately.
"""


def generate_quiz(
    subject: str,
    user_id: str,
    topic: Optional[str] = None,
    document_id: Optional[str] = None,
    num_questions: int = 5,
) -> Dict[str, Any]:
    """
    Generate a quiz. If document_id is given, grounds questions in PDF chunks.
    Returns {"questions": [...], "subject": str, "topic": str|None, "grounded": bool}
    """
    context = ""
    grounded = False

    if document_id:
        query = f"{subject} {topic or ''}".strip()
        chunks = search_chunks(query, user_id, document_id=document_id, top_k=6)
        if chunks:
            context = "\n\n".join(c["text"] for c in chunks)
            grounded = True
        else:
            logger.info("No chunks found for quiz generation (doc %s) — using general knowledge", document_id)

    if not context and not document_id:
        # Use search snippets as lightweight context for quiz generation
        from app.agents.browser.browser_agent import search_web
        web = search_web(f"{subject} {topic or ''} study material", limit=3)
        if web["success"] and web["data"].get("results"):
            snippets = [r["snippet"] for r in web["data"]["results"] if r.get("snippet")]
            if snippets:
                context = "\n\n".join(snippets)

    topic_part = f" specifically on '{topic}'" if topic else ""
    context_section = (
        f"Use the following study material as the basis for your questions:\n\n{context[:4000]}"
        if context
        else "Generate questions from your knowledge of this subject."
    )

    prompt = _QUIZ_SYSTEM.format(
        num_q=num_questions,
        subject=subject,
        topic_part=topic_part,
        context_section=context_section,
    )

    result = call_gemini(prompt, json_mode=True)

    if isinstance(result, list):
        questions = result
    elif isinstance(result, dict) and "questions" in result:
        questions = result["questions"]
    else:
        logger.warning("Unexpected quiz format from Gemini: %s", type(result))
        questions = []

    if not questions:
        return {
            "questions": [],
            "subject": subject,
            "topic": topic,
            "grounded": grounded,
            "message": "Could not generate quiz questions for this topic. Please try a different subject or upload relevant study material.",
        }

    return {"questions": questions[:num_questions], "subject": subject, "topic": topic, "grounded": grounded}


# ─────────────────────────────────────────────
# Flashcard generation
# ─────────────────────────────────────────────

_FLASHCARD_SYSTEM = """You are a study tutor creating flashcards for active recall.
Generate exactly {num_cards} flashcards about {subject}{topic_part}.

{context_section}

Return a JSON array where each element has:
{{
  "front": "question or term",
  "back": "answer or definition",
  "hint": "optional memory hint or null"
}}
"""


def generate_flashcards(
    subject: str,
    user_id: str,
    topic: Optional[str] = None,
    document_id: Optional[str] = None,
    num_cards: int = 10,
) -> Dict[str, Any]:
    """Generate flashcards, optionally grounded in PDF content."""
    context = ""

    if document_id:
        query = f"{subject} {topic or ''}".strip()
        chunks = search_chunks(query, user_id, document_id=document_id, top_k=8)
        if chunks:
            context = "\n\n".join(c["text"] for c in chunks)

    topic_part = f" on '{topic}'" if topic else ""
    context_section = (
        f"Use this study material:\n\n{context[:4000]}"
        if context
        else "Generate cards from your knowledge of this subject."
    )

    prompt = _FLASHCARD_SYSTEM.format(
        num_cards=num_cards,
        subject=subject,
        topic_part=topic_part,
        context_section=context_section,
    )

    result = call_gemini(prompt, json_mode=True)

    cards = result if isinstance(result, list) else result.get("flashcards", []) if isinstance(result, dict) else []
    return {"flashcards": cards[:num_cards], "subject": subject, "topic": topic}


# ─────────────────────────────────────────────
# Quiz result persistence
# ─────────────────────────────────────────────

def save_quiz_result(
    user_id: str,
    subject: str,
    score: float,
    total_q: int,
    correct_q: int,
    topic: Optional[str] = None,
) -> Dict[str, Any]:
    """Persist a quiz result to quiz_history."""
    client = get_supabase_admin()
    row = {
        "user_id": user_id,
        "subject": subject,
        "topic": topic,
        "score": round(score, 2),
        "total_q": total_q,
        "correct_q": correct_q,
    }
    result = client.table("quiz_history").insert(row).execute()
    if hasattr(result, "error") and result.error:
        raise RuntimeError(f"Failed to save quiz result: {result.error}")
    return result.data[0] if result.data else row


# ─────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────

def get_dashboard(user_id: str) -> Dict[str, Any]:
    """
    Aggregate all dashboard metrics for a user:
    - subjects (from subject_progress)
    - weak_topics (quiz scores < threshold)
    - quiz_performance (avg of last 10)
    - study_streak (consecutive days)
    - daily_learning_time (today's sessions)
    - today_goal (placeholder, configurable)
    """
    client = get_supabase_admin()

    # Subjects progress
    sp_result = client.table("subject_progress").select("*").eq("user_id", user_id).execute()
    subjects = sp_result.data or []

    # Quiz history (last 50)
    qh_result = (
        client.table("quiz_history")
        .select("*")
        .eq("user_id", user_id)
        .order("taken_at", desc=True)
        .limit(50)
        .execute()
    )
    quiz_history = qh_result.data or []

    # Average of last 10 quiz scores
    last_10 = quiz_history[:10]
    quiz_performance = (
        round(sum(q["score"] for q in last_10) / len(last_10), 1) if last_10 else 0.0
    )

    # Weak topics: topics where avg score < threshold
    topic_scores: Dict[str, List[float]] = {}
    for q in quiz_history:
        key = f"{q['subject']} — {q['topic']}" if q.get("topic") else q["subject"]
        topic_scores.setdefault(key, []).append(q["score"])

    weak_topics = [
        {"topic": topic, "avg_score": round(sum(scores) / len(scores), 1)}
        for topic, scores in topic_scores.items()
        if sum(scores) / len(scores) < WEAK_TOPIC_THRESHOLD
    ]

    # Study streak
    ss_result = (
        client.table("study_sessions")
        .select("session_date")
        .eq("user_id", user_id)
        .order("session_date", desc=True)
        .execute()
    )
    streak = _calculate_streak(ss_result.data or [])

    # Daily learning time (today)
    today = date.today().isoformat()
    today_result = (
        client.table("study_sessions")
        .select("duration_min")
        .eq("user_id", user_id)
        .eq("session_date", today)
        .execute()
    )
    daily_learning_time = sum(s["duration_min"] for s in (today_result.data or []))

    return {
        "subjects": subjects,
        "weak_topics": weak_topics,
        "quiz_performance": quiz_performance,
        "study_streak": streak,
        "daily_learning_time": daily_learning_time,
        "today_goal": 120,  # minutes — configurable per user in future
        "total_quizzes": len(quiz_history),
    }


def _calculate_streak(sessions: List[Dict[str, Any]]) -> int:
    """
    Calculate consecutive day streak from study_session rows.
    Sessions should be pre-ordered by session_date descending.
    """
    if not sessions:
        return 0

    unique_dates = sorted(
        {s["session_date"] if isinstance(s["session_date"], date) else date.fromisoformat(s["session_date"])
         for s in sessions},
        reverse=True,
    )

    today = date.today()
    streak = 0
    expected = today

    for d in unique_dates:
        if d == expected:
            streak += 1
            expected = expected - timedelta(days=1)
        elif d == expected + timedelta(days=1):
            # Allow today to have no session yet — start from yesterday
            expected = d - timedelta(days=1)
            streak += 1
        else:
            break

    return streak
