from io import BytesIO
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from PIL import Image, ImageOps

from .markdown import markdown_image_sources
from .models import ArticleImage, StudyPost

MAX_UPLOAD_SIZE = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
IMAGE_FORMATS = ("JPEG", "PNG", "WEBP")


def prepare_article_image(upload) -> ContentFile:
    """Decode and re-encode images so only a supported raster format is served."""
    if upload is None:
        raise ValidationError("Pilih file gambar.")
    if upload.size > MAX_UPLOAD_SIZE:
        raise ValidationError("Ukuran file gambar maksimal 5 MB.")

    output = BytesIO()
    try:
        with Image.open(upload, formats=IMAGE_FORMATS) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValidationError("Resolusi gambar maksimal 20 megapiksel.")
            if getattr(image, "is_animated", False):
                raise ValidationError("Gunakan gambar statis.")
            photo = ImageOps.exif_transpose(image)
            photo.thumbnail((2400, 2400))
            mode = "RGBA" if photo.mode in {"LA", "RGBA", "PA"} or "transparency" in photo.info else "RGB"
            photo.convert(mode).save(output, format="WEBP", quality=90)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("Gunakan gambar JPEG, PNG, atau WebP yang valid.") from exc
    return ContentFile(output.getvalue())


def sync_article_images(note: StudyPost, user) -> None:
    """Claim referenced uploads and update their visibility with the saved article."""
    image_ids = set()
    if (
        note.post_type == StudyPost.PostType.ARTICLE
        and note.content_format == StudyPost.ContentFormat.MARKDOWN
    ):
        template_id = UUID(int=0)
        prefix, _, suffix = reverse("articles:image", args=[template_id]).rpartition(str(template_id))
        if prefix in note.content:
            for source in markdown_image_sources(note.content):
                if source and source.startswith(prefix) and source.endswith(suffix):
                    try:
                        image_ids.add(UUID(source[len(prefix):-len(suffix)]))
                    except ValueError:
                        continue

    changed_at = timezone.now()
    note.inline_images.filter(is_embedded=True).exclude(pk__in=image_ids).update(
        is_embedded=False, updated_at=changed_at,
    )
    if image_ids:
        ArticleImage.objects.filter(pk__in=image_ids).filter(
            Q(note=note, is_embedded=False) | Q(note__isnull=True, uploader=user)
        ).update(note=note, is_embedded=True, updated_at=changed_at)
