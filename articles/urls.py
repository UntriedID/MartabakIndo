from django.urls import path

from core.views import home

from . import suggestions, views

app_name = "articles"

urlpatterns = [
    # Preserve the existing articles:home reverse name.
    path("", home, name="home"),
    path("jelajahi/", views.explore, name="list"),
    path("jelajahi/tag/", views.public_tag_search, name="public_tag_search"),
    path("jelajahi/mata-kuliah/", views.public_course_search, name="public_course_search"),
    path("jelajahi/topik/", views.public_topic_search, name="public_topic_search"),
    path("jelajahi/dosen/", views.public_lecturer_search, name="public_lecturer_search"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("upload/", views.create_post, name="create"),
    path("upload/tag/", views.search_tags, name="tag_search"),
    path("upload/mata-kuliah/", views.search_courses, name="course_search"),
    path("upload/topik/", views.search_topics, name="topic_search"),
    path("upload/dosen/", views.search_lecturers, name="lecturer_search"),
    path("upload/pratinjau/", views.preview_article, name="preview_article"),
    path("upload/pratinjau-latex/", views.preview_inline_latex, name="preview_inline_latex"),
    path("upload/gambar/", views.upload_article_image, name="upload_image"),
    path("gambar/<uuid:image_id>/", views.article_image, name="image"),
    path("dashboard/collections/new/", views.create_collection, name="collection_create"),
    path("dashboard/collections/<uuid:public_id>/", views.collection_detail, name="collection_detail"),
    path("dashboard/collections/<uuid:public_id>/edit/", views.rename_collection, name="collection_rename"),
    path("dashboard/collections/<uuid:public_id>/hapus/", views.delete_collection, name="collection_delete"),
    path("dashboard/collections/<uuid:public_id>/hapus-catatan/<uuid:note_id>/", views.remove_from_collection, name="collection_remove_note"),
    path("dashboard/notifikasi/<int:notification_id>/dibaca/", views.mark_notification_read, name="notification_read"),
    path("dashboard/notifikasi/dibaca-semua/", views.mark_all_notifications_read, name="notifications_read_all"),
    path("catatan/api/sematkan/", views.embed_note_search, name="embed_note_search"),
    path("catatan/api/sematkan/pratinjau/", views.embed_note_preview, name="embed_note_preview"),
    path("catatan/api/sematkan/<uuid:public_id>/", views.embed_note_content, name="embed_note_content"),
    path("catatan/api/sematkan/<uuid:public_id>/bagian/", views.embed_note_sections, name="embed_note_sections"),
    path("catatan/<uuid:public_id>/", views.post_detail, name="detail"),
    path("catatan/<uuid:public_id>/saran/", suggestions.suggestion_list, name="suggestion_list"),
    path("catatan/<uuid:public_id>/saran/<uuid:suggestion_id>/", suggestions.suggestion_detail, name="suggestion_detail"),
    path("catatan/<uuid:public_id>/bagian/<str:heading_anchor>/saran/buat/", suggestions.create_suggestion, name="suggestion_create"),
    path("catatan/<uuid:public_id>/autosave/", views.autosave_post, name="autosave"),
    path("catatan/<uuid:public_id>/dilihat/", views.record_view, name="record_view"),
    path("catatan/<uuid:public_id>/pratinjau/<uuid:file_id>/", views.preview_file, name="preview"),
    path("catatan/<uuid:public_id>/edit/", views.edit_post, name="edit"),
    path("catatan/<uuid:public_id>/hapus/", views.delete_post, name="delete"),
    path("catatan/<uuid:public_id>/unduh/<uuid:file_id>/", views.download_file, name="download"),
]
