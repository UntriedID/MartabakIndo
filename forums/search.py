from django.contrib.auth.models import AnonymousUser
from django.db.models import Case, Q, When

from core.fuzzy import fuzzy_title_matches

from .discussions import readable_threads


def thread_matches(query: str) -> Q:
    return Q(title__icontains=query) | Q(body__icontains=query)


def _search_threads(compact):
    threads = readable_threads(AnonymousUser())
    if compact:
        return threads.only("public_id", "title", "is_bounty")
    return threads.select_related("author")


def search_public_threads(query: str, *, compact=False):
    return (
        _search_threads(compact)
        .filter(
            thread_matches(query)
            | Q(heading_title__icontains=query)
            | Q(pdf_part__icontains=query)
            | Q(code_excerpt__icontains=query)
        )
        .order_by(Case(When(title__icontains=query, then=0), default=1), "-created_at", "-pk")
    )


def fuzzy_public_threads(query: str, *, compact=False):
    return fuzzy_title_matches(query, _search_threads(compact))
