from django.db.models import Count, IntegerField, OuterRef, Prefetch, Q, Subquery, Sum
from django.db.models.functions import Coalesce

from articles.markdown import markdown_excerpt
from articles.models import StudyPost
from articles.permissions import can_read_note, readable_notes
from articles.sections import resolve_heading

from .models import BodyFormat, Reply, Thread, ThreadVote


def readable_threads(user):
    return Thread.objects.filter(
        (Q(heading_anchor="") & Q(pdf_page__isnull=True))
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
