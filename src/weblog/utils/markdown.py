from __future__ import annotations

import logging
from html import escape
from typing import Any

from latex2mathml.converter import convert as convert_latex_to_mathml
from markdown_it import MarkdownIt
from mdit_py_plugins.amsmath import amsmath_plugin
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.deflist import deflist_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.subscript import sub_plugin
from mdit_py_plugins.superscript import superscript_plugin
from mdit_py_plugins.tasklists import tasklists_plugin


logger = logging.getLogger(__name__)


def _convert_latex(content: str, *, display_mode: bool) -> str:
    """Convert a LaTeX expression to browser-native MathML."""
    try:
        return convert_latex_to_mathml(
            content,
            display="block" if display_mode else "inline",
        )
    except Exception as exc:  # Invalid user-authored TeX must not break Markdown.
        logger.debug("Unable to convert a LaTeX expression: %s", exc)
        return escape(content)


def _render_dollar_math(content: str, options: dict[str, Any]) -> str:
    return _convert_latex(
        content,
        display_mode=bool(options.get("display_mode", False)),
    )


def _render_amsmath(content: str) -> str:
    return _convert_latex(content, display_mode=True)


def create_markdown_parser() -> MarkdownIt:
    """Create the shared Markdown parser used by rendering and analysis."""
    parser = MarkdownIt(
        "gfm-like",
        {
            "html": False,
            "breaks": True,
            "linkify": True,
            "typographer": True,
        },
    )

    parser.use(tasklists_plugin)
    parser.use(
        dollarmath_plugin,
        allow_labels=False,
        renderer=_render_dollar_math,
    )
    parser.use(amsmath_plugin, renderer=_render_amsmath)
    parser.use(footnote_plugin)
    parser.use(deflist_plugin)
    parser.use(sub_plugin)
    parser.use(superscript_plugin)

    return parser


markdown = create_markdown_parser()


def render_markdown(content: str | None) -> str:
    """Render Markdown using the application's shared, HTML-safe parser.

    Raw HTML is deliberately disabled. Markdown constructs are converted to
    generated HTML, while arbitrary HTML supplied by an author is escaped.
    """
    if not content:
        return ""

    return markdown.render(str(content))
