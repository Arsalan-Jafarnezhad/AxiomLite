"""Base classes for shared AI services."""

from abc import ABC
from typing import Any

from django.conf import settings
from configuration.ai import ai_client
import json
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)
def parse_json_response(raw_content: str) -> dict[str, Any]:
    """Parse a JSON object from an AI response.

    Handles Markdown code fences and explanatory text surrounding
    a JSON object. Raises ValueError if no valid JSON object is found.
    """
    content = raw_content.strip()

    if not content:
        raise ValueError("The AI model returned an empty response.")

    # Remove Markdown code fences, if present.
    content = re.sub(
        r"\A```(?:json)?\s*",
        "",
        content,
        count=1,
        flags=re.IGNORECASE,
    )
    content = re.sub(r"\s*```\s*\Z", "", content, count=1)

    # First, try parsing the entire response.
    try:
        result = json.loads(content)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    # Otherwise, find a JSON object embedded in explanatory text.
    decoder = json.JSONDecoder()

    for match in re.finditer(r"\{", content):
        try:
            result, _ = decoder.raw_decode(content[match.start():])
        except json.JSONDecodeError:
            continue

        if isinstance(result, dict):
            return result

    logger.error("AI returned invalid JSON: %r", raw_content)
    raise ValueError("The AI model did not return a valid JSON object.")
class AIService(ABC):
    """Base service for structured responses from the configured AI model."""

    schema: dict[str, Any] = {}

    system_prompt: str = (
        "Analyze the provided input and return a JSON object "
        "that follows the specified schema."
    )

    def predict(self, body: str) -> dict[str, Any]:
        """
        Analyze text using the shared AI client.

        Args:
            body: Text to analyze.

        Returns:
            The structured AI response as a dictionary.

        Raises:
            ValueError: If no schema is defined or the response is invalid.
            openai.APIError: If the AI API request fails.
        """
        if not self.schema:
            raise ValueError(
                f"{self.__class__.__name__} must define a schema."
            )

        response = ai_client.chat.completions.create(
            model=settings.CUSTOM_MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"{self.system_prompt}\n\n"
                        "Return only a valid JSON object matching this schema:\n"
                        f"{self.schema}"
                    ),
                },
                {
                    "role": "user",
                    "content": body,
                },
            ],
            # response_format={"type": "json_object"},
            temperature=0,
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError("The AI model returned an empty response.")

        try:
            logger.info("Raw AI response: %r", content)
            result = parse_json_response(content)
        except json.JSONDecodeError as exc:
            logger.error(...)
            raise ValueError(
                "The AI model did not return valid JSON."
            ) from exc

        if not isinstance(result, dict):
            raise ValueError("The AI response must be a JSON object.")

        return result