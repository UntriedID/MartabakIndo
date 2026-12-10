"""Obsidian-style inline note and section transclusion (![[note:uuid#section|label]])."""

from html import unescape
import re
from uuid import UUID

from django.db.models import Case, When
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.text import slugify

from .markdown import render_inline_latex, render_markdown, render_markdown_with_toc
from .models import StudyPost
from .permissions import can_read_note
from .sections import article_headings, heading_embed_source

MAX_EMBED_DEPTH = 2
MAX_EMBEDS_PER_DOC = 10

TRANSCLUSION_PARAGRAPH = re.compile(
    r"<p>!\[\[([^\n<>\]|]+?)(?:\|([^\n<>\]]+))?\]\]</p>"
)


def _find_target_note(ref: str, viewer) -> StudyPost | None:
    cleaned = ref.strip()
    if not cleaned:
        return None
    qs = StudyPost.objects.select_related("author", "course").prefetch_related("files")
    if cleaned.lower().startswith("note:"):
        raw_uuid = cleaned[5:].strip()
        try:
            note_uuid = UUID(raw_uuid)
        except ValueError:
            return None
        candidate = qs.filter(public_id=note_uuid).first()
    else:
        candidate = (
            qs.filter(title__iexact=cleaned)
            .order_by(
                Case(When(status=StudyPost.Status.PUBLISHED, then=0), default=1),
                "-updated_at",
                "-pk",
            )
            .first()
        )
    if candidate is None or not can_read_note(viewer, candidate):
        return None
    return candidate


def _find_target_heading(note: StudyPost, section_ref: str) -> dict | None:
    cleaned = section_ref.strip()
    if not cleaned:
        return None
    headings = article_headings(note)
    folded = cleaned.casefold()
    cleaned_slug = slugify(cleaned, allow_unicode=True)
    for heading in headings:
        anchor = heading["anchor"]
        short_anchor = anchor.removeprefix("bagian-")
        if (
            anchor == cleaned
            or short_anchor == cleaned
            or heading["title"].casefold() == folded
            or (cleaned_slug and short_anchor == cleaned_slug)
        ):
            return heading
    return None


def _render_transclusion_card(
    *,
    target: StudyPost | None = None,
    heading: dict | None = None,
    custom_label: str = "",
    body_html: str = "",
    preview_url: str = "",
    preview_name: str = "",
    summary_html: str = "",
    error_message: str = "",
) -> str:
    target_url = ""
    if target is not None:
        target_url = target.get_absolute_url()
        if heading is not None:
            target_url = f"{target_url}#{heading['anchor']}"
    return render_to_string(
        "articles/partials/note_transclusion.html",
        {
            "target": target,
            "target_url": target_url,
            "target_title_html": render_inline_latex(target.title) if target is not None else "",
            "heading": heading,
            "custom_label": custom_label,
            "body_html": mark_safe(body_html) if body_html else "",
            "preview_url": preview_url,
            "preview_name": preview_name,
            "summary_html": mark_safe(summary_html) if summary_html else "",
            "error_message": error_message,
        },
    )


