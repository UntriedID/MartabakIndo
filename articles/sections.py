import re
from hashlib import sha256

from django.core.exceptions import ValidationError

from .markdown import MAX_MARKDOWN_LENGTH, markdown_code_blocks, markdown_headings
from .models import StudyPost


def has_markdown_sections(note: StudyPost) -> bool:
    return (
        note.post_type == StudyPost.PostType.ARTICLE
        and note.content_format == StudyPost.ContentFormat.MARKDOWN
    )


def section_source(source: str, heading: dict) -> str:
    return source[heading["source_start"]:heading["source_end"]]


def heading_embed_source(source: str, heading: dict) -> str:
    """Return the heading body including nested subheadings up to the next equal/higher heading."""
    end = heading.get("subtree_end", heading["source_end"])
    return source[heading["source_start"]:end]


def _fingerprint(source: str, heading: dict) -> str | None:
    if "source_start" not in heading:
        return None
    return sha256(_section_text(section_source(source, heading)).encode()).hexdigest()


def heading_fingerprint(source: str, headings: list[dict], heading: dict) -> str | None:
    """Return an extra identifier for repeated titles, or None if ambiguous."""
    matches = [candidate for candidate in headings if candidate["title"] == heading["title"]]
    if len(matches) == 1:
        return ""
    fingerprint = _fingerprint(source, heading)
    if fingerprint and sum(_fingerprint(source, candidate) == fingerprint for candidate in matches) == 1:
        return fingerprint
    return None


def resolve_heading(source: str, headings: list[dict], title: str, fingerprint: str) -> dict | None:
    matches = [heading for heading in headings if heading["title"] == title]
    if fingerprint:
        matches = [heading for heading in matches if _fingerprint(source, heading) == fingerprint]
    return matches[0] if len(matches) == 1 else None


def article_headings(note: StudyPost) -> list[dict]:
    return markdown_headings(note.content) if has_markdown_sections(note) else []


def article_code_blocks(note: StudyPost) -> list[dict]:
    return markdown_code_blocks(note.content) if has_markdown_sections(note) else []


def code_block_excerpt(block: dict, line_start: int, line_end: int) -> str:
    """Extract a clean capped snippet of the selected 1-based line range from a code block."""
    selected = block["lines"][line_start - 1 : line_end]
    return "\n".join(selected)[:600]


def _section_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")


def replace_section(source: str, headings: list[dict], heading: dict, replacement: str) -> str:
    original = _section_text(section_source(source, heading))
    replacement = _section_text(replacement)
    if original == replacement or (not original.strip() and not replacement.strip()):
        raise ValidationError("Usulan harus mengubah isi bagian.")
    start, end = heading["source_start"], heading["source_end"]
    before, after = source[:start], source[end:]
    ending = re.search(r"\r\n|\r|\n", source)
    newline = ending[0] if ending else "\n"
    body = newline + replacement.replace("\n", newline) + newline * 2 if replacement.strip() else newline
    if not before.endswith(("\r", "\n")):
        body = newline + body
    candidate = before + body + after
    if len(candidate) > MAX_MARKDOWN_LENGTH:
        raise ValidationError(f"Artikel maksimal {MAX_MARKDOWN_LENGTH:,} karakter.")
    previous = [(item["anchor"], item["level"], item["title"]) for item in headings]
    updated = [(item["anchor"], item["level"], item["title"]) for item in markdown_headings(candidate)]
    if previous != updated:
        raise ValidationError("Usulan hanya dapat mengubah isi bagian. Pertahankan semua judul dan tutup blok kode.")
    return candidate
