from django.urls import path

from . import views

app_name = "forums"

urlpatterns = [
    path("", views.ThreadList.as_view(), name="list"),
    path("buat/", views.ThreadCreate.as_view(), name="create"),
    path("<int:pk>/", views.ThreadDetail.as_view(), name="detail"),
    path("<int:pk>/edit/", views.ThreadUpdate.as_view(), name="edit"),
    path("<int:pk>/hapus/", views.ThreadDelete.as_view(), name="delete"),
    path("<int:pk>/balas/", views.ReplyCreate.as_view(), name="reply"),
    path("balasan/<int:pk>/edit/", views.ReplyUpdate.as_view(), name="reply_edit"),
    path("balasan/<int:pk>/hapus/", views.ReplyDelete.as_view(), name="reply_delete"),
]
