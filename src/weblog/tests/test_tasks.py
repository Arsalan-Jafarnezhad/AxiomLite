# weblog/tests/test_tasks.py

from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from weblog.models import Article
from weblog.tasks.ai_score import analyze_article_ai_score
from weblog.tests.factories import ArticleFactory, UserFactory


class AnalyzeArticleAiScoreTaskTests(TestCase):
    """Tests for the asynchronous AI article score analysis task."""

    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory(
            author=self.user,
            content="# Hello\n\nThis is a test article with enough content.",
        )

    def _fake_analysis(self):
        from weblog.utils.article.ai_score import LLMArticleAnalysis

        return LLMArticleAnalysis(
            score=85,
            content_quality=90,
            structure_quality=80,
            readability=85,
            writing_quality=88,
            markdown_quality=82,
            image_quality=75,
            strengths=["Clear structure", "Good examples"],
            weaknesses=["Missing images"],
            suggestions=["Add more headings"],
            image_analysis=[],
        )

    @patch("weblog.tasks.ai_score.LLMArticleAnalyzer.analyze")
    def test_task_sets_ai_fields(self, mock_analyze):
        mock_analyze.return_value = self._fake_analysis()

        result = analyze_article_ai_score(self.article.pk)

        self.article.refresh_from_db()
        self.assertIsNotNone(result)
        self.assertEqual(result["score"], 85)
        self.assertEqual(self.article.ai_score, 85)
        self.assertIsNotNone(self.article.ai_analysis)
        self.assertEqual(self.article.ai_analysis["score"], 85)
        self.assertIsNotNone(self.article.ai_analyzed_at)
        mock_analyze.assert_called_once()

    @patch("weblog.tasks.ai_score.LLMArticleAnalyzer.analyze")
    def test_task_nonexistent_article(self, mock_analyze):
        result = analyze_article_ai_score(999999)
        self.assertIsNone(result)
        mock_analyze.assert_not_called()

    @patch("weblog.tasks.ai_score.LLMArticleAnalyzer.analyze")
    def test_task_llm_failure(self, mock_analyze):
        mock_analyze.side_effect = Exception("LM Studio is down")

        with self.assertRaises(Exception):
            analyze_article_ai_score(self.article.pk)

        # LLM is flaky; task raises so Celery can retry.
        mock_analyze.assert_called_once()


class ArticleSaveAiScoreTests(TestCase):
    """Tests that Article.save() defers AI analysis to Celery."""

    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory(
            author=self.user,
            content="# Original\n\nOriginal content here.",
        )

    def test_new_article_computes_offline_score(self):
        self.assertGreater(self.article.score, 0)
        # AI analysis is deferred to Celery; not available synchronously.
        self.assertIsNone(self.article.ai_score)
        self.assertIsNone(self.article.ai_analysis)
        self.assertIsNone(self.article.ai_analyzed_at)

    @patch("weblog.tasks.ai_score.analyze_article_ai_score.delay")
    def test_save_triggers_ai_task_when_content_changes(self, mock_delay):
        self.article.content = "# Updated\n\nUpdated content."
        self.article.save()

        self.article.refresh_from_db()
        mock_delay.assert_called_once_with(self.article.pk)
        # AI fields cleared because content changed.
        self.assertIsNone(self.article.ai_score)
        self.assertIsNone(self.article.ai_analysis)
        self.assertIsNone(self.article.ai_analyzed_at)

    @patch("weblog.tasks.ai_score.analyze_article_ai_score.delay")
    def test_save_does_not_trigger_ai_task_when_content_unchanged(
        self, mock_delay
    ):
        self.article.save()

        mock_delay.assert_not_called()
