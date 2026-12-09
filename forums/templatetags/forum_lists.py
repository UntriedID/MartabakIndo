from django import template
from django.db.models import Count, IntegerField, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce

from articles.markdown import markdown_excerpt
from forums.discussions import readable_threads
from forums.models import BodyFormat, ThreadVote

register = template.Library()


@register.inclusion_tag("forums/partials/latest_threads.html", takes_context=True)
def latest_threads(context):
    """Supply the latest readable forum discussions on the homepage."""
    user = context["user"]
    vote_score_subquery = Coalesce(
        Subquery(
            ThreadVote.objects.filter(thread=OuterRef("pk"))
            .values("thread")
            .annotate(total=Sum("value"))
            .values("total"),
            output_field=IntegerField(),
        ),
        0,
    )
    threads = list(
        readable_threads(user)
        .filter(is_bounty=False)
        .select_related("author", "note")
        .annotate(
            reply_count=Count("replies", distinct=True),
            vote_score=vote_score_subquery,
        )
        .order_by("-created_at", "-pk")[:5]
    )
    user_votes = (
        dict(
            ThreadVote.objects.filter(user=user, thread__in=threads).values_list("thread_id", "value")
        )
        if user.is_authenticated and threads
        else {}
    )
    for thread in threads:
        thread.excerpt = (
            markdown_excerpt(thread.body)
            if thread.body_format == BodyFormat.MARKDOWN
            else thread.body
        )
        thread.user_vote = user_votes.get(thread.pk, 0)
    return {
        "threads": threads,
        "user": user,
        "request": context["request"],
        "csrf_token": context.get("csrf_token"),
    }
