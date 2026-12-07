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
    # autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    retry_kwargs={"max_retries": 5},
    acks_late=True,
    reject_on_worker_lost=True,
    queue="weblog-ai",
)
def analyze_article_ai_score(self, article_pk: int) -> dict | None:
    """Analyze the latest article revision without blocking article saves.

    The content comparison in the final UPDATE is a compare-and-set guard:
    an inference result is never written if the article changed while the
    model was working. Raising on a stale result lets Celery retry against
    the latest revision instead of silently losing the analysis.
    """
    try:
        article = Article.objects.only("pk", "content").get(pk=article_pk)
    except Article.DoesNotExist:
        logger.warning("Cannot run AI analysis; article does not exist: %s", article_pk)
        return None

    analyzer = LLMArticleAnalyzer(
        model=getattr(settings, "LM_STUDIO_MODEL", "empero-ai/qwen3.8-9b-distill"),
        timeout=getattr(settings, "LM_STUDIO_TIMEOUT", 240),
        base_url=getattr(settings, "LM_STUDIO_BASE_URL", None),
        api_key=getattr(settings, "LM_STUDIO_API_KEY", None),
    )
    images = MarkdownAnalysis().images(article.content)

    try:
        result = analyzer.analyze(article.content, images)
    except Exception as exc:  # pragma: no cover - LLM is external and flaky
        logger.exception(
            "AI analysis failed for article %s; will retry: %s", article_pk, exc
        )
        raise

    updated = Article.objects.filter(
        pk=article_pk,
        content=article.content,
    ).update(
        ai_score=result.score,
        ai_analysis=asdict(result),
        ai_analyzed_at=timezone.now(),
    )
    if not updated:
        raise RuntimeError(
            f"Article {article_pk} changed during AI analysis; retrying latest revision."
        )

    logger.info(
        "AI analysis completed for article %s: score=%s", article_pk, result.score
    )
    return asdict(result)
