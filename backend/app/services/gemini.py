import json
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import settings

T = TypeVar("T", bound=BaseModel)


class GeminiNotConfiguredError(RuntimeError):
    pass


class GeminiResponseError(RuntimeError):
    pass


def _reject_nonstandard_json_constant(value: str) -> None:
    raise ValueError(f"Invalid JSON constant: {value}")


def generate_structured(prompt: str, response_model: type[T]) -> T:
    """Generate and validate structured Gemini output against the requested model."""
    if not settings.gemini_api_key.strip():
        raise GeminiNotConfiguredError(
            "Gemini is not configured. Set GEMINI_API_KEY in the backend environment."
        )

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            timeout=settings.gemini_timeout_seconds * 1000,
            retry_options=types.HttpRetryOptions(
                attempts=settings.gemini_max_retries + 1,
                http_status_codes=[429, 500, 502, 503, 504],
            ),
        ),
    )
    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt + "\nReturn only JSON matching this JSON Schema, with no extra fields:\n" + json.dumps(response_model.model_json_schema()),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                
            ),
        )

        try:
            text = response.text
            if not text or not text.strip():
                raise ValueError("Empty response")
            payload = json.loads(text, parse_constant=_reject_nonstandard_json_constant)
            return response_model.model_validate(payload, strict=True, extra="forbid")
        except (json.JSONDecodeError, TypeError, ValueError, ValidationError) as exc:
            raise GeminiResponseError(
                f"Gemini returned invalid structured output for {response_model.__name__}."
            ) from exc
    finally:
        client.close()

