"""Asynchronous AI article score analysis tasks."""

from __future__ import annotations

import logging
from dataclasses import asdict

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from weblog.models import Article
from weblog.utils.article.ai_score import LLMArticleAnalyzer
from weblog.utils.article.markdown import MarkdownAnalysis

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
    acks_late=True,
)
def analyze_article_ai_score(self, article_pk: int) -> dict | None:
    """Asynchronously compute the AI score and analysis for an article.

    Runs the LLM (qwen3.8-9b-distill via LM Studio) outside of the request
    cycle so article saves stay fast. Updates only the AI fields via a
    queryset update to avoid re-triggering this task from ``Article.save()``.
    """
    try:
        article = Article.objects.get(pk=article_pk)
    except Article.DoesNotExist:
        logger.warning("Cannot run AI analysis; article does not exist: %s", article_pk)
        return None

    analyzer = LLMArticleAnalyzer(
        model=getattr(settings, "LM_STUDIO_MODEL", "empero-ai/qwen3.8-9b-distill"),
        timeout=getattr(settings, "LM_STUDIO_TIMEOUT", 30),
    )
    images = MarkdownAnalysis().images(article.content)

    try:
        result = analyzer.analyze(article.content, images)
    except Exception as exc:  # pragma: no cover - LLM is external and flaky
        logger.exception(
            "AI analysis failed for article %s; will retry: %s", article_pk, exc
        )
        raise

    Article.objects.filter(pk=article_pk).update(
        ai_score=result.score,
        ai_analysis=asdict(result),
        ai_analyzed_at=timezone.now(),
    )
    logger.info(
        "AI analysis completed for article %s: score=%s", article_pk, result.score
    )
    return asdict(result)
