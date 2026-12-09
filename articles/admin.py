from django.contrib import admin

from .forms import StudyPostSemesterForm
from .images import sync_article_images
from .models import (
    ArticleImage,
    Bookmark,
    Collection,
    Course,
    NoteFile,
    Notification,
    Rating,
    Report,
    Semester,
    StudyPost,
    Tag,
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
class ReportAdmin(admin.ModelAdmin):
    list_display = ("note", "reason", "reporter", "created_at", "is_resolved")
    list_filter = ("is_resolved", "reason", "created_at")
    search_fields = ("note__title", "reporter__username", "details")
    actions = (hide_reported_notes, resolve_reports)
    readonly_fields = ("created_at",)


@admin.register(StudyPost)
class StudyPostAdmin(admin.ModelAdmin):
    form = StudyPostSemesterForm
    list_display = (
        "title",
        "post_type",
        "course",
        "semester",
        "author",
        "status",
        "view_count",
        "download_count",
    )
    list_filter = ("post_type", "status", "course", "academic_year")
    search_fields = ("title", "summary", "content", "author__username", "lecturer")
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


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "semester")
    list_filter = ("semester",)
    search_fields = ("code", "name")


@admin.register(ArticleImage)
class ArticleImageAdmin(admin.ModelAdmin):
    list_display = ("id", "uploader", "note", "is_embedded", "created_at")
    list_filter = ("is_embedded", "created_at")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("user", "note", "message", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("user__username", "message")
    readonly_fields = ("created_at",)


admin.site.register(Semester)
admin.site.register(Tag)
admin.site.register(NoteFile)
admin.site.register(Rating)
admin.site.register(Bookmark)
admin.site.register(Collection)
