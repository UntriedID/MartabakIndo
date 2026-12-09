import re
from difflib import SequenceMatcher

from django.db.models import Case, Q, When


WORDS = re.compile(r"[^\W_]+")
FUZZY_CANDIDATES = 80
MIN_SIMILARITY = 0.75


def _similarity(query_words, title):
    query = " ".join(query_words)
    words = WORDS.findall(title[:240].casefold())
    matcher = SequenceMatcher(None, query, autojunk=False)
    score = 0.0
    for start in range(len(words)):
        phrase = " ".join(words[start:start + len(query_words)])
        for candidate in (phrase, phrase[:len(query)]):
            matcher.set_seq2(candidate)
            if matcher.quick_ratio() > score:
                score = max(score, matcher.ratio())
    return score


def fuzzy_title_matches(query, queryset):
    """Rank likely titles in Python after narrowing the public queryset in SQL."""
    words = WORDS.findall(query.casefold())
    if sum(map(len, words)) < 4:
        return []
    fragments = list(dict.fromkeys(
        word[index:index + 2] for word in words for index in range(len(word) - 1)
    ))[:12]
    if not fragments:
        return []

    hits = sum(
        Case(When(Q(title__icontains=part) | Q(title__icontains=part[::-1]), then=1), default=0)
        for part in fragments
    )
    candidates = queryset.alias(search_hits=hits).filter(search_hits__gt=0).order_by(
        "-search_hits", "-created_at", "-pk",
    )[:FUZZY_CANDIDATES]
    scored = [(_similarity(words, result.title), result) for result in candidates]
    scored.sort(key=lambda item: item[0], reverse=True)
    return [result for score, result in scored if score >= MIN_SIMILARITY]
