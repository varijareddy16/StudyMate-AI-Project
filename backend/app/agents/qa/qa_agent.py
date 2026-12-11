"""
Q&A Agent — Phase 8

Search priority:
1. Always search uploaded PDF chunks first (most relevant to the user's material)
2. If PDF context is thin (< 2 chunks) OR question needs current info → search the web too
3. If still no context at all → tell the user clearly instead of hallucinating

This means:
- Questions about uploaded docs  → PDF only (fast, grounded in their material)
- General study questions        → PDF + web (best of both)
- Current events / latest news   → PDF + web (web scrape for full content)
- No PDF uploaded, any question  → web search automatically
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.agents.browser.browser_agent import scrape_for_context, search_web
from app.agents.pdf.pdf_agent import search_chunks
from app.core.gemini import call_gemini

logger = logging.getLogger(__name__)

_QA_SYSTEM = """You are a helpful study assistant that answers questions based on the provided context.

Rules:
1. Answer primarily from the provided context below.
2. If the context contains enough information, use it directly.
3. If the context does not contain enough information to fully answer the question, say so clearly
   before giving any additional response.
4. Keep answers clear, accurate, and well-structured.
5. Use markdown formatting (bullet points, bold) where it improves readability.

Context:
{context}
"""

# Keywords that signal the question needs current/live web information
_CURRENT_INFO_KEYWORDS = [
    "current", "latest", "today", "recent", "news", "right now",
    "this year", "new research", "updated", "2024", "2025", "2026",
]

# Minimum number of PDF chunks before we consider PDF context "sufficient"
_MIN_PDF_CHUNKS = 2


def _needs_current_info(question: str) -> bool:
    """True if the question is asking for live/current information."""
    q = question.lower()
    return any(kw in q for kw in _CURRENT_INFO_KEYWORDS)


def answer_question(
    question: str,
    user_id: str,
    document_id: Optional[str] = None,
    use_web: bool = True,
) -> Dict[str, Any]:
    """
    Answer a question using the best available context.

    Strategy:
    - Always try PDF chunks first
    - Use web if: no/thin PDF context, OR question asks for current info
    - Full page scraping only when we need rich content (not just snippets)

    Returns:
        {
            "answer": str,
            "sources": [{"type": "pdf"|"web", "text": str, "url": str|None}],
            "has_context": bool,
            "used_web": bool,
        }
    """
    context_parts: List[str] = []
    sources: List[Dict[str, Any]] = []
    used_web = False

    # ── Step 1: PDF context ───────────────────────────────────────────────────
    chunks = search_chunks(question, user_id, document_id=document_id, top_k=5)
    for chunk in chunks:
        context_parts.append(chunk["text"])
        sources.append({
            "type": "pdf",
            "text": chunk["text"][:200] + "...",
            "url": None,
        })

    pdf_chunk_count = len(chunks)

    # ── Step 2: Web context ───────────────────────────────────────────────────
    # Trigger web search when:
    # a) use_web is enabled, AND any of:
    # b) No PDF chunks found at all
    # c) PDF context is thin (< _MIN_PDF_CHUNKS)
    # d) Question explicitly asks for current/live information

    should_search_web = use_web and (
        pdf_chunk_count == 0
        or pdf_chunk_count < _MIN_PDF_CHUNKS
        or _needs_current_info(question)
    )

    if should_search_web:
        logger.info(
            "QA web search triggered — pdf_chunks=%d, needs_current=%s",
            pdf_chunk_count,
            _needs_current_info(question),
        )
        # For current-info questions: scrape full pages (richer content)
        # For general questions with no PDF: snippets are usually sufficient
        if _needs_current_info(question):
            pages = scrape_for_context(question, top_n=2)
            for page in pages:
                content = page.get("content", "")
                if content:
                    context_parts.append(
                        f"[Web — {page.get('title', page['url'])}]\n{content}"
                    )
                    sources.append({
                        "type": "web",
                        "text": content[:200],
                        "url": page["url"],
                    })
            used_web = bool(pages)
        else:
            # General question with no/thin PDF — use search snippets
            # (saves Firecrawl credits; snippets are enough for most study questions)
            web = search_web(question, limit=4)
            if web["success"] and web["data"].get("results"):
                for item in web["data"]["results"]:
                    snippet = item.get("snippet", "")
                    if snippet:
                        context_parts.append(
                            f"[Web — {item.get('title', item['url'])}]\n{snippet}"
                        )
                        sources.append({
                            "type": "web",
                            "text": snippet[:200],
                            "url": item.get("url"),
                        })
                used_web = True

    # ── Step 3: Answer ────────────────────────────────────────────────────────
    if not context_parts:
        return {
            "answer": (
                "I couldn't find any relevant information to answer your question. "
                "Try uploading a study PDF or rephrase your question with more detail."
            ),
            "sources": [],
            "has_context": False,
            "used_web": used_web,
        }

    # Cap total context to avoid Gemini token limits
    combined_context = "\n\n---\n\n".join(context_parts[:10])
    if len(combined_context) > 14000:
        combined_context = combined_context[:14000]

    system = _QA_SYSTEM.format(context=combined_context)
    answer = call_gemini(question, system_instruction=system, json_mode=False)

    return {
        "answer": answer,
        "sources": sources,
        "has_context": True,
        "used_web": used_web,
    }
