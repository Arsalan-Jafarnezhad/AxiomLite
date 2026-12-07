from __future__ import annotations

import json
import re
from dataclasses import dataclass

from openai import OpenAI


def extract_json_object(content: str | None) -> dict:
    """Extract a JSON object from raw JSON or a Markdown-fenced response."""
    if not content or not content.strip():
        raise ValueError("LM Studio returned an empty response.")

    content = content.strip()

    fenced_match = re.search(
        r"```(?:json)?\s*(.*?)\s*```",
        content,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fenced_match:
        content = fenced_match.group(1).strip()

    json_start = content.find("{")
    if json_start == -1:
        raise ValueError("LM Studio did not return a JSON object.")

    try:
        result, _ = json.JSONDecoder().raw_decode(content[json_start:])
    except json.JSONDecodeError as exc:
        raise ValueError("LM Studio returned invalid JSON.") from exc

    if not isinstance(result, dict):
        raise ValueError("LM Studio response must be a JSON object.")

    return result


@dataclass(slots=True)
class LLMArticleAnalysis:
    score: int
    content_quality: int
    structure_quality: int
    readability: int
    writing_quality: int
    markdown_quality: int
    image_quality: int
    strengths: list[str]
    weaknesses: list[str]
    suggestions: list[str]
    image_analysis: list[str]


class LLMArticleAnalyzer:
    BASE_URL = "http://localhost:1234/v1"
    API_KEY = "lm-studio"

    def __init__(
        self,
        model: str,
        timeout: float = 240.0,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.model = model
        self.client = OpenAI(
            base_url=base_url or self.BASE_URL,
            api_key=api_key or self.API_KEY,
            timeout=timeout,
            # Celery owns retries; avoid nested SDK retries for long inference.
            max_retries=0,
        )

    def analyze(
        self,
        markdown: str,
        images: list[dict] | None = None,
    ) -> LLMArticleAnalysis:
        images = images or []

        # Keep this as a flat list of message dictionaries. Do not wrap this
        # list in another pair of brackets: LM Studio expects [{role, content}, ...].
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": self._system_prompt(),
                },
                {
                    "role": "user",
                    "content": self._build_user_prompt(markdown, images),
                },
            ],
            max_tokens=1000,
            temperature=0.1,
            stream=False,
        )

        content = response.choices[0].message.content
        return self._parse_result(extract_json_object(content))

    @staticmethod
    def _system_prompt() -> str:
        return """
You are an expert article quality evaluator.

Evaluate the provided Markdown article objectively.

The score must represent ARTICLE QUALITY, not popularity,
author reputation, number of views, or engagement.

Evaluate:
- usefulness and completeness
- clarity
- organization
- readability
- writing quality
- originality
- repetition
- filler
- headings and structure
- examples
- links and references
- Markdown structure
- code blocks when relevant
- tables and lists when useful
- images and alt text

Do not reward Markdown features merely because they exist.

Return exactly one valid JSON object. Do not use Markdown fences,
explanations, reasoning, or any text outside the JSON object.

The JSON object must contain these fields:
{
  "score": 0,
  "content_quality": 0,
  "structure_quality": 0,
  "readability": 0,
  "writing_quality": 0,
  "markdown_quality": 0,
  "image_quality": 0,
  "strengths": [],
  "weaknesses": [],
  "suggestions": [],
  "image_analysis": []
}

All score fields must be integers between 0 and 100.
All list fields must contain strings.
Return only the JSON object.
""".strip()

    @staticmethod
    def _build_user_prompt(
        markdown: str,
        images: list[dict],
    ) -> str:
        image_information = "\n".join(
            f"- URL: {image.get('src', '')}\n  Alt: {image.get('alt', '')}"
            for image in images
        )

        if not image_information:
            image_information = "No Markdown images were detected."

        return f"""
Analyze this article.

## ARTICLE MARKDOWN

{markdown}

## DETECTED MARKDOWN IMAGES

{image_information}

Important:
- Score from 0 to 100.
- Do not invent information about images.
- Evaluate only information reasonably available.
- Keep suggestions concise and actionable.
""".strip()

    @staticmethod
    def _parse_result(data: dict) -> LLMArticleAnalysis:
        score_fields = (
            "score",
            "content_quality",
            "structure_quality",
            "readability",
            "writing_quality",
            "markdown_quality",
            "image_quality",
        )
        list_fields = (
            "strengths",
            "weaknesses",
            "suggestions",
            "image_analysis",
        )

        validated_scores: dict[str, int] = {}
        for field in score_fields:
            value = data.get(field)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"LLM field '{field}' must be an integer.")
            if not 0 <= value <= 100:
                raise ValueError(f"LLM field '{field}' must be between 0 and 100.")
            validated_scores[field] = value

        validated_lists: dict[str, list[str]] = {}
        for field in list_fields:
            value = data.get(field)
            if not isinstance(value, list) or not all(
                isinstance(item, str) for item in value
            ):
                raise ValueError(f"LLM field '{field}' must be a list of strings.")
            validated_lists[field] = value

        return LLMArticleAnalysis(
            **validated_scores,
            **validated_lists,
        )
