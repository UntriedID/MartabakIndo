from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import BountySubmission, Comment, ForumImage, Reply, ReplyVote, Thread, ThreadVote


@admin.register(Thread)
class ThreadAdmin(ModelAdmin):
    list_display = ("title", "author", "is_bounty", "note", "pdf_page", "code_line_start", "created_at")
    list_select_related = ("author", "note", "note_file")
    list_filter = ("is_bounty", "body_format", "created_at")
    search_fields = ("title", "body", "pdf_part", "code_excerpt", "author__username")
    readonly_fields = (
        "heading_anchor",
        "heading_title",
        "heading_fingerprint",
        "code_block_index",
        "code_line_start",
        "code_line_end",
        "code_excerpt",
        "code_block_fingerprint",
    )

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.is_note_discussion:
            return (*self.readonly_fields, "note", "note_file", "pdf_page", "is_bounty")
        return self.readonly_fields


@admin.register(Reply)
class ReplyAdmin(ModelAdmin):
    list_display = ("thread", "author", "body_format", "created_at")
    list_select_related = ("thread", "author")
    list_filter = ("body_format", "created_at")
    search_fields = ("thread__title", "author__username", "body")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Comment)
class CommentAdmin(ModelAdmin):
    list_display = ("note", "author", "created_at")
    list_select_related = ("note", "author")
    list_filter = ("created_at",)
    search_fields = ("note__title", "author__username", "body")
    readonly_fields = ("created_at", "updated_at")


@admin.register(BountySubmission)
class BountySubmissionAdmin(ModelAdmin):
    list_display = ("thread", "note", "status", "created_at")
    list_select_related = ("thread", "note")
    list_filter = ("status", "created_at")
    search_fields = ("thread__title", "note__title", "review_comment")
    readonly_fields = ("created_at", "updated_at")


@admin.register(ForumImage)
class ForumImageAdmin(ModelAdmin):
    list_display = ("id", "uploader", "thread", "reply", "created_at")
    list_select_related = ("uploader", "thread", "reply")
    readonly_fields = ("created_at", "updated_at")


@admin.register(ThreadVote)
class ThreadVoteAdmin(ModelAdmin):
    list_display = ("thread", "user", "value", "updated_at")
    list_select_related = ("thread", "user")
    list_filter = ("value", "created_at")
    search_fields = ("thread__title", "user__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(ReplyVote)
class ReplyVoteAdmin(ModelAdmin):
    list_display = ("reply", "user", "value", "updated_at")
    list_select_related = ("reply", "user")
    list_filter = ("value", "created_at")
    search_fields = ("reply__thread__title", "user__username")
    readonly_fields = ("created_at", "updated_at")
