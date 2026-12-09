from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import ForumImage


@receiver(post_delete, sender=ForumImage)
def delete_forum_image(sender, instance, using, **kwargs):
    if instance.file:
        transaction.on_commit(lambda: instance.file.delete(save=False), using=using)
