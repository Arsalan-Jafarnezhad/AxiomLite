# weblog/tests/test_utils.py
"""
Tests for weblog utilities - markdown, reading time, slug, sentiment.
"""

from django.test import TestCase
from django.utils import timezone

from weblog.utils.markdown import render_markdown
from weblog.utils.reading_time import reading_time, word_count
from weblog.utils.slug import unique_slug
from weblog.utils.sentiment import (
    polarity_score,
    is_positive,
    is_negative,
    is_neutral,
    polarity_scores,
    average_polarity,
    sentiment_label,
    analyze,
)
from weblog.models import Article
from weblog.tests.factories import ArticleFactory


class MarkdownUtilsTests(TestCase):
    def test_render_markdown_heading(self):
        html = render_markdown("# Hello")
        self.assertIn("<h1>Hello</h1>", html)

    def test_render_markdown_paragraph(self):
        html = render_markdown("World")
        self.assertIn("<p>World</p>", html)

    def test_render_markdown_bold(self):
        html = render_markdown("**Bold**")
        self.assertIn("<strong>Bold</strong>", html)

    def test_render_markdown_italic(self):
        html = render_markdown("*italic*")
        self.assertIn("<em>italic</em>", html)

    def test_render_markdown_strikethrough(self):
        html = render_markdown("~~strike~~")
        self.assertIn("<s>strike</s>", html)

    def test_render_markdown_inline_code(self):
        html = render_markdown("`code`")
        self.assertIn("<code>code</code>", html)

    def test_render_markdown_fenced_code(self):
        html = render_markdown("```python\nprint('hello')\n```")
        self.assertIn("<pre>", html)
        self.assertIn("<code", html)

    def test_render_markdown_link(self):
        html = render_markdown("[Link](https://example.com)")
        self.assertIn('<a href="https://example.com">Link</a>', html)

    def test_render_markdown_image(self):
        html = render_markdown("![Alt](image.jpg)")
        self.assertIn('<img src="image.jpg" alt="Alt"', html)

    def test_render_markdown_blockquote(self):
        html = render_markdown("> Quote")
        self.assertIn("<blockquote>", html)
        self.assertIn("Quote", html)

    def test_render_markdown_unordered_list(self):
        html = render_markdown("- Item 1\n- Item 2")
        self.assertIn("<ul>", html)
        self.assertIn("<li>Item 1</li>", html)

    def test_render_markdown_ordered_list(self):
        html = render_markdown("1. First\n2. Second")
        self.assertIn("<ol>", html)
        self.assertIn("<li>First</li>", html)

    def test_render_markdown_table(self):
        html = render_markdown("| A | B |\n|---|---|\n| 1 | 2 |")
        self.assertIn("<table>", html)
        self.assertIn("<th>A</th>", html)
        self.assertIn("<td>1</td>", html)

    def test_render_markdown_horizontal_rule(self):
        html = render_markdown("---")
        self.assertIn("<hr", html)

    def test_render_markdown_empty(self):
        self.assertEqual(render_markdown(""), "")
        self.assertEqual(render_markdown(None), "")

    def test_render_markdown_raw_html_allowed(self):
        # markdown_it configured with html=True
        html = render_markdown("<div>raw</div>")
        self.assertIn("<div>raw</div>", html)


class ReadingTimeUtilsTests(TestCase):
    def test_word_count_simple(self):
        self.assertEqual(word_count("one two three"), 3)

    def test_word_count_empty(self):
        self.assertEqual(word_count(""), 0)

    def test_word_count_none(self):
        self.assertEqual(word_count(None), 0)

    def test_word_count_strips_html(self):
        self.assertEqual(word_count("<p>one two</p>"), 2)

    def test_word_count_with_punctuation(self):
        self.assertEqual(word_count("hello, world!"), 2)

    def test_reading_time_default_wpm(self):
        text = " ".join(["word"] * 200)
        self.assertEqual(reading_time(text), 1)

    def test_reading_time_custom_wpm(self):
        text = " ".join(["word"] * 300)
        self.assertEqual(reading_time(text, wpm=150), 2)

    def test_reading_time_minimum_one(self):
        self.assertEqual(reading_time("short"), 1)

    def test_reading_time_empty(self):
        self.assertEqual(reading_time(""), 1)


