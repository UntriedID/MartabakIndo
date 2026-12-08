"""Render author Markdown into an HTML fragment suitable for Django templates."""

from inspect import isclass

import nh3
from django.utils.html import escape
from django.utils.safestring import mark_safe
from latex2mathml import exceptions as latex_errors
from latex2mathml.converter import convert
from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

MAX_MARKDOWN_LENGTH = 50_000
MATH_ERRORS = tuple(
    error for error in vars(latex_errors).values()
    if isclass(error) and issubclass(error, Exception)
) + (ValueError, RecursionError)
MATH_TAGS = set(
    "math mrow mi mn mo mtext mfrac msup msub msubsup msqrt mroot "
    "munder mover munderover mspace mstyle mtable mtr mtd mphantom "
    "mpadded menclose mmultiscripts mprescripts none".split()
)
FORMATTER = HtmlFormatter(nowrap=True, noclasses=True)
SANITIZER = nh3.Cleaner(
    tags=set(
        "a blockquote br code del div em h1 h2 h3 h4 h5 h6 hr img input li ol p pre "
        "s section span strong sup table tbody td th thead tr ul".split()
    ) | MATH_TAGS,
    attributes={
        "*": {"class"},
        "a": {"href", "id", "title"},
        "img": {"src", "alt", "title"},
        "input": {"checked"},
        "li": {"id"},
        "ol": {"start"},
        "span": {"style"},
        "math": {"display"},
        "mo": {"fence", "stretchy", "largeop", "movablelimits", "lspace", "rspace"},
        "mfrac": {"linethickness"},
        "mspace": {"width", "height", "depth"},
        "mtable": {"columnalign", "columnspacing", "rowspacing"},
    },
    set_tag_attribute_values={"input": {"type": "checkbox", "disabled": ""}},
    filter_style_properties={"color", "background-color", "font-weight", "font-style", "text-decoration"},
    url_schemes={"http", "https", "mailto"},
)


def highlight_code(source: str, language: str, _attrs: str) -> str:
    if language:
        try:
            return highlight(source, get_lexer_by_name(language), FORMATTER)
        except ClassNotFound:
            pass
    return str(escape(source))


def render_math(source: str, options: dict) -> str:
    if len(source) <= 2_000:
        try:
            return convert(source, display="block" if options["display_mode"] else "inline")
        except MATH_ERRORS:
            pass
    return str(escape(source))


PARSER = (
    MarkdownIt("commonmark", {"html": False, "highlight": highlight_code})
    .enable(["table", "strikethrough"])
    .use(tasklists_plugin)
    .use(footnote_plugin)
    .use(dollarmath_plugin, renderer=render_math, allow_labels=False)
)


def render_markdown(source: str) -> str:
    return mark_safe(SANITIZER.clean(PARSER.render(source)))
