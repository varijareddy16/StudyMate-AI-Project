"""
Browser Agent — Firecrawl v2

Three public functions:

1. fetch_content(query_or_url)
   - URL   → scrape_url()  → full markdown of that page
   - Text  → search_web()  → titles + snippets (cheap, 1 credit/result)
   Consistent return: {"success": bool, "data": {...}, "error": str|None}

2. search_web(query, limit)
   Search-only. Returns titles + snippets + URLs.
   Use this for displaying results to the user (Browser page).

3. scrape_for_context(query, top_n)
   Search first, then scrape the top N results for full markdown.
   Use this when an agent needs real page content to answer a question.
   Costs more credits — only called when content is actually needed.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_URL_RE = re.compile(r"^https?://", re.IGNORECASE)
FIRECRAWL_BASE = "https://api.firecrawl.dev/v2"

# How many chars of scraped markdown to keep per page when building context
_MAX_CONTENT_PER_PAGE = 3000


def _is_url(text: str) -> bool:
    return bool(_URL_RE.match(text.strip()))


def _headers() -> Dict[str, str]:
    settings = get_settings()
    if not settings.firecrawl_api_key:
        raise RuntimeError("FIRECRAWL_API_KEY is not configured")
    return {
        "Authorization": f"Bearer {settings.firecrawl_api_key}",
        "Content-Type": "application/json",
    }


# ── Public API ────────────────────────────────────────────────────────────────

def fetch_content(query_or_url: str) -> Dict[str, Any]:
    """
    Main entry point used by the orchestrator and browser route.
    URL  → full page scrape
    Text → search results with snippets (no full content, saves credits)
    """
    settings = get_settings()
    timeout = settings.browser_timeout_seconds
    try:
        if _is_url(query_or_url):
            return scrape_url(query_or_url, timeout)
        else:
            return search_web(query_or_url, timeout=timeout)
    except RuntimeError as exc:
        logger.error("Browser Agent config error: %s", exc)
        return {"success": False, "data": None, "error": str(exc)}
    except httpx.TimeoutException:
        logger.warning("Browser Agent timeout: %s", query_or_url[:80])
        return {"success": False, "data": None, "error": "Request timed out"}
    except Exception as exc:
        logger.error("Browser Agent error: %s", exc)
        return {"success": False, "data": None, "error": str(exc)}


def search_web(query: str, limit: int = 5, timeout: int = 15) -> Dict[str, Any]:
    """
    Search-only — returns titles, URLs, and description snippets.
    Does NOT fetch full page content (1 credit per result).
    Use for the browser page and anywhere snippets are sufficient.
    """
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"{FIRECRAWL_BASE}/search",
                headers=_headers(),
                json={"query": query, "limit": limit},
            )

        if resp.status_code != 200:
            return {"success": False, "data": None,
                    "error": f"Firecrawl search returned HTTP {resp.status_code}"}

        body = resp.json()
        if not body.get("success"):
            return {"success": False, "data": None,
                    "error": body.get("error", "Firecrawl search error")}

        raw = body.get("data") or {}
        items = raw.get("web") if isinstance(raw, dict) else raw

        results: List[Dict[str, Any]] = [
            {
                "url":     item.get("url", ""),
                "title":   item.get("title", ""),
                "snippet": item.get("description", ""),
            }
            for item in (items or [])
        ]

        return {
            "success": True,
            "data": {"type": "search", "query": query, "results": results},
            "error": None,
        }
    except RuntimeError:
        raise
    except httpx.TimeoutException:
        raise
    except Exception as exc:
        logger.error("search_web error: %s", exc)
        return {"success": False, "data": None, "error": str(exc)}


def scrape_url(url: str, timeout: int = 15) -> Dict[str, Any]:
    """
    Scrape a single URL — returns full markdown content.
    Use when the user pastes a URL or when an agent needs full page content.
    """
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"{FIRECRAWL_BASE}/scrape",
                headers=_headers(),
                json={"url": url},
            )

        if resp.status_code != 200:
            return {"success": False, "data": None,
                    "error": f"Firecrawl scrape returned HTTP {resp.status_code}"}

        body = resp.json()
        if not body.get("success"):
            return {"success": False, "data": None,
                    "error": body.get("error", "Firecrawl scrape error")}

        content = (body.get("data") or {}).get("markdown", "")
        return {
            "success": True,
            "data": {"type": "scrape", "url": url, "content": content},
            "error": None,
        }
    except RuntimeError:
        raise
    except httpx.TimeoutException:
        raise
    except Exception as exc:
        logger.error("scrape_url error: %s", exc)
        return {"success": False, "data": None, "error": str(exc)}


def scrape_for_context(query: str, top_n: int = 2, timeout: int = 15) -> List[Dict[str, Any]]:
    """
    Search for query, then individually scrape the top N results for full content.
    Returns a list of {"url", "title", "content"} dicts.

    Use this in the QA agent when PDF context is insufficient and web content
    is genuinely needed to answer a question. Costs ~top_n extra credits.
    """
    # Step 1: search to get URLs
    search_result = search_web(query, limit=top_n + 2, timeout=timeout)
    if not search_result["success"]:
        return []

    urls = [
        r["url"]
        for r in search_result["data"].get("results", [])
        if r.get("url")
    ][:top_n]

    # Step 2: scrape each URL individually
    scraped: List[Dict[str, Any]] = []
    for url in urls:
        result = scrape_url(url, timeout=timeout)
        if result["success"] and result["data"].get("content"):
            scraped.append({
                "url":     url,
                "title":   next(
                    (r["title"] for r in search_result["data"]["results"] if r["url"] == url),
                    url,
                ),
                "content": result["data"]["content"][:_MAX_CONTENT_PER_PAGE],
            })

    return scraped
