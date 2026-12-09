from django.urls import path

from . import images, views

app_name = "forums"

urlpatterns = [
    path("catatan/<int:pk>/komentar/", views.add_comment, name="add_comment"),
    path("catatan/<int:pk>/komentar/<int:comment_id>/edit/", views.edit_comment, name="comment_edit"),
    path("catatan/<int:pk>/komentar/<int:comment_id>/hapus/", views.delete_comment, name="comment_delete"),
    path("forum/", views.ThreadList.as_view(), name="list"),
    path("forum/bounty/", views.BountyList.as_view(), name="bounties"),
    path("forum/unggah/gambar/", images.upload_image, name="upload_image"),
    path("forum/gambar/<uuid:image_id>/", images.forum_image, name="image"),
    path("forum/buat/", views.ThreadCreate.as_view(), name="create"),
    path("forum/<int:pk>/", views.ThreadDetail.as_view(), name="detail"),
    path("forum/<int:pk>/edit/", views.ThreadUpdate.as_view(), name="edit"),
    path("forum/<int:pk>/hapus/", views.ThreadDelete.as_view(), name="delete"),
    path("forum/<int:pk>/balas/", views.ReplyCreate.as_view(), name="reply"),
    path("forum/<int:pk>/bounty/kirim/", views.submit_bounty_note, name="bounty_submit"),
    path("forum/<int:pk>/bounty/<int:submission_id>/", views.review_bounty_note, name="bounty_review"),
    path("forum/balasan/<int:pk>/edit/", views.ReplyUpdate.as_view(), name="reply_edit"),
    path("forum/balasan/<int:pk>/hapus/", views.ReplyDelete.as_view(), name="reply_delete"),
]
