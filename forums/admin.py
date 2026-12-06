from django.contrib import admin

# Register your models here.
from django.contrib import admin

from .models import Comment


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("note", "author", "created_at")
    list_filter = ("created_at",)
    search_fields = ("note__title", "author__username", "body")
    readonly_fields = ("created_at",)
