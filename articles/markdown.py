"""Render author Markdown into an HTML fragment suitable for Django templates."""

import re
from hashlib import sha256
from inspect import isclass
from itertools import pairwise

import nh3
from django.utils.html import escape
from django.utils.safestring import mark_safe
from django.utils.text import slugify
from latex2mathml import exceptions as latex_errors
from latex2mathml.converter import convert
from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore
from markdown_it.token import Token
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound

MAX_MARKDOWN_LENGTH = 50_000
MAX_INLINE_LATEX_LENGTH = 5_000
MATH_ERRORS = tuple(
    error for error in vars(latex_errors).values()
    if isclass(error) and issubclass(error, Exception)
) + (ValueError, RecursionError)
MATH_TAGS = set(
    "math mrow mi mn mo mtext mfrac msup msub msubsup msqrt mroot "
    "munder mover munderover mspace mstyle mtable mtr mtd mphantom "
    "mpadded menclose mmultiscripts mprescripts none".split()
)
FORMATTER = HtmlFormatter(nowrap=True, classprefix="tok-")
SANITIZER = nh3.Cleaner(
    tags=set(
        "a blockquote br code del div em h1 h2 h3 h4 h5 h6 hr img input li ol p pre "
        "s section span strong sup table tbody td th thead tr ul".split()
    ) | MATH_TAGS,
    attributes={
        "*": {"class"},
        "a": {"href", "id", "title"},
        **{f"h{level}": {"id"} for level in range(1, 7)},
        "img": {"src", "alt", "title"},
        "input": {"checked"},
        "li": {"id"},
        "ol": {"start"},
        "math": {"display"},
        "mo": {"fence", "stretchy", "largeop", "movablelimits", "lspace", "rspace"},
        "mfrac": {"linethickness"},
        "mspace": {"width", "height", "depth"},
        "mtable": {"columnalign", "columnspacing", "rowspacing"},
    },
    set_tag_attribute_values={
        "img": {"loading": "lazy"},
        "input": {"type": "checkbox", "disabled": ""},
    },
    url_schemes={"http", "https", "mailto"},
)
INLINE_MATH_SANITIZER = nh3.Cleaner(
    tags=MATH_TAGS,
    attributes={
        "math": {"display"},
        "mo": {"fence", "stretchy", "largeop", "movablelimits", "lspace", "rspace"},
        "mfrac": {"linethickness"},
        "mspace": {"width", "height", "depth"},
        "mtable": {"columnalign", "columnspacing", "rowspacing"},
    },
)
INLINE_LATEX_TOKEN = re.compile(
    r"\\\$|(?<!\$)\$(?!\$|\s)((?:\\\$|[^$\r\n])+?)(?<!\s)(?<!\\)\$(?!\$|[0-9])"
)
MATH_FUNCTION_ARG = re.compile(
    r"(<mi>(?:arc(?:sin|cos|tan)|(?:sin|cos|tan|cot)h?|csc|sec|log|ln|exp|det|dim|gcd|lcm|lim|max|min|sup|inf|arg|deg|ker|hom|Pr)</mi>)"
    r"(?=<(?:mi|mn|msup|msub|msubsup|mfrac|msqrt|mroot)\b|<mrow>(?!<mo\b))"
)
EMPTY_LINE_PLACEHOLDER = re.compile(r"<br[ \t]*/?[ \t]*>", re.IGNORECASE)


def highlight_code(source: str, language: str, _attrs: str) -> str:
    if language and language.lower() != "mermaid":
        try:
            lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False)
        except ClassNotFound:
            pass
        else:
            return highlight(source, lexer, FORMATTER)
    return str(escape(source))


def _convert_math(source: str, *, display: str) -> str:
    html = convert(source, display=display)
    return MATH_FUNCTION_ARG.sub(r'\1<mspace width="0.167em"></mspace>', html)


def render_math(source: str, options: dict) -> str:
    if len(source) <= 2_000:
        try:
            return _convert_math(source, display="block" if options["display_mode"] else "inline")
        except MATH_ERRORS:
            pass
    return str(escape(source))


def render_empty_lines(state: StateCore) -> None:
    # Milkdown writes a lone <br /> to preserve empty paragraphs on reload.
    for opening, inline in pairwise(state.tokens):
        if (
            opening.type in {"paragraph_open", "td_open", "th_open"}
            and inline.type == "inline"
            and EMPTY_LINE_PLACEHOLDER.fullmatch(inline.content)
        ):
            inline.children = [Token("hardbreak", "br", 0)]


PARSER = (
    MarkdownIt("commonmark", {"html": False, "highlight": highlight_code})
    .enable(["table", "strikethrough"])
    .use(tasklists_plugin)
    .use(footnote_plugin)
    .use(dollarmath_plugin, renderer=render_math, allow_labels=False)
)
PARSER.core.ruler.after("inline", "milkdown_empty_line", render_empty_lines)


def render_markdown(source: str, *, namespace: str = "") -> str:
    return render_markdown_with_toc(source, namespace=namespace)[0]


