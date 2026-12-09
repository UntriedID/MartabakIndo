from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.http import require_POST, require_safe

from articles.images import prepare_article_image, referenced_image_ids

from .discussions import can_read_thread
from .models import BodyFormat, ForumImage, Thread


def claim_forum_images(entry, uploader):
    if entry.body_format != BodyFormat.MARKDOWN:
        return
    image_ids = referenced_image_ids(entry.body, "forums:image")
    if image_ids:
        association = {"thread": entry} if isinstance(entry, Thread) else {"reply": entry}
        ForumImage.objects.filter(
            pk__in=image_ids, uploader=uploader, thread__isnull=True, reply__isnull=True,
        ).update(**association, updated_at=now())


@login_required
@require_POST
def upload_image(request):
    try:
        file = prepare_article_image(request.FILES.get("image"))
    except ValidationError as exc:
        return JsonResponse({"message": exc.messages[0]}, status=400)

    with transaction.atomic():
        abandoned = ForumImage.objects.select_for_update().filter(
            uploader=request.user, thread__isnull=True, reply__isnull=True,
            created_at__lt=now() - timedelta(days=7),
        )
        ForumImage.objects.filter(
            pk__in=list(abandoned.values_list("pk", flat=True)),
            thread__isnull=True, reply__isnull=True,
        ).delete()

    image = ForumImage(uploader=request.user)
    image.file.save(f"{image.pk}.webp", file, save=False)
    try:
        image.save()
    except DatabaseError:
        image.file.delete(save=False)
        raise
    return JsonResponse({"url": reverse("forums:image", args=[image.pk])}, status=201)


@require_safe
def forum_image(request, image_id):
    image = get_object_or_404(ForumImage.objects.select_related("thread__note", "reply__thread__note"), pk=image_id)
    entry = image.thread or image.reply
    user = request.user
    if entry and not can_read_thread(user, entry if isinstance(entry, Thread) else entry.thread):
        raise Http404
    is_public = (
        entry
        and entry.body_format == BodyFormat.MARKDOWN
        and image.pk in referenced_image_ids(entry.body, "forums:image")
    )
    owner_id = entry.author_id if entry else image.uploader_id
    if not is_public and not (user.is_authenticated and (user.pk == owner_id or user.is_staff)):
        raise Http404

    try:
        file = image.file.open("rb")
    except OSError as exc:
        raise Http404 from exc
    response = FileResponse(file, content_type="image/webp")
    response["Cache-Control"] = "private, no-store"
    return response
