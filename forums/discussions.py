from django.db.models import Count, IntegerField, OuterRef, Prefetch, Q, Subquery, Sum
from django.db.models.functions import Coalesce

from articles.markdown import markdown_excerpt
from articles.models import StudyPost
from articles.permissions import can_read_note, readable_notes
from articles.sections import resolve_heading

from .models import BodyFormat, Reply, Thread, ThreadVote


def readable_threads(user):
    return Thread.objects.filter(
        Q(heading_anchor="") | Q(note__in=StudyPost.objects.filter(readable_notes(user)))
    )


def can_read_thread(user, thread: Thread) -> bool:
    return not thread.heading_anchor or (thread.note is not None and can_read_note(user, thread.note))


def article_thread_panels(note: StudyPost, headings: list[dict]) -> tuple[dict, list[Thread]]:
    score_subquery = Coalesce(
        Subquery(
            ThreadVote.objects.filter(thread=OuterRef("pk"))
            .values("thread")
            .annotate(total=Sum("value"))
            .values("total"),
            output_field=IntegerField(),
        ),
        0,
    )
    threads = (
        note.thread_set.exclude(heading_anchor="")
        .select_related("author")
        .annotate(reply_count=Count("replies", distinct=True), vote_score=score_subquery)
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
