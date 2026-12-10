from django.conf import settings
from django.db import models


class CASIdentity(models.Model):
    """The verified UI identity for a dedicated CatetPacil user."""

    subject = models.CharField(max_length=255, unique=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cas_identity",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "identitas SSO UI"
        verbose_name_plural = "identitas SSO UI"

    def __str__(self) -> str:
        return self.user.get_username()
