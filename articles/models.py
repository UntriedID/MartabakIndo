from uuid import uuid4

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse


class Semester(models.Model):
    number = models.PositiveSmallIntegerField("Semester", unique=True)
    name = models.CharField("Nama", max_length=40, blank=True)

    class Meta:
        ordering = ("number",)

    def __str__(self):
        return self.name or f"Semester {self.number}"


class Course(models.Model):
    semester = models.ForeignKey(
        Semester, on_delete=models.CASCADE, related_name="courses"
    )
    code = models.CharField("Kode mata kuliah", max_length=20, blank=True)
    name = models.CharField("Mata kuliah", max_length=120)

    class Meta:
        ordering = ("semester__number", "name")
        unique_together = (("semester", "name"),)

    def __str__(self):
        return f"{self.name} · {self.semester}"


class Tag(models.Model):
    name = models.CharField("Tag", max_length=40, unique=True)
    slug = models.SlugField(unique=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


def note_file_upload_path(instance, filename):
    return f"notes/{instance.note_id}/{filename}"


class StudyPost(models.Model):
    class PostType(models.TextChoices):
        PDF = "pdf", "PDF"
        ARTICLE = "article", "Artikel"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draf"
        PUBLISHED = "published", "Publik"
        HIDDEN = "hidden", "Disembunyikan"

    class ContentFormat(models.TextChoices):
        LEGACY = "legacy", "Format lama"
        MARKDOWN = "markdown", "Markdown"

    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="study_posts",
    )
    title = models.TextField("Judul")
    post_type = models.CharField(
        "Jenis catatan",
        max_length=20,
        choices=PostType.choices,
        default=PostType.ARTICLE,
    )
    subject = models.CharField("Mata pelajaran atau topik", max_length=100, blank=True)
    semester = models.CharField("Semester", max_length=80, blank=True)
    course = models.ForeignKey(
        Course, on_delete=models.SET_NULL, null=True, blank=True, related_name="notes"
    )
    academic_year = models.CharField("Tahun ajaran", max_length=20, blank=True)
    lecturer = models.CharField("Dosen", max_length=120, blank=True)
    summary = models.TextField("Ringkasan", blank=True)
    content = models.TextField("Isi tulisan", blank=True)
    content_format = models.CharField(
        max_length=8, choices=ContentFormat.choices, default=ContentFormat.MARKDOWN
    )
    tags = models.ManyToManyField(Tag, blank=True, related_name="notes")
    status = models.CharField(
        "Status", max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    view_count = models.PositiveIntegerField("Dilihat", default=0)
    download_count = models.PositiveIntegerField("Diunduh", default=0)
    created_at = models.DateTimeField("Dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("Diperbarui", auto_now=True)

    class Meta:
        ordering = ("-updated_at", "-created_at")
        verbose_name = "catatan"
        verbose_name_plural = "catatan"

    def __str__(self):
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("articles:detail", args=[self.public_id])

    @property
    def average_rating(self):
        return self.ratings.aggregate(value=models.Avg("value"))["value"] or 0


class EditSuggestion(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Menunggu tinjauan"
        ACCEPTED = "accepted", "Diterima"
        REJECTED = "rejected", "Ditolak"
        WITHDRAWN = "withdrawn", "Ditarik"

    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    note = models.ForeignKey(StudyPost, on_delete=models.CASCADE, related_name="edit_suggestions")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="edit_suggestions")
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="reviewed_edit_suggestions",
    )
    heading_title = models.TextField()
    heading_fingerprint = models.CharField(max_length=64, blank=True)
    original = models.TextField(blank=True)
    replacement = models.TextField(blank=True)
    reason = models.TextField(max_length=2000)
    review_note = models.TextField(max_length=2000, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-pk")

    def __str__(self) -> str:
        return f"Saran edit · {self.heading_title}"

    def get_absolute_url(self) -> str:
        return reverse("articles:suggestion_detail", args=[self.note.public_id, self.public_id])


class NoteFile(models.Model):
    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    note = models.ForeignKey(StudyPost, on_delete=models.CASCADE, related_name="files")
    file = models.FileField("Berkas", upload_to=note_file_upload_path)
    original_name = models.CharField(max_length=255)
    position = models.PositiveSmallIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("position", "id")

    def __str__(self):
        return self.original_name


class ArticleImage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    note = models.ForeignKey(
        StudyPost, related_name="inline_images", on_delete=models.CASCADE, null=True, blank=True,
    )
    file = models.FileField(upload_to="article-images/")
    is_embedded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return str(self.id)


class Rating(models.Model):
    note = models.ForeignKey(
        StudyPost, on_delete=models.CASCADE, related_name="ratings"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="note_ratings"
    )
    value = models.PositiveSmallIntegerField(
        validators=(MinValueValidator(1), MaxValueValidator(5))
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("note", "author"), name="one_rating_per_note")
        ]


class Bookmark(models.Model):
    note = models.ForeignKey(
        StudyPost, on_delete=models.CASCADE, related_name="bookmarks"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="note_bookmarks"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("note", "user"), name="one_bookmark_per_note")
        ]
        ordering = ("-created_at",)


class Collection(models.Model):
    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="note_collections"
    )
    name = models.CharField("Nama koleksi", max_length=80)
    notes = models.ManyToManyField(StudyPost, through="CollectionItem", related_name="collections")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(fields=("user", "name"), name="unique_user_collection")
        ]

    def __str__(self):
        return self.name


class CollectionItem(models.Model):
    collection = models.ForeignKey(
        Collection, on_delete=models.CASCADE, related_name="items"
    )
    note = models.ForeignKey(
        StudyPost, on_delete=models.CASCADE, related_name="collection_items"
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("collection", "note"), name="one_note_per_collection"
            )
        ]


class Report(models.Model):
    class Reason(models.TextChoices):
        COPYRIGHT = "copyright", "Pelanggaran hak cipta"
        SPAM = "spam", "Spam"
        INAPPROPRIATE = "inappropriate", "Konten tidak pantas"
        WRONG_COURSE = "wrong_course", "Mata kuliah salah"
        OTHER = "other", "Lainnya"

    note = models.ForeignKey(
        StudyPost, on_delete=models.CASCADE, related_name="reports"
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="note_reports"
    )
    reason = models.CharField(max_length=24, choices=Reason.choices)
    details = models.CharField(max_length=500, blank=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("is_resolved", "-created_at")

    def __str__(self):
        return f"{self.get_reason_display()}: {self.note}"


class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    note = models.ForeignKey(
        StudyPost, on_delete=models.CASCADE, null=True, blank=True
    )
    message = models.CharField(max_length=240)
    target_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Notifikasi untuk {self.user}: {self.message[:40]}"

    def get_target_url(self) -> str:
        if self.target_url:
            return self.target_url
        if self.note_id:
            return self.note.get_absolute_url()
        return ""
