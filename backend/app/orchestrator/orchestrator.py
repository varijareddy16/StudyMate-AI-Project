"""
Orchestrator Agent — Phase 10

POST /chat entry point.
1. Classify intent via Gemini (json_mode=True)
2. Route to one or more agents
3. Merge responses
4. Keyword fallback on low confidence
5. Q&A agent as last resort
6. Individual agent failures don't crash /chat
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from typing import Any, Dict, List, Optional

from app.core.gemini import call_gemini

logger = logging.getLogger(__name__)

# Confidence threshold below which keyword fallback kicks in
CONFIDENCE_THRESHOLD = 0.6

_CLASSIFY_SYSTEM = """You are an intent classifier for a student study assistant application.

Available agents:
- "planner"      : managing study tasks, deadlines, schedules, timetable
- "study"        : generating quizzes, flashcards, study tips, tracking progress
- "pdf"          : uploading, managing, or asking about uploaded documents/PDFs
- "browser"      : searching the web, finding resources, researching topics online
- "qa"           : answering questions, explaining concepts, discussing study material
- "notification" : viewing notifications, reminders, alerts

Classify the user's message into one or more agents.
Return a JSON object:
{
  "agents": ["agent1", "agent2"],
  "confidence": 0.95,
  "reasoning": "brief explanation"
}

Rules:
- agents must be a non-empty list of agent names from the list above
- confidence must be a float between 0.0 and 1.0
- Use multiple agents when the query spans multiple domains
- When in doubt, include "qa" as a fallback
"""

# Keyword-based fallback mapping
_KEYWORD_MAP = {
    "planner": ["plan", "task", "schedule", "deadline", "due", "timetable", "reminder", "todo", "assignment"],
    "study": ["quiz", "flashcard", "test", "practice", "study", "learn", "revise", "revision", "exam"],
    "pdf": ["pdf", "document", "upload", "file", "attachment", "chapter", "textbook"],
    "browser": ["search", "find online", "look up", "web", "internet", "resource", "article", "website"],
    "notification": ["notification", "alert", "remind", "unread", "badge"],
    "qa": ["what", "how", "why", "explain", "describe", "define", "tell me", "help"],
}


def _classify_intent(message: str) -> Dict[str, Any]:
    """Use Gemini to classify intent. Returns {"agents": [...], "confidence": float}."""
    try:
        result = call_gemini(message, system_instruction=_CLASSIFY_SYSTEM, json_mode=True)
        if isinstance(result, dict) and "agents" in result:
            # Validate agent names
            valid_agents = {"planner", "study", "pdf", "browser", "qa", "notification"}
            agents = [a for a in result.get("agents", []) if a in valid_agents]
            if agents:
                return {
                    "agents": agents,
                    "confidence": float(result.get("confidence", 0.8)),
                }
    except Exception as exc:
        logger.warning("Intent classification failed: %s", exc)

    return {"agents": [], "confidence": 0.0}


def _keyword_fallback(message: str) -> List[str]:
    """Return agents based on keyword matching."""
    msg_lower = message.lower()
    matched = []
    for agent, keywords in _KEYWORD_MAP.items():
        if any(kw in msg_lower for kw in keywords):
            matched.append(agent)

    return matched if matched else ["qa"]


def _run_agent(agent: str, message: str, user_id: str, context: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Execute a single agent and return its result.
    Returns {"agent": str, "result": Any, "error": str|None}
    """
    ctx = context or {}
    try:
        if agent == "planner":
            from app.agents.planner.planner_agent import get_tasks, parse_task_from_text, create_task
            # Determine if this is create vs. retrieve
            msg_lower = message.lower()
            if any(kw in msg_lower for kw in ["add", "create", "schedule", "remind me", "set", "new task"]):
                parsed = parse_task_from_text(message)
                task = create_task(parsed, user_id)
                return {
                    "agent": "planner",
                    "result": {
                        "action": "created",
                        "task": task,
                        "message": f"Task '{task['task']}' created successfully.",
                    },
                    "error": None,
                }
            else:
                tasks = get_tasks(user_id, completed=False)
                return {
                    "agent": "planner",
                    "result": {
                        "action": "list",
                        "tasks": tasks,
                        "message": f"You have {len(tasks)} pending task(s).",
                    },
                    "error": None,
                }

        elif agent == "study":
            from app.agents.study.study_agent import generate_quiz, get_dashboard
            msg_lower = message.lower()
            if any(kw in msg_lower for kw in ["quiz", "test", "question"]):
                # Extract subject from message via Gemini
                subject_result = call_gemini(
                    f"Extract the subject or topic from: '{message}'. Reply with just the subject name.",
                    json_mode=False,
                )
                subject = subject_result.strip() or "General"
                quiz = generate_quiz(subject, user_id, num_questions=5)
                return {"agent": "study", "result": quiz, "error": None}
            else:
                dashboard = get_dashboard(user_id)
                return {"agent": "study", "result": dashboard, "error": None}

        elif agent == "pdf":
            return {
                "agent": "pdf",
                "result": {
                    "message": "To work with documents, please use the Documents section to upload a PDF file. Once uploaded, you can ask questions about its content."
                },
                "error": None,
            }

        elif agent == "browser":
            from app.agents.browser.browser_agent import fetch_content
            web_result = fetch_content(message)
            return {"agent": "browser", "result": web_result, "error": None}

        elif agent == "notification":
            from app.agents.notification.notification_agent import get_notifications
            notif_data = get_notifications(user_id)
            return {"agent": "notification", "result": notif_data, "error": None}

        elif agent == "qa":
            from app.agents.qa.qa_agent import answer_question
            answer = answer_question(message, user_id)
            return {"agent": "qa", "result": answer, "error": None}

        else:
            return {"agent": agent, "result": None, "error": f"Unknown agent: {agent}"}

    except Exception as exc:
        logger.error("Agent '%s' raised an exception: %s", agent, exc)
        return {"agent": agent, "result": None, "error": str(exc)}