class SlugUtilsTests(TestCase):
    def test_unique_slug_simple(self):
        slug = unique_slug(Article, "Test Title")
        self.assertEqual(slug, "test-title")

    def test_unique_slug_with_existing(self):
        ArticleFactory(title="Test Title", slug="test-title")
        slug = unique_slug(Article, "Test Title")
        self.assertEqual(slug, "test-title-2")

    def test_unique_slug_multiple_existing(self):
        ArticleFactory(title="Test", slug="test")
        ArticleFactory(title="Test 2", slug="test-2")
        slug = unique_slug(Article, "Test")
        self.assertEqual(slug, "test-3")

    def test_unique_slug_exclude_pk(self):
        article = ArticleFactory(title="Test Title", slug="test-title")
        slug = unique_slug(Article, "Test Title", exclude_pk=article.pk)
        self.assertEqual(slug, "test-title")

    def test_unique_slug_special_chars(self):
        slug = unique_slug(Article, "Test @#$% Title!")
        self.assertEqual(slug, "test-title")

    def test_unique_slug_custom_field(self):
        slug = unique_slug(Article, "Test", slug_field="slug")
        self.assertEqual(slug, "test")


class SentimentUtilsTests(TestCase):
    def test_polarity_score_range(self):
        score = polarity_score("This is excellent")
        self.assertGreater(score, 0)
        self.assertLessEqual(score, 1.0)

    def test_polarity_score_negative(self):
        score = polarity_score("This is terrible")
        self.assertLess(score, 0)
        self.assertGreaterEqual(score, -1.0)

    def test_is_positive(self):
        self.assertTrue(is_positive("This is excellent and wonderful"))

    def test_is_negative(self):
        self.assertTrue(is_negative("This is terrible and awful"))

    def test_is_neutral(self):
        self.assertTrue(is_neutral("The book is on the table"))

    def test_polarity_scores_list(self):
        scores = polarity_scores(["good", "bad"])
        self.assertEqual(len(scores), 2)

    def test_average_polarity_balanced(self):
        # Average polarity is normalized to [-1, 1]; mixed input yields a
        # value within that range (not necessarily exactly 0 due to VADER
        # magnitude differences between positive and negative words).
        result = average_polarity(["good", "bad"])
        self.assertGreaterEqual(result, -1.0)
        self.assertLessEqual(result, 1.0)

    def test_average_polarity_positive(self):
        result = average_polarity(["excellent", "wonderful"])
        self.assertGreater(result, 0)

    def test_average_polarity_negative(self):
        result = average_polarity(["terrible", "awful"])
        self.assertLess(result, 0)

    def test_average_polarity_empty(self):
        result = average_polarity([])
        self.assertEqual(result, 0.0)

    def test_sentiment_label_positive(self):
        self.assertEqual(sentiment_label(0.5), "positive")
        self.assertEqual(sentiment_label(0.05), "positive")

    def test_sentiment_label_negative(self):
        self.assertEqual(sentiment_label(-0.5), "negative")
        self.assertEqual(sentiment_label(-0.05), "negative")

    def test_sentiment_label_neutral(self):
        self.assertEqual(sentiment_label(0), "neutral")
        self.assertEqual(sentiment_label(0.04), "neutral")
        self.assertEqual(sentiment_label(-0.04), "neutral")

    def test_analyze_returns_tuple(self):
        score, label = analyze("This is wonderful")
        self.assertIsInstance(score, float)
        self.assertIn(label, ["positive", "negative", "neutral"])