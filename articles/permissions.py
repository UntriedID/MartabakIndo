from django.db.models import Q

from .models import StudyPost


def readable_notes(user) -> Q:
    if user.is_authenticated and user.is_staff:
        return Q(pk__isnull=False)
    public = Q(status=StudyPost.Status.PUBLISHED)
    return public | Q(author=user) if user.is_authenticated else public


def can_read_note(user, note: StudyPost) -> bool:
    return note.status == StudyPost.Status.PUBLISHED or (
        user.is_authenticated and (note.author_id == user.pk or user.is_staff)
    )
