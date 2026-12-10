from django.db.models import Case, Q, When

from core.fuzzy import fuzzy_title_matches

from .models import StudyPost


def note_matches(query: str) -> Q:
    return (
        Q(title__icontains=query)
        | Q(summary__icontains=query)
        | Q(content__icontains=query)
        | Q(subject__icontains=query)
        | Q(topic__name__icontains=query)
        | Q(lecturer__icontains=query)
        | Q(lecturer_profile__name__icontains=query)
        | Q(course__name__icontains=query)
        | Q(course__code__icontains=query)
        | Q(tags__name__icontains=query)
    )


def _search_fields(posts, compact):
    if compact:
        return posts.only("public_id", "title", "post_type")
    return posts.select_related("author", "course").prefetch_related("tags")


def search_public_notes(query: str, *, compact=False):
    return (
        _search_fields(StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED), compact)
        .filter(note_matches(query))
        .order_by(Case(When(title__icontains=query, then=0), default=1), "-created_at", "-pk")
        .distinct()
    )


def fuzzy_public_notes(query: str, *, compact=False):
    return fuzzy_title_matches(query, _search_fields(StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED), compact))
