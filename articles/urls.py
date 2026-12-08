from django.urls import path

from . import views

app_name = "articles"

urlpatterns = [
    path("", views.home, name="home"),
    path("jelajahi/", views.explore, name="list"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("upload/", views.create_post, name="create"),
    path("upload/pratinjau/", views.preview_article, name="preview_article"),
    path("dashboard/collections/new/", views.create_collection, name="collection_create"),
    path("dashboard/collections/<int:pk>/", views.collection_detail, name="collection_detail"),
    path("catatan/<int:pk>/", views.post_detail, name="detail"),
    path("catatan/<int:pk>/autosave/", views.autosave_post, name="autosave"),
    path("catatan/<int:pk>/dilihat/", views.record_view, name="record_view"),
    path("catatan/<int:pk>/komentar/<int:comment_id>/edit/", views.edit_comment, name="comment_edit"),
    path("catatan/<int:pk>/komentar/<int:comment_id>/hapus/", views.delete_comment, name="comment_delete"),
    path("catatan/<int:pk>/pratinjau/<int:file_id>/", views.preview_file, name="preview"),
    path("catatan/<int:pk>/edit/", views.edit_post, name="edit"),
    path("catatan/<int:pk>/hapus/", views.delete_post, name="delete"),
    path("catatan/<int:pk>/unduh/<int:file_id>/", views.download_file, name="download"),
]
