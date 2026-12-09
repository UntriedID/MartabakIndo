from django.contrib import admin

from .models import BountySubmission, Comment, ForumImage, Reply, Thread

admin.site.register((Thread, Reply))


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("note", "author", "created_at")
    list_filter = ("created_at",)
    search_fields = ("note__title", "author__username", "body")
    readonly_fields = ("created_at",)


@admin.register(BountySubmission)
class BountySubmissionAdmin(admin.ModelAdmin):
    list_display = ("thread", "note", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("thread__title", "note__title", "review_comment")
    readonly_fields = ("created_at", "updated_at")


@admin.register(ForumImage)
class ForumImageAdmin(admin.ModelAdmin):
    list_display = ("id", "uploader", "thread", "reply", "created_at")
    readonly_fields = ("created_at", "updated_at")
