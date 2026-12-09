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
    path("dashboard/collections/<uuid:public_id>/", views.collection_detail, name="collection_detail"),
    path("catatan/<uuid:public_id>/", views.post_detail, name="detail"),
    path("catatan/<uuid:public_id>/autosave/", views.autosave_post, name="autosave"),
    path("catatan/<uuid:public_id>/dilihat/", views.record_view, name="record_view"),
    path("catatan/<uuid:public_id>/pratinjau/<uuid:file_id>/", views.preview_file, name="preview"),
    path("catatan/<uuid:public_id>/edit/", views.edit_post, name="edit"),
    path("catatan/<uuid:public_id>/hapus/", views.delete_post, name="delete"),
    path("catatan/<uuid:public_id>/unduh/<uuid:file_id>/", views.download_file, name="download"),
]