def render_inline_latex(source: str, *, multiline: bool = False) -> str:
    """Render plain text with inline $...$ LaTeX into sanitized HTML."""
    text = str(source or "")
    if not text:
        return mark_safe("")

    def format_plain(chunk: str) -> str:
        escaped = str(escape(chunk))
        if multiline:
            return escaped.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
        return escaped

    parts: list[str] = []
    cursor = 0
    for match in INLINE_LATEX_TOKEN.finditer(text):
        if match.start() > cursor:
            parts.append(format_plain(text[cursor:match.start()]))
        token = match.group(0)
        if token == r"\$":
            parts.append("$")
        else:
            expr = match.group(1)
            rendered = None
            if len(expr) <= 2_000:
                try:
                    rendered = INLINE_MATH_SANITIZER.clean(_convert_math(expr, display="inline"))
                except MATH_ERRORS:
                    rendered = None
            parts.append(rendered if rendered else str(escape(token)))
        cursor = match.end()
    if cursor < len(text):
        parts.append(format_plain(text[cursor:]))
    return mark_safe("".join(parts))


def markdown_excerpt(source: str) -> str:
    for opening, inline in pairwise(PARSER.parse(source)):
        if opening.type == "paragraph_open" and inline.type == "inline":
            text = "".join(
                " "
                if child.type in {"softbreak", "hardbreak"}
                else f"${child.content}$"
                if child.type == "math_inline"
                else child.content
                for child in inline.children or ()
                if child.type in {"text", "code_inline", "math_inline", "softbreak", "hardbreak"}
            ).strip()
            if text:
                return text
    return ""


def _heading_tokens(source: str, tokens: list[Token], namespace: str) -> list[dict]:
    prefix = f"{namespace}-" if namespace else ""
    line_offsets = [0, *(match.end() for match in re.finditer(r"\r\n|\r|\n", source)), len(source)]
    roots = [token for token in tokens if token.type == "heading_open" and token.level == 0 and token.map]
    section_ends = {id(first): line_offsets[second.map[0]] for first, second in pairwise(roots)}
    subtree_ends: dict[int, int] = {}
    for root_index, current in enumerate(roots):
        current_level = int(current.tag[1:])
        for following in roots[root_index + 1 :]:
            if int(following.tag[1:]) <= current_level:
                subtree_ends[id(current)] = line_offsets[following.map[0]]
                break
    headings = []
    used = set()
    suffixes = {}
    for index, token in enumerate(tokens):
        if token.type != "heading_open":
            continue
        children = tokens[index + 1].children or ()
        title = " ".join("".join(
            child.content for child in children
            if child.type in {"text", "code_inline", "math_inline", "image"}
        ).split())
        if not title:
            continue
        base = f"{prefix}bagian-{slugify(title, allow_unicode=True) or 'judul'}"
        anchor = base
        suffix = suffixes.get(base, 1)
        while anchor in used:
            suffix += 1
            anchor = f"{base}-{suffix}"
        suffixes[base] = suffix
        used.add(anchor)
        token.attrSet("id", anchor)
        heading = {"anchor": anchor, "title": title, "level": token.tag[1:]}
        if token.level == 0 and token.map:
            heading["source_start"] = line_offsets[token.map[1]]
            heading["source_end"] = section_ends.get(id(token), len(source))
            heading["subtree_end"] = subtree_ends.get(id(token), len(source))
        headings.append(heading)
    return headings


def markdown_headings(source: str) -> list[dict]:
    return _heading_tokens(source, PARSER.parse(source), "")


def markdown_code_blocks(source: str) -> list[dict]:
    """Return 1-indexed non-mermaid code blocks with line lists and fingerprints."""
    tokens = PARSER.parse(source)
    headings_by_token: dict[int, dict] = {}
    headings = _heading_tokens(source, tokens, "")
    heading_iter = iter(headings)
    for index, token in enumerate(tokens):
        if token.type != "heading_open":
            continue
        children = tokens[index + 1].children or ()
        title = " ".join("".join(
            child.content for child in children
            if child.type in {"text", "code_inline", "math_inline", "image"}
        ).split())
        if title:
            headings_by_token[index] = next(heading_iter)

    blocks = []
    current_heading: dict | None = None
    block_index = 0
    for index, token in enumerate(tokens):
        if index in headings_by_token:
            current_heading = headings_by_token[index]
            continue
        if token.type not in {"fence", "code_block"}:
            continue
        info = (token.info or "").strip().split()
        language = info[0] if info else ""
        if language.lower() == "mermaid":
            continue
        raw = token.content.replace("\r\n", "\n").replace("\r", "\n")
        if raw.endswith("\n"):
            raw = raw[:-1]
        lines = raw.split("\n")
        block_index += 1
        blocks.append(
            {
                "index": block_index,
                "language": language,
                "lines": lines,
                "line_count": len(lines),
                "heading_anchor": current_heading["anchor"] if current_heading else "",
                "heading_title": current_heading["title"] if current_heading else "",
                "fingerprint": sha256("\n".join(lines).encode()).hexdigest(),
            }
        )
    return blocks


def render_markdown_with_toc(source: str, *, namespace: str = "") -> tuple[str, list[dict]]:
    env = {"docId": namespace} if namespace else {}
    tokens = PARSER.parse(source, env)
    headings = _heading_tokens(source, tokens, namespace)
    html = PARSER.renderer.render(tokens, PARSER.options, env)
    return mark_safe(SANITIZER.clean(html)), headings


def markdown_image_sources(source: str):
    for token in PARSER.parse(source):
        for child in token.children or ():
            if child.type == "image":
                yield child.attrGet("src")
