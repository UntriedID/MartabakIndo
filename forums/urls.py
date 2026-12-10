from django.urls import path

from . import images, views

app_name = "forums"

urlpatterns = [
    path("catatan/<uuid:public_id>/komentar/", views.add_comment, name="add_comment"),
    path("catatan/<uuid:public_id>/komentar/<uuid:comment_id>/edit/", views.edit_comment, name="comment_edit"),
    path("catatan/<uuid:public_id>/komentar/<uuid:comment_id>/hapus/", views.delete_comment, name="comment_delete"),
    path("catatan/<uuid:public_id>/bagian/<str:heading_anchor>/topik/buat/", views.SectionThreadCreate.as_view(), name="section_create"),
    path("catatan/<uuid:public_id>/pdf/topik/buat/", views.create_pdf_thread, name="pdf_thread_create"),
    path("catatan/<uuid:public_id>/kode/topik/buat/", views.create_code_line_thread, name="code_line_create"),
    path("forum/", views.ThreadList.as_view(), name="list"),
    path("forum/bounty/", views.BountyList.as_view(), name="bounties"),
    path("forum/unggah/gambar/", images.upload_image, name="upload_image"),
    path("forum/gambar/<uuid:image_id>/", images.forum_image, name="image"),
    path("forum/buat/", views.ThreadCreate.as_view(), name="create"),
    path("forum/api/catatan-terkait/", views.search_related_notes, name="related_note_search"),
    path("forum/<uuid:public_id>/", views.ThreadDetail.as_view(), name="detail"),
    path("forum/<uuid:public_id>/vote/", views.vote_thread, name="vote"),
    path("forum/<uuid:public_id>/edit/", views.ThreadUpdate.as_view(), name="edit"),
    path("forum/<uuid:public_id>/hapus/", views.ThreadDelete.as_view(), name="delete"),
    path("forum/<uuid:public_id>/balas/", views.ReplyCreate.as_view(), name="reply"),
    path("forum/<uuid:public_id>/bounty/kirim/", views.submit_bounty_note, name="bounty_submit"),
    path("forum/<uuid:public_id>/bounty/<uuid:submission_id>/", views.review_bounty_note, name="bounty_review"),
    path("forum/balasan/<uuid:public_id>/vote/", views.vote_reply, name="reply_vote"),
    path("forum/balasan/<uuid:public_id>/edit/", views.ReplyUpdate.as_view(), name="reply_edit"),
    path("forum/balasan/<uuid:public_id>/hapus/", views.ReplyDelete.as_view(), name="reply_delete"),
]
