"""Base agent: wraps Claude API calls, handles retries and JSON parsing."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import anthropic

from config.settings import settings
from core.exceptions import APIError, JSONParseError, RateLimitError

logger = logging.getLogger(__name__)


class BaseAgent:
    """Shared foundation for all three agents.

    Responsibilities:
    - Initialise Anthropic client once
    - Call Claude with retry / back-off
    - Parse JSON from model responses
    - Accumulate token usage
    """

    def __init__(self) -> None:
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self.total_input_tokens: int = 0
        self.total_output_tokens: int = 0

    # ------------------------------------------------------------------
    # Core API call
    # ------------------------------------------------------------------

    def _call(
        self,
        system: str,
        user: str,
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Call Claude and return the raw text response.

        Retries on transient errors with exponential back-off.
        """
        temp = temperature if temperature is not None else settings.temperature
        tokens = max_tokens if max_tokens is not None else settings.max_tokens
        last_exc: Exception | None = None

        for attempt in range(1, settings.max_retries + 1):
            try:
                response = self.client.messages.create(
                    model=settings.claude_model,
                    max_tokens=tokens,
                    temperature=temp,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                    timeout=settings.request_timeout,
                )
                # Accumulate usage
                self.total_input_tokens += response.usage.input_tokens
                self.total_output_tokens += response.usage.output_tokens
                return response.content[0].text  # type: ignore[index]

            except anthropic.RateLimitError as exc:
                last_exc = exc
                wait = 2**attempt
                logger.warning("Rate limit hit (attempt %d/%d). Waiting %ds.", attempt, settings.max_retries, wait)
                time.sleep(wait)

            except anthropic.APIStatusError as exc:
                last_exc = exc
                if exc.status_code and exc.status_code >= 500:
                    wait = 2**attempt
                    logger.warning("Server error %d (attempt %d/%d). Waiting %ds.", exc.status_code, attempt, settings.max_retries, wait)
                    time.sleep(wait)
                else:
                    raise APIError(str(exc), status_code=exc.status_code) from exc

            except anthropic.APIConnectionError as exc:
                last_exc = exc
                wait = 2**attempt
                logger.warning("Connection error (attempt %d/%d). Waiting %ds.", attempt, settings.max_retries, wait)
                time.sleep(wait)

        if isinstance(last_exc, anthropic.RateLimitError):
            raise RateLimitError(f"Rate limit exceeded after {settings.max_retries} retries") from last_exc
        raise APIError(f"API call failed after {settings.max_retries} retries: {last_exc}") from last_exc

    # ------------------------------------------------------------------
    # JSON helpers
    # ------------------------------------------------------------------

    def _parse_json(self, raw: str) -> Any:
        """Extract and parse the first JSON object or array from *raw*."""
        text = raw.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Try to find a JSON object/array within the text
            for start_char, end_char in [("{", "}"), ("[", "]")]:
                start = text.find(start_char)
                end = text.rfind(end_char)
                if start != -1 and end != -1 and end > start:
                    candidate = text[start : end + 1]
                    try:
                        return json.loads(candidate)
                    except json.JSONDecodeError:
                        pass

        raise JSONParseError(
            "Could not extract valid JSON from model response",
            raw_response=raw,
        )

    def _call_json(
        self,
        system: str,
        user: str,
        **kwargs: Any,
    ) -> Any:
        """Convenience: call Claude and immediately parse JSON."""
        raw = self._call(system, user, **kwargs)
        return self._parse_json(raw)
