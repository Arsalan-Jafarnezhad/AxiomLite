from django.test import TestCase
from django.urls import reverse

from weblog.tests.factories import UserFactory
from weblog.utils.markdown import render_markdown


class MarkdownRendererTests(TestCase):
    def test_renders_gfm_tables(self):
        rendered = render_markdown(
            "| Name | Score |\n| --- | ---: |\n| Ada | 10 |"
        )

        self.assertIn("<table>", rendered)
        self.assertIn("<th>Name</th>", rendered)
        self.assertIn("<td>Ada</td>", rendered)

    def test_renders_task_lists_as_disabled_checkboxes(self):
        rendered = render_markdown("- [x] Completed\n- [ ] Pending")

        self.assertIn('type="checkbox"', rendered)
        self.assertIn("Completed", rendered)
        self.assertIn("Pending", rendered)

    def test_renders_footnotes(self):
        rendered = render_markdown(
            "Reference[^1].\n\n[^1]: Footnote text."
        )

        self.assertIn('class="footnotes"', rendered)
        self.assertIn("Footnote text.", rendered)

    def test_renders_definition_lists(self):
        rendered = render_markdown("Term\n: Definition")

        self.assertIn("<dl>", rendered)
        self.assertIn("<dt>Term</dt>", rendered)
        self.assertIn("<dd>", rendered)

    def test_renders_inline_latex_as_mathml(self):
        rendered = render_markdown(r"Inline formula: $\frac{a}{b}$")

        self.assertIn('<math xmlns="http://www.w3.org/1998/Math/MathML"', rendered)
        self.assertIn('display="inline"', rendered)
        self.assertIn("<mfrac>", rendered)

    def test_renders_block_latex_as_mathml(self):
        rendered = render_markdown("$$\nx^2 + 1\n$$")

        self.assertIn('<div class="math block">', rendered)
        self.assertIn('display="block"', rendered)
        self.assertIn("<msup>", rendered)

    def test_renders_amsmath_environments_as_mathml(self):
        rendered = render_markdown(
            r"\begin{gather*}" + "\n" + r"a=b\\c=d" + "\n" + r"\end{gather*}"
        )

        self.assertIn('display="block"', rendered)
        self.assertIn("<math", rendered)

    def test_renders_subscript_and_superscript(self):
        rendered = render_markdown("H~2~O and x^2^")

        self.assertIn("<sub>2</sub>", rendered)
        self.assertIn("<sup>2</sup>", rendered)

    def test_escapes_raw_html(self):
        rendered = render_markdown("<script>alert(1)</script>")

        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)


class MarkdownPreviewViewTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.url = reverse("weblog:markdown-preview")

    def test_preview_requires_authentication(self):
        response = self.client.post(
            self.url,
            {"content": "# Preview"},
        )

        self.assertEqual(response.status_code, 302)

    def test_preview_returns_server_rendered_html(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {"content": "# Preview"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"html": "<h1>Preview</h1>\n"})

    def test_preview_rejects_oversized_markdown(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {"content": "x" * 250_001},
        )

        self.assertEqual(response.status_code, 413)
        self.assertIn("error", response.json())
