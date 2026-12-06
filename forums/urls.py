from django.urls import path

from . import views

app_name = "forums"

urlpatterns = [
    path("catatan/<int:pk>/komentar/", views.add_comment, name="add_comment"),
]
