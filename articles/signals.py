from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import ArticleImage, NoteFile


@receiver(post_delete, sender=NoteFile)
def delete_note_file_from_storage(sender, instance, **kwargs):
    if instance.file:
        instance.file.delete(save=False)


@receiver(post_delete, sender=ArticleImage)
def delete_article_image_from_storage(sender, instance, using, **kwargs):
    if instance.file:
        transaction.on_commit(lambda: instance.file.delete(save=False), using=using)
