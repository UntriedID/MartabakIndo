from django import template

from articles.models import StudyPost

register = template.Library()


@register.inclusion_tag("articles/partials/latest_notes.html")
def latest_notes(user):
    """Supply the public notes section on the homepage."""
    latest = (
        StudyPost.objects.filter(status=StudyPost.Status.PUBLISHED)
        .select_related("author", "course")
        .prefetch_related("tags")
        .order_by("-created_at")[:6]
    )
    return {"latest": latest, "user": user}
