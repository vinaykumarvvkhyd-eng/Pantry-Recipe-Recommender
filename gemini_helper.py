"""Gemini AI helper with retry handling for temporary service overloads."""

from __future__ import annotations

import os
import random
import time
from typing import Any

from google import genai

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
FALLBACK_GEMINI_MODELS = ("gemini-3.8-flash",)
MAX_TRANSIENT_RETRIES = 3


def clean_api_key(raw_key: str) -> str:
    """Trim whitespace and accidental surrounding quotes from a pasted API key."""
    if not raw_key:
        return ""
    return raw_key.strip().strip('"').strip("'").strip()


def resolve_gemini_api_key(user_key: str = "") -> str:
    """Resolve Gemini API key from user input or environment variables."""
    cleaned_user = clean_api_key(user_key)
    if cleaned_user:
        return cleaned_user
    return (
        clean_api_key(os.getenv("GEMINI_API_KEY", ""))
        or clean_api_key(os.getenv("GOOGLE_API_KEY", ""))
    )


def _is_transient_error(exc: Exception) -> bool:
    """Identify temporary overload, rate-limit, and server/network errors."""
    message = str(exc).lower()
    return any(token in message for token in (
        "503", "unavailable", "high demand",
        "429", "resource_exhausted", "rate limit",
        "500", "502", "504", "internal server error",
        "deadline_exceeded", "timed out", "timeout",
    ))


def _friendly_api_error(exc: Exception) -> str:
    """Convert common Gemini API failures into useful user-facing guidance."""
    message = str(exc)
    lowered = message.lower()
    if "api key not valid" in lowered or "api_key_invalid" in lowered or "unauthenticated" in lowered:
        return f"Gemini API key is invalid. Check the key in Google AI Studio. Details: {message}"
    if "permission_denied" in lowered or "403" in lowered:
        return f"Gemini API access is not enabled or this key lacks permission. Details: {message}"
    if "503" in lowered or "unavailable" in lowered or "high demand" in lowered:
        return (
            "Gemini is temporarily overloaded (503). The app retried automatically, "
            "but Google's service is still busy. Please wait a minute and try again. "
            "This does not mean your API key is invalid."
        )
    if "429" in lowered or "resource_exhausted" in lowered or "rate limit" in lowered:
        return (
            "Gemini rate limit or quota reached (429). Wait for the quota window to reset, "
            "or check your Google AI Studio usage and limits."
        )
    return f"Gemini request failed: {message}"


def _generate_with_retry(client: Any, model_name: str, contents: str):
    """Call Gemini with capped exponential backoff and jitter for transient failures."""
    last_error: Exception | None = None
    for attempt in range(MAX_TRANSIENT_RETRIES + 1):
        try:
            return client.models.generate_content(model=model_name, contents=contents), None
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if not _is_transient_error(exc) or attempt >= MAX_TRANSIENT_RETRIES:
                break
            # 1s, 2s, 4s plus jitter; avoid hammering an overloaded service.
            delay = min(8.0, 2 ** attempt) + random.uniform(0.0, 0.5)
            time.sleep(delay)
    return None, last_error


def verify_gemini_api_key(api_key: str) -> tuple[bool, str]:
    """Test the key. A temporary 503 is reported as availability, not key failure."""
    resolved = resolve_gemini_api_key(api_key)
    if not resolved:
        return False, "Please enter a Gemini API key first."

    try:
        client = genai.Client(api_key=resolved)
        for model_name in FALLBACK_GEMINI_MODELS:
            response, error = _generate_with_retry(client, model_name, "Reply with OK.")
            if error is None:
                if response and (response.text or "").strip():
                    return True, f"Connected! Gemini AI ({model_name}) is active and ready."
                return True, f"Connected! Gemini AI ({model_name}) responded."
            if not _is_transient_error(error):
                return False, _friendly_api_error(error)
            return False, _friendly_api_error(error)
    except Exception as exc:  # noqa: BLE001
        return False, _friendly_api_error(exc)

    return False, "Could not connect to Gemini. No supported model responded."


def suggest_ingredient_substitutes(
    missing_ingredient: str,
    recipe_name: str,
    pantry_ingredients: list[str],
    measure: str = "",
    api_key: str = "",
    model: str = DEFAULT_GEMINI_MODEL,
) -> tuple[bool, str]:
    """Ask Gemini for practical substitutes for a missing recipe ingredient."""
    resolved_key = resolve_gemini_api_key(api_key)
    if not resolved_key:
        return (
            False,
            "No Gemini API key configured. Enter your key in the sidebar and click Save & Test Key.",
        )

    pantry_summary = ", ".join(pantry_ingredients) if pantry_ingredients else "None listed"
    measure_text = measure.strip() if measure and measure.strip() else "standard recipe amount"
    prompt = (
        "You are a practical home cooking assistant.\n"
        f"Recipe: {recipe_name}\n"
        f"Missing ingredient: {missing_ingredient} ({measure_text})\n"
        f"User's current pantry ingredients: {pantry_summary}\n\n"
        "Provide 3 concise, practical substitutes for this specific dish. "
        "Prioritize suitable items already in the pantry, give replacement ratios, "
        "briefly explain flavor or texture, and format as bullet points."
    )

    candidate_models = [model] + [m for m in FALLBACK_GEMINI_MODELS if m != model]
    try:
        client = genai.Client(api_key=resolved_key)
        last_error: Exception | None = None
        for model_name in candidate_models:
            response, error = _generate_with_retry(client, model_name, prompt)
            if error is None:
                answer = (response.text or "").strip() if response else ""
                if answer:
                    return True, answer
                return False, "Gemini returned an empty response. Please try again."
            last_error = error
            # Do not switch models for invalid keys or permission errors.
            if not _is_transient_error(error):
                return False, _friendly_api_error(error)
        return False, _friendly_api_error(last_error) if last_error else "Gemini did not respond."
    except Exception as exc:  # noqa: BLE001
        return False, _friendly_api_error(exc)
