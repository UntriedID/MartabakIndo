from django.urls import path

from core.views import home

from . import views

app_name = "articles"

urlpatterns = [
    # Preserve the existing articles:home reverse name.
    path("", home, name="home"),
    path("jelajahi/", views.explore, name="list"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("upload/", views.create_post, name="create"),
    path("upload/pratinjau/", views.preview_article, name="preview_article"),
    path("upload/gambar/", views.upload_article_image, name="upload_image"),
    path("gambar/<uuid:image_id>/", views.article_image, name="image"),
    path("dashboard/collections/new/", views.create_collection, name="collection_create"),
    path("dashboard/collections/<int:pk>/", views.collection_detail, name="collection_detail"),
    path("catatan/<int:pk>/", views.post_detail, name="detail"),
    path("catatan/<int:pk>/autosave/", views.autosave_post, name="autosave"),
    path("catatan/<int:pk>/dilihat/", views.record_view, name="record_view"),
    path("catatan/<int:pk>/pratinjau/<int:file_id>/", views.preview_file, name="preview"),
    path("catatan/<int:pk>/edit/", views.edit_post, name="edit"),
    path("catatan/<int:pk>/hapus/", views.delete_post, name="delete"),
    path("catatan/<int:pk>/unduh/<int:file_id>/", views.download_file, name="download"),
]
