from django.conf import settings
from django.db import models
from django.urls import reverse


class DiscussionEntry(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField("Isi", max_length=10_000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Thread(DiscussionEntry):
    title = models.CharField("Judul", max_length=200)
    note = models.ForeignKey(
        "articles.StudyPost", on_delete=models.SET_NULL, blank=True, null=True,
        verbose_name="Catatan terkait",
    )

    class Meta:
        ordering = ("-created_at", "-pk")

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return reverse("forums:detail", args=[self.pk])


class Reply(DiscussionEntry):
    thread = models.ForeignKey(Thread, on_delete=models.CASCADE, related_name="replies")

    class Meta:
        ordering = ("created_at", "pk")

    def __str__(self) -> str:
        return f"Balasan oleh {self.author}"

    def get_absolute_url(self) -> str:
        return self.thread.get_absolute_url()
