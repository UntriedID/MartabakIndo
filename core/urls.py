from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("favicon.ico", views.favicon, name="favicon"),
    path("cari/", views.search, name="search"),
    path("cari/api/", views.search_preview, name="search_preview"),
]