def _merge_responses(agent_results: List[Dict[str, Any]], original_message: str) -> str:
    """
    Combine agent results into a clean, structured plain-text / markdown response.
    Every path returns a human-readable string — never a raw dict or object repr.
    """
    successful = [r for r in agent_results if r["error"] is None and r["result"] is not None]
    failed     = [r for r in agent_results if r["error"] is not None]

    if not successful:
        errors = [r["error"] for r in failed if r["error"]]
        return "I ran into a problem processing your request. " + " ".join(errors)

    # ── Single agent ─────────────────────────────────────────────────────────
    if len(successful) == 1:
        result = successful[0]["result"]
        agent  = successful[0]["agent"]
        return _format_single(agent, result)

    # ── Multiple agents — synthesise with Gemini ─────────────────────────────
    parts = []
    for r in successful:
        formatted = _format_single(r["agent"], r["result"])
        parts.append(f"[{r['agent'].upper()}]\n{formatted}")

    synthesis_prompt = (
        f"The student asked: \"{original_message}\"\n\n"
        f"Multiple study assistant agents returned the following:\n\n"
        + "\n\n".join(parts)
        + "\n\nWrite a single, well-structured response that combines all of this "
        "information naturally. Use markdown headings and bullet points where helpful. "
        "Be conversational and concise."
    )
    try:
        return call_gemini(synthesis_prompt, json_mode=False)
    except Exception:
        return "\n\n".join(parts)


