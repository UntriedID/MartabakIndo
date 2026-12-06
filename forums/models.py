from django.conf import settings
from django.db import models


class Comment(models.Model):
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
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
        verbose_name = "komentar"
        verbose_name_plural = "komentar"

    def __str__(self):
        return f"Komentar oleh {self.author}"
