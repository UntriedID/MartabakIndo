import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from articles.markdown import render_inline_latex, render_markdown
from articles.models import StudyPost

register = template.Library()
INLINE_PATTERN = re.compile(r"(\*\*.+?\*\*|__.+?__|\*[^*]+?\*|==.+?==|`[^`]+`|\$[^$]+?\$)")


def format_inline(text):
    safe_text = str(escape(text))

    def replace(match):
        token = match.group(0)
        if token.startswith("**"):
            return "<strong>" + token[2:-2] + "</strong>"
        if token.startswith("__"):
            return "<u>" + token[2:-2] + "</u>"
        if token.startswith("*"):
            return "<em>" + token[1:-1] + "</em>"
        if token.startswith("=="):
            return "<mark>" + token[2:-2] + "</mark>"
        if token.startswith("`"):
            return "<code>" + token[1:-1] + "</code>"
        return '<span class="formula">' + token[1:-1] + "</span>"

    return INLINE_PATTERN.sub(replace, safe_text)


@register.filter
def study_markup(value):
    lines = str(value or "").splitlines()
    output = []
    list_type = None
    in_code = False
    code_lines = []

    def close_list():
        nonlocal list_type
        if list_type:
            output.append(f"</{list_type}>")
            list_type = None

    for raw_line in lines:
        line = raw_line.strip()
        if line.startswith("```"):
            close_list()
            if in_code:
                output.append("<pre><code>" + "<br>".join(str(escape(item)) for item in code_lines) + "</code></pre>")
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(raw_line)
            continue
        if not line:
            close_list()
            continue

        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            close_list()
            level = len(heading.group(1))
            output.append(f"<h{level}>{format_inline(heading.group(2))}</h{level}>")
            continue

        bullet = re.match(r"^-\s+(.+)$", line)
        numbered = re.match(r"^\d+[.)]\s+(.+)$", line)
        if bullet or numbered:
            current_type = "ul" if bullet else "ol"
            if list_type != current_type:
                close_list()
                output.append(f"<{current_type}>")
                list_type = current_type
            item = (bullet or numbered).group(1)
            checked = re.match(r"^\[([xX ])\]\s*(.*)$", item)
            if checked:
                icon = "☑" if checked.group(1).lower() == "x" else "☐"
                item = icon + " " + checked.group(2)
            output.append("<li>" + format_inline(item) + "</li>")
            continue

        close_list()
        if line.startswith("&gt; ") or line.startswith("> "):
            quote_text = line[5:] if line.startswith("&gt; ") else line[2:]
            output.append("<blockquote>" + format_inline(quote_text) + "</blockquote>")
        else:
            output.append("<p>" + format_inline(line) + "</p>")

    close_list()
    if in_code:
        output.append("<pre><code>" + "<br>".join(str(escape(item)) for item in code_lines) + "</code></pre>")
    return mark_safe("".join(output))


@register.filter
def article_markup(value, content_format):
    if content_format == StudyPost.ContentFormat.LEGACY:
        return study_markup(value)
    return render_markdown(value)


@register.filter
def inline_latex(value):
    return render_inline_latex(value)


@register.filter
def inline_latex_br(value):
    return render_inline_latex(value, multiline=True)
