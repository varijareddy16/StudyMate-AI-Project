"""
Reusable Gemini wrapper using the google-genai SDK.

call_gemini(prompt, system_instruction, json_mode) is the single entry point
used by every agent. json_mode=True instructs the model to return only valid
JSON, parses it, and retries once on failure.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Dict, Optional, Union

from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_client: Optional[genai.Client] = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        settings = get_settings()
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


def _extract_json(text: str) -> Any:
    """
    Extract JSON from a model response that may contain markdown fences or prose.
    """
    # 1. Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 2. Strip markdown fences
    stripped = re.sub(r"```(?:json)?\s*", "", text).replace("```", "").strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # 3. First {...} or [...] block
    match = re.search(r"(\{.*\}|\[.*\])", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Could not extract JSON from model response: {text[:300]}")


def call_gemini(
    prompt: str,
    system_instruction: Optional[str] = None,
    json_mode: bool = False,
    temperature: float = 0.7,
    max_output_tokens: int = 8192,
) -> Union[str, Dict[str, Any]]:
    """
    Call Gemini and return either a string or a parsed dict/list (json_mode=True).

    Retries once on JSON parse failure before raising.
    API errors are caught, logged, and re-raised as RuntimeError.
    """
    settings = get_settings()
    client = _get_client()

    if json_mode:
        json_suffix = (
            "\n\nIMPORTANT: Respond with ONLY valid JSON. "
            "No markdown, no explanation, no code fences. "
            "Start your response with { or [."
        )
        prompt = prompt + json_suffix

    config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        system_instruction=system_instruction,
    )

    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=config,
            )
            raw_text = response.text.strip()

            if not json_mode:
                return raw_text

            try:
                return _extract_json(raw_text)
            except ValueError:
                if attempt == 0:
                    logger.warning("JSON parse failed on attempt 1, retrying")
                    prompt = (
                        prompt
                        + "\n\nYour previous response was not valid JSON. "
                        "Reply with ONLY a JSON object, nothing else."
                    )
                    time.sleep(0.5)
                    continue
                raise

        except ValueError:
            raise
        except Exception as exc:
            logger.error("Gemini API error (attempt %d): %s", attempt + 1, exc)
            if attempt == 1:
                raise RuntimeError(f"Gemini API call failed: {exc}") from exc
            time.sleep(1)

    raise RuntimeError("call_gemini exhausted retries")