def _format_single(agent: str, result: Any) -> str:
    """Convert a single agent result dict into a readable markdown string."""

    if agent == "qa":
        answer = result.get("answer", "")
        sources = result.get("sources", [])
        has_ctx = result.get("has_context", False)
        used_web = result.get("used_web", False)
        if not has_ctx or not answer:
            return (
                "I couldn't find enough information to answer that. "
                "Try uploading a relevant PDF or rephrasing your question."
            )
        text = answer
        # Show web sources if web was used
        web_sources = [s for s in sources if s.get("type") == "web" and s.get("url")]
        if web_sources:
            text += "\n\n**Web sources:**\n" + "\n".join(
                f"- [{s.get('url', '')}]({s.get('url', '')})" for s in web_sources[:3]
            )
        elif used_web:
            text += "\n\n_Sources: web search_"
        return text

    elif agent == "planner":
        action = result.get("action")
        if action == "created":
            task = result.get("task", {})
            lines = [f"✅ Task created: **{task.get('task', '')}**"]
            if task.get("subject"):
                lines.append(f"- Subject: {task['subject']}")
            if task.get("due_date"):
                from datetime import datetime, timezone
                try:
                    dt = datetime.fromisoformat(task["due_date"].replace("Z", "+00:00"))
                    lines.append(f"- Due: {dt.strftime('%d %b %Y, %H:%M')}")
                except Exception:
                    lines.append(f"- Due: {task['due_date']}")
            if task.get("priority"):
                lines.append(f"- Priority: {task['priority'].capitalize()}")
            return "\n".join(lines)
        elif action == "list":
            tasks = result.get("tasks", [])
            if not tasks:
                return "You have no pending tasks. Use the Planner to add some!"
            lines = [f"📋 You have **{len(tasks)}** pending task(s):\n"]
            for t in tasks[:8]:
                due = ""
                if t.get("due_date"):
                    try:
                        from datetime import datetime
                        dt = datetime.fromisoformat(t["due_date"].replace("Z", "+00:00"))
                        due = f" _(due {dt.strftime('%d %b')})_"
                    except Exception:
                        due = f" _(due {t['due_date'][:10]})_"
                priority_icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(t.get("priority", "medium"), "🟡")
                lines.append(f"{priority_icon} **{t['task']}**{due}")
            if len(tasks) > 8:
                lines.append(f"\n_...and {len(tasks) - 8} more. See the Planner for the full list._")
            return "\n".join(lines)
        return result.get("message", str(result))

    elif agent == "study":
        if "questions" in result:
            q_count = len(result.get("questions", []))
            subject = result.get("subject", "")
            topic = result.get("topic", "")
            grounded = result.get("grounded", False)
            topic_str = f" on **{topic}**" if topic else ""
            src = " (based on your document)" if grounded else ""
            return (
                f"📝 Generated a **{q_count}-question quiz** on **{subject}**{topic_str}{src}.\n\n"
                f"Head over to the **Study & Quizzes** section to take it!"
            )
        elif "study_streak" in result:
            streak  = result.get("study_streak", 0)
            perf    = result.get("quiz_performance", 0)
            today   = result.get("daily_learning_time", 0)
            goal    = result.get("today_goal", 120)
            weak    = result.get("weak_topics", [])
            lines   = [
                f"📊 **Your Study Dashboard**\n",
                f"- 🔥 Study streak: **{streak} day(s)**",
                f"- 🎯 Avg quiz score: **{perf}%**",
                f"- ⏱ Today's study time: **{today} / {goal} min**",
            ]
            if weak:
                topic_names = ", ".join(w["topic"] for w in weak[:3])
                lines.append(f"- ⚠️ Weak topics: {topic_names}")
            return "\n".join(lines)
        elif result.get("message"):
            return result["message"]
        return "Check the **Study** section for your learning details."

    elif agent == "browser":
        if not result.get("success"):
            return f"Web search failed: {result.get('error', 'unknown error')}."
        data = result.get("data") or {}
        if data.get("type") == "search":
            items = data.get("results", [])[:5]
            if not items:
                return "No web results found for that query."
            lines = ["🌐 **Web results:**\n"]
            for item in items:
                title   = item.get("title") or item.get("url", "")
                url     = item.get("url", "")
                snippet = item.get("snippet", "")
                lines.append(f"**[{title}]({url})**")
                if snippet:
                    lines.append(f"{snippet}\n")
            return "\n".join(lines)
        elif data.get("type") == "scrape":
            content = (data.get("content") or "")[:1500]
            url = data.get("url", "")
            return f"🌐 **Scraped:** {url}\n\n{content}"
        return "No results returned."

    elif agent == "notification":
        count = result.get("unread_count", 0)
        notifications = result.get("notifications", [])
        if count == 0:
            return "🔔 You have no unread notifications."
        lines = [f"🔔 You have **{count} unread notification(s)**:\n"]
        for n in notifications[:5]:
            if not n.get("is_read"):
                lines.append(f"- {n['message']}")
        if count > 5:
            lines.append(f"\n_See the Notifications page for all {count}._")
        return "\n".join(lines)

    elif agent == "pdf":
        return result.get("message", "Visit the **Documents** section to upload and manage PDFs.")

    else:
        # Fallback — never expose a raw dict
        if isinstance(result, str):
            return result
        if isinstance(result, dict) and result.get("message"):
            return result["message"]
        return "I processed your request. Check the relevant section for details."


def process_chat(message: str, user_id: str) -> Dict[str, Any]:
    """
    Main orchestrator entry point.
    Returns {"response": str, "agents_used": [...], "agent_results": [...]}
    """
    # 1. Classify intent
    classification = _classify_intent(message)
    agents = classification["agents"]
    confidence = classification["confidence"]

    # 2. Keyword fallback on low confidence or empty classification
    if not agents or confidence < CONFIDENCE_THRESHOLD:
        logger.info("Low confidence (%.2f) — using keyword fallback", confidence)
        agents = _keyword_fallback(message)

    # Ensure qa is always available as final fallback
    if not agents:
        agents = ["qa"]

    logger.info("Routing to agents: %s (confidence=%.2f)", agents, confidence)

    # 3. Execute agents
    results = [_run_agent(agent, message, user_id) for agent in agents]

    # 4. If all agents failed, try qa as last resort
    if all(r["error"] is not None for r in results) and "qa" not in agents:
        logger.info("All agents failed — falling back to Q&A agent")
        results.append(_run_agent("qa", message, user_id))
        agents.append("qa")

    # 5. Merge responses
    response = _merge_responses(results, message)

    return {
        "response": response,
        "agents_used": agents,
        "confidence": confidence,
        "agent_results": results,
    }
