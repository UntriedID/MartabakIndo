from django.contrib import admin
from unfold.admin import ModelAdmin

from .forms import StudyPostSemesterForm
from .images import sync_article_images
from .models import (
    ArticleImage,
    Bookmark,
    Collection,
    CollectionItem,
    Course,
    EditSuggestion,
    Lecturer,
    NoteFile,
    Notification,
    Rating,
    Report,
    Semester,
    StudyPost,
    Tag,
    Topic,
)


@admin.action(description="Sembunyikan catatan terpilih")
def hide_reported_notes(modeladmin, request, queryset):
    StudyPost.objects.filter(reports__in=queryset).update(
        status=StudyPost.Status.HIDDEN
    )
    queryset.update(is_resolved=True)


@admin.action(description="Tandai laporan sebagai selesai")
def resolve_reports(modeladmin, request, queryset):
    queryset.update(is_resolved=True)


@admin.register(Report)
class ReportAdmin(ModelAdmin):
    list_display = ("note", "reason", "reporter", "created_at", "is_resolved")
    list_select_related = ("note", "reporter")
    list_filter = ("is_resolved", "reason", "created_at")
    search_fields = ("note__title", "reporter__username", "details")
    actions = (hide_reported_notes, resolve_reports)
    readonly_fields = ("created_at",)


@admin.register(StudyPost)
class StudyPostAdmin(ModelAdmin):
    form = StudyPostSemesterForm
    list_display = (
        "title",
        "post_type",
        "course",
        "semester",
        "lecturer",
        "author",
        "status",
        "view_count",
        "download_count",
    )
    list_select_related = ("course", "course__semester", "author")
    list_filter = ("post_type", "status", "course", "academic_year")
    search_fields = ("title", "summary", "content", "subject", "course__name", "course__code", "author__username", "lecturer")
    readonly_fields = ("created_at", "updated_at", "view_count", "download_count")
    actions = ("publish_notes", "hide_notes")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        sync_article_images(obj, request.user)

    @admin.action(description="Terbitkan catatan terpilih")
    def publish_notes(self, request, queryset):
        queryset.update(status=StudyPost.Status.PUBLISHED)

    @admin.action(description="Sembunyikan catatan terpilih")
    def hide_notes(self, request, queryset):
        queryset.update(status=StudyPost.Status.HIDDEN)


@admin.register(EditSuggestion)
class EditSuggestionAdmin(ModelAdmin):
    list_display = ("note", "heading_title", "author", "status", "reviewer", "created_at")
    list_select_related = ("note", "author", "reviewer")
    list_filter = ("status", "created_at")
    search_fields = ("note__title", "heading_title", "author__username", "reason")
    readonly_fields = ("public_id", "resolved_at", "created_at", "updated_at")


@admin.register(Course)
class CourseAdmin(ModelAdmin):
    list_display = ("code", "name", "semester")
    list_select_related = ("semester",)
    list_filter = ("semester",)
    search_fields = ("code", "name")


@admin.register(Topic)
class TopicAdmin(ModelAdmin):
    list_display = ("name", "created_at", "updated_at")
    search_fields = ("name",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Lecturer)
class LecturerAdmin(ModelAdmin):
    list_display = ("name", "created_at", "updated_at")
    search_fields = ("name",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(ArticleImage)
class ArticleImageAdmin(ModelAdmin):
    list_display = ("id", "uploader", "note", "is_embedded", "created_at")
    list_select_related = ("uploader", "note")
    list_filter = ("is_embedded", "created_at")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Notification)
class NotificationAdmin(ModelAdmin):
    list_display = ("user", "note", "message", "is_read", "created_at")
    list_select_related = ("user", "note")
    list_filter = ("is_read", "created_at")
    search_fields = ("user__username", "message")
    readonly_fields = ("created_at",)


@admin.register(Semester)
class SemesterAdmin(ModelAdmin):
    list_display = ("number", "name")


@admin.register(Tag)
class TagAdmin(ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(NoteFile)
class NoteFileAdmin(ModelAdmin):
    list_display = ("original_name", "note", "position", "uploaded_at")
    list_select_related = ("note",)
    search_fields = ("original_name", "note__title")
    readonly_fields = ("public_id", "uploaded_at")


@admin.register(Rating)
class RatingAdmin(ModelAdmin):
    list_display = ("note", "author", "value", "created_at")
    list_select_related = ("note", "author")
    list_filter = ("value", "created_at")
    readonly_fields = ("created_at",)


@admin.register(Bookmark)
class BookmarkAdmin(ModelAdmin):
    list_display = ("note", "user", "created_at")
    list_select_related = ("note", "user")
    readonly_fields = ("created_at",)


@admin.register(Collection)
class CollectionAdmin(ModelAdmin):
    list_display = ("name", "user", "created_at")
    list_select_related = ("user",)
    search_fields = ("name", "user__username")
    readonly_fields = ("public_id", "created_at")


@admin.register(CollectionItem)
class CollectionItemAdmin(ModelAdmin):
    list_display = ("collection", "note", "added_at")
    list_select_related = ("collection", "note")
    search_fields = ("collection__name", "note__title")
    readonly_fields = ("added_at",)
