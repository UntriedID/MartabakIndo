from django.db.models import Count, IntegerField, OuterRef, Prefetch, Q, Subquery, Sum
from django.db.models.functions import Coalesce

from articles.markdown import markdown_excerpt
from articles.models import StudyPost
from articles.permissions import can_read_note, readable_notes
from articles.sections import resolve_heading

from .models import BodyFormat, Reply, Thread, ThreadVote


def readable_threads(user):
    return Thread.objects.filter(
        (Q(heading_anchor="") & Q(pdf_page__isnull=True) & Q(code_line_start__isnull=True))
        | Q(note__in=StudyPost.objects.filter(readable_notes(user)))
    )


def can_read_thread(user, thread: Thread) -> bool:
    return not thread.is_note_discussion or (
        thread.note is not None and can_read_note(user, thread.note)
    )


def _thread_score_subquery():
    return Coalesce(
        Subquery(
            ThreadVote.objects.filter(thread=OuterRef("pk"))
            .values("thread")
            .annotate(total=Sum("value"))
            .values("total"),
            output_field=IntegerField(),
        ),
        0,
    )


def article_thread_panels(note: StudyPost, headings: list[dict]) -> tuple[dict, list[Thread]]:
    threads = (
        note.thread_set.exclude(heading_anchor="")
        .select_related("author")
        .annotate(reply_count=Count("replies", distinct=True), vote_score=_thread_score_subquery())
        .prefetch_related(Prefetch(
            "replies", queryset=Reply.objects.select_related("author").order_by("-created_at", "-pk")[:2],
            to_attr="recent_replies",
        ))
    )
    attached = {heading["anchor"]: [] for heading in headings}
    detached = []
    for thread in threads:
        thread.excerpt = markdown_excerpt(thread.body) if thread.body_format == BodyFormat.MARKDOWN else thread.body
        for reply in thread.recent_replies:
            reply.excerpt = markdown_excerpt(reply.body) if reply.body_format == BodyFormat.MARKDOWN else reply.body
        heading = resolve_heading(note.content, headings, thread.heading_title, thread.heading_fingerprint)
        if heading:
            attached[heading["anchor"]].append(thread)
        else:
            detached.append(thread)
    return attached, detached


def pdf_thread_panels(note: StudyPost) -> tuple[list[Thread], list[dict]]:
    """Return PDF-anchored threads and per-page counts for the side-by-side workspace."""
    threads = list(
        note.thread_set.filter(pdf_page__isnull=False)
        .select_related("author", "note_file")
        .annotate(reply_count=Count("replies", distinct=True), vote_score=_thread_score_subquery())
        .prefetch_related(Prefetch(
            "replies", queryset=Reply.objects.select_related("author").order_by("-created_at", "-pk")[:2],
            to_attr="recent_replies",
        ))
        .order_by("pdf_page", "-created_at", "-pk")
    )
    page_counts: dict[int, int] = {}
    for thread in threads:
        thread.excerpt = markdown_excerpt(thread.body) if thread.body_format == BodyFormat.MARKDOWN else thread.body
        for reply in thread.recent_replies:
            reply.excerpt = markdown_excerpt(reply.body) if reply.body_format == BodyFormat.MARKDOWN else reply.body
        page_counts[thread.pdf_page] = page_counts.get(thread.pdf_page, 0) + 1
    page_groups = [
        {"page": page, "count": count}
        for page, count in sorted(page_counts.items())
    ]
    return threads, page_groups


def article_code_thread_panels(note: StudyPost, code_blocks: list[dict]) -> tuple[list[dict], list[Thread]]:
    """Group code-line discussions by resolved (block_index, line_end) and collect detached ones."""
    threads = list(
        note.thread_set.filter(code_line_start__isnull=False)
        .select_related("author")
        .annotate(reply_count=Count("replies", distinct=True), vote_score=_thread_score_subquery())
        .prefetch_related(Prefetch(
            "replies", queryset=Reply.objects.select_related("author").order_by("-created_at", "-pk")[:2],
            to_attr="recent_replies",
        ))
        .order_by("code_block_index", "code_line_start", "code_line_end", "created_at", "pk")
    )
    by_fingerprint: dict[str, list[dict]] = {}
    by_index: dict[int, dict] = {}
    for block in code_blocks:
        by_index[block["index"]] = block
        by_fingerprint.setdefault(block["fingerprint"], []).append(block)

    grouped: dict[tuple[int, int], dict] = {}
    detached: list[Thread] = []
    for thread in threads:
        thread.excerpt = markdown_excerpt(thread.body) if thread.body_format == BodyFormat.MARKDOWN else thread.body
        for reply in thread.recent_replies:
            reply.excerpt = markdown_excerpt(reply.body) if reply.body_format == BodyFormat.MARKDOWN else reply.body

        resolved_block = None
        if thread.code_block_fingerprint:
            fp_matches = by_fingerprint.get(thread.code_block_fingerprint, [])
            if len(fp_matches) == 1:
                resolved_block = fp_matches[0]
            elif len(fp_matches) > 1 and thread.code_block_index:
                resolved_block = next(
                    (item for item in fp_matches if item["index"] == thread.code_block_index),
                    fp_matches[0],
                )
        if resolved_block is None and thread.code_block_index:
            candidate = by_index.get(thread.code_block_index)
            if candidate and thread.code_line_start <= candidate["line_count"]:
                resolved_block = candidate

        line_end = thread.code_line_end or thread.code_line_start
        if resolved_block is None or line_end > resolved_block["line_count"]:
            detached.append(thread)
            continue

        key = (resolved_block["index"], line_end)
        if key not in grouped:
            grouped[key] = {
                "block_index": resolved_block["index"],
                "language": resolved_block["language"],
                "line_start": thread.code_line_start,
                "line_end": line_end,
                "anchor": f"kode-{resolved_block['index']}-baris-{line_end}",
                "threads": [],
            }
        grouped[key]["threads"].append(thread)

    groups = [grouped[key] for key in sorted(grouped)]
    return groups, detached


def heading_discussions(headings, entries):
    """Group replies under current headings and keep detached discussions readable."""
    sections = {heading["anchor"]: {**heading, "entries": []} for heading in headings}
    general = []
    for entry in entries:
        section = sections.get(entry.heading_anchor)
        if section and section["title"] == entry.heading_title:
            section["entries"].append(entry)
        else:
            general.append(entry)
    return list(sections.values()), general