def resolve_note_transclusions(
    html: str,
    viewer,
    *,
    visited_ids: frozenset[int] = frozenset(),
    depth: int = 0,
    namespace_prefix: str = "semat",
) -> str:
    """Replace standalone ![[...]] paragraphs in sanitized Markdown HTML with transclusion cards."""
    raw_html = str(html)
    if "![[" not in raw_html:
        return mark_safe(raw_html)

    embed_counter = 0

    def replace_match(match: re.Match[str]) -> str:
        nonlocal embed_counter
        embed_counter += 1
        if embed_counter > MAX_EMBEDS_PER_DOC:
            return _render_transclusion_card(
                error_message="Batas maksimum catatan disematkan pada halaman ini telah tercapai.",
            )

        raw_target = unescape(match.group(1)).strip()
        custom_label = unescape(match.group(2)).strip()[:160] if match.group(2) else ""
        note_ref, _, section_ref = raw_target.partition("#")

        target = _find_target_note(note_ref, viewer)
        if target is None:
            return _render_transclusion_card(
                error_message="Catatan yang disematkan tidak tersedia atau bersifat privat.",
            )

        if target.pk in visited_ids or depth >= MAX_EMBED_DEPTH:
            return _render_transclusion_card(
                target=target,
                custom_label=custom_label,
                error_message="Referensi berulang tidak dapat disematkan lagi di sini.",
            )

        heading = None
        body_html = ""
        preview_url = ""
        preview_name = ""
        summary_html = ""
        error_message = ""
        next_visited = visited_ids | {target.pk}
        nested_namespace = f"{namespace_prefix}-{depth}-{embed_counter}-{target.pk}"

        if target.post_type == StudyPost.PostType.ARTICLE:
            if section_ref.strip():
                heading = _find_target_heading(target, section_ref)
                if heading is None or "source_start" not in heading:
                    error_message = "Bagian yang dirujuk tidak ditemukan pada catatan sumber."
                else:
                    raw_slice = heading_embed_source(target.content, heading)
                    rendered = str(render_markdown(raw_slice, namespace=nested_namespace))
                    body_html = str(
                        resolve_note_transclusions(
                            rendered,
                            viewer,
                            visited_ids=next_visited,
                            depth=depth + 1,
                            namespace_prefix=nested_namespace,
                        )
                    )
            elif target.content_format == StudyPost.ContentFormat.MARKDOWN:
                rendered = str(render_markdown(target.content, namespace=nested_namespace))
                body_html = str(
                    resolve_note_transclusions(
                        rendered,
                        viewer,
                        visited_ids=next_visited,
                        depth=depth + 1,
                        namespace_prefix=nested_namespace,
                    )
                )
            else:
                body_html = render_to_string(
                    "articles/partials/article_body.html",
                    {"source": target.content, "content_format": target.content_format},
                )
        else:
            first_file = target.files.first()
            if first_file is not None:
                preview_url = reverse("articles:preview", args=[target.public_id, first_file.public_id])
                preview_name = first_file.original_name
            if target.summary:
                summary_html = str(render_inline_latex(target.summary, multiline=True))

        return _render_transclusion_card(
            target=target,
            heading=heading,
            custom_label=custom_label,
            body_html=body_html,
            preview_url=preview_url,
            preview_name=preview_name,
            summary_html=summary_html,
            error_message=error_message,
        )

    return mark_safe(TRANSCLUSION_PARAGRAPH.sub(replace_match, raw_html))


def render_markdown_with_embeds(
    source: str,
    viewer,
    *,
    host_note_id: int | None = None,
    namespace: str = "",
) -> tuple[str, list[dict]]:
    """Render Markdown, extract TOC headings, and expand Obsidian-style ![[...]] transclusions."""
    html, headings = render_markdown_with_toc(source, namespace=namespace)
    visited = frozenset({host_note_id}) if host_note_id is not None else frozenset()
    resolved = resolve_note_transclusions(
        html,
        viewer,
        visited_ids=visited,
        depth=0,
        namespace_prefix=f"{namespace}-semat" if namespace else "semat",
    )
    return resolved, headings


def preview_note_transclusions(
    source: str,
    viewer,
    *,
    host_note_id: int | None = None,
) -> tuple[int, str, list[dict[str, str]]]:
    """Render sanitized transclusion cards for standalone ![[...]] paragraphs in Markdown source."""
    if not source or ("![[" not in source and r"!\[\[" not in source and r"\!\[\[" not in source):
        return 0, "", []
    rendered_html = str(render_markdown(source, namespace="pratinjau"))
    matches = list(TRANSCLUSION_PARAGRAPH.finditer(rendered_html))
    if not matches:
        return 0, "", []
    visited = frozenset({host_note_id}) if host_note_id is not None else frozenset()
    items: list[dict[str, str]] = []
    for idx, match in enumerate(matches[:MAX_EMBEDS_PER_DOC], start=1):
        paragraph = match.group(0)
        token_text = unescape(paragraph[3:-4])
        card_html = str(
            resolve_note_transclusions(
                paragraph,
                viewer,
                visited_ids=visited,
                depth=0,
                namespace_prefix=f"pratinjau-semat-{idx}",
            )
        )
        items.append({"token": token_text, "html": card_html})
    if len(matches) > MAX_EMBEDS_PER_DOC:
        items.append(
            {
                "token": "",
                "html": _render_transclusion_card(
                    error_message="Batas maksimum catatan disematkan pada halaman ini telah tercapai.",
                ),
            }
        )
    cards_html = "\n".join(item["html"] for item in items)
    return min(len(matches), MAX_EMBEDS_PER_DOC), cards_html, items
