from uuid import uuid4

from django.conf import settings
from django.db import models
from django.urls import reverse


class BodyFormat(models.TextChoices):
    PLAIN = "plain", "Teks biasa"
    MARKDOWN = "markdown", "Markdown"


class VoteValue(models.IntegerChoices):
    UP = 1, "Upvote"
    DOWN = -1, "Downvote"


class Comment(models.Model):
    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    note = models.ForeignKey(
        "articles.StudyPost", on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="note_comments",
    )
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="replies"
    )
    body = models.TextField("Komentar", max_length=2000)
    heading_anchor = models.TextField(blank=True)
    heading_title = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at",)
        verbose_name = "komentar"
        verbose_name_plural = "komentar"

    def __str__(self):
        return f"Komentar oleh {self.author}"


class DiscussionEntry(models.Model):
    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField("Isi", max_length=10_000)
    body_format = models.CharField(max_length=8, choices=BodyFormat.choices, default=BodyFormat.MARKDOWN)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Thread(DiscussionEntry):
    title = models.CharField("Judul", max_length=200)
    is_bounty = models.BooleanField("Buka bounty untuk catatan", default=False)
    note = models.ForeignKey(
        "articles.StudyPost", on_delete=models.SET_NULL, blank=True, null=True,
        verbose_name="Catatan terkait",
    )
    note_file = models.ForeignKey(
        "articles.NoteFile", on_delete=models.SET_NULL, blank=True, null=True,
        related_name="threads", verbose_name="Berkas PDF terkait",
    )
    pdf_page = models.PositiveIntegerField("Halaman PDF", blank=True, null=True)
    pdf_part = models.CharField("Bagian PDF", max_length=120, blank=True)
    heading_anchor = models.TextField(blank=True)
    heading_title = models.TextField(blank=True)
    heading_fingerprint = models.CharField(max_length=64, blank=True)
    code_block_index = models.PositiveIntegerField("Blok kode", blank=True, null=True)
    code_line_start = models.PositiveIntegerField("Baris kode awal", blank=True, null=True)
    code_line_end = models.PositiveIntegerField("Baris kode akhir", blank=True, null=True)
    code_excerpt = models.TextField("Cuplikan kode", max_length=600, blank=True)
    code_block_fingerprint = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        verbose_name = "topik forum"
        verbose_name_plural = "topik forum"
        indexes = [
            models.Index(fields=("note", "-created_at"), name="thread_note_created_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(pdf_page__isnull=True) | models.Q(pdf_page__gte=1),
                name="valid_thread_pdf_page",
            ),
            models.CheckConstraint(
                condition=models.Q(code_line_start__isnull=True) | models.Q(code_line_start__gte=1),
                name="valid_thread_code_line_start",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(code_line_start__isnull=True)
                    | models.Q(code_line_end__isnull=True)
                    | models.Q(code_line_end__gte=models.F("code_line_start"))
                ),
                name="valid_thread_code_line_range",
            ),
        ]

    @property
    def is_note_discussion(self) -> bool:
        return bool(
            self.heading_anchor
            or self.pdf_page is not None
            or self.code_line_start is not None
        )

    @property
    def code_line_label(self) -> str:
        if self.code_line_start is None:
            return ""
        if self.code_line_end and self.code_line_end > self.code_line_start:
            return f"Baris {self.code_line_start}–{self.code_line_end}"
        return f"Baris {self.code_line_start}"

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("forums:detail", args=[self.public_id])


class Reply(DiscussionEntry):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="replies")
    heading_anchor = models.TextField(blank=True)
    heading_title = models.TextField(blank=True)

    class Meta:
        ordering = ("created_at", "pk")
        verbose_name = "balasan"
        verbose_name_plural = "balasan"

    def __str__(self) -> str:
        return f"Balasan oleh {self.author}"

    def get_absolute_url(self) -> str:
        return self.thread.get_absolute_url()


class BountySubmission(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Menunggu tanggapan"
        ACCEPTED = "accepted", "Diterima"
        DECLINED = "declined", "Ditolak"

    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="submissions")
    note = models.ForeignKey("articles.StudyPost", on_delete=models.CASCADE)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    review_comment = models.TextField("Komentar penilaian", max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at", "pk")
        verbose_name = "tanggapan bounty"
        verbose_name_plural = "tanggapan bounty"
        constraints = [
            models.UniqueConstraint(fields=("thread", "note"), name="unique_bounty_submission"),
        ]

    def __str__(self) -> str:
        return f"{self.note} · {self.thread}"


class ForumImage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="inline_images", null=True, blank=True)
    reply = models.ForeignKey(Reply, on_delete=models.CASCADE, related_name="inline_images", null=True, blank=True)
    file = models.FileField(upload_to="forum-images/")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "gambar forum"
        verbose_name_plural = "gambar forum"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(thread__isnull=True) | models.Q(reply__isnull=True),
                name="forum_image_has_at_most_one_entry",
            ),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class ThreadVote(models.Model):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="thread_votes"
    )
    value = models.SmallIntegerField(choices=VoteValue.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "vote topik"
        verbose_name_plural = "vote topik"
        constraints = [
            models.UniqueConstraint(fields=("thread", "user"), name="unique_thread_vote"),
            models.CheckConstraint(
                condition=models.Q(value__in=(VoteValue.UP, VoteValue.DOWN)),
                name="valid_thread_vote_value",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_value_display()} oleh {self.user} pada {self.thread}"


class ReplyVote(models.Model):
    reply = models.ForeignKey(Reply, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reply_votes"
    )
    value = models.SmallIntegerField(choices=VoteValue.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "vote balasan"
        verbose_name_plural = "vote balasan"
        constraints = [
            models.UniqueConstraint(fields=("reply", "user"), name="unique_reply_vote"),
            models.CheckConstraint(
                condition=models.Q(value__in=(VoteValue.UP, VoteValue.DOWN)),
                name="valid_reply_vote_value",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_value_display()} oleh {self.user} pada {self.reply}"
