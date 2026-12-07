"""Celery task package; importing registers task modules for autodiscovery."""

from .ai_score import analyze_article_ai_score

__all__ = [
    "analyze_article_ai_score",
]

