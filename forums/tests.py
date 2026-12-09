from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from articles.models import StudyPost

from .models import BodyFormat, BountySubmission, Comment, Reply, Thread


class ForumTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.author = users.create_user(username="author")
        cls.reader = users.create_user(username="reader")
        cls.staff = users.create_user(username="staff", is_staff=True)

    def test_forum_routes_reject_numeric_ids(self):
        thread = Thread.objects.create(author=self.author, title="Topik dengan UUID", body="Isi topik")
        url = thread.get_absolute_url()
        self.assertEqual(url, f"/forum/{thread.public_id}/")
        self.assertContains(self.client.get(reverse("forums:list")), f'href="{url}"')
        self.assertEqual(self.client.head(f"/forum/{thread.pk}/?page=1").status_code, 404)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(f"/forum/{thread.pk}/edit/").status_code, 404)
        self.assertEqual(self.client.get(reverse("forums:edit", args=[thread.public_id])).status_code, 403)
        self.assertEqual(self.client.post(f"/forum/{thread.pk}/balas/", {"body": "Balasan lama"}).status_code, 404)
        self.assertFalse(thread.replies.exists())
        self.assertRedirects(self.client.post(f"{url}balas/", {"body": "Balasan baru"}), url)
        reply = thread.replies.get()
        edit_url = reverse("forums:reply_edit", args=[reply.public_id])
        self.assertEqual(edit_url, f"/forum/balasan/{reply.public_id}/edit/")
        self.assertEqual(self.client.get(f"/forum/balasan/{reply.pk}/edit/").status_code, 404)
        self.assertContains(self.client.get(edit_url), reply.body)

    def test_public_thread_and_permissions(self):
        self.assertContains(self.client.get(reverse("forums:list")), "Belum ada topik.")
        create = reverse("forums:create")
        self.assertEqual(self.client.get(create).status_code, 302)
        self.client.force_login(self.author)
        self.assertContains(self.client.get(create), "Buat topik")
        self.client.post(create, {"title": "Diskusi", "body": "Topik mandiri"})
        thread = Thread.objects.get()

        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(reverse("forums:edit", args=[thread.public_id]), {
            "title": "Edit", "body": "Pengunjung",
        }).status_code, 403)
        reply_url = reverse("forums:reply", args=[thread.public_id])
        self.assertRedirects(self.client.post(reply_url, {"body": "Balasan"}), thread.get_absolute_url())
        reply = Reply.objects.get()
        self.assertEqual(reply.author, self.reader)

        remove = reverse("forums:reply_delete", args=[reply.public_id])
        self.client.force_login(self.author)
        self.assertEqual(self.client.post(remove).status_code, 403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(remove).status_code, 200)
        self.assertTrue(Reply.objects.filter(pk=reply.pk).exists())
        self.assertRedirects(self.client.post(remove), thread.get_absolute_url())
        self.assertFalse(Reply.objects.filter(pk=reply.pk).exists())
        self.client.logout()
        self.assertContains(self.client.get(thread.get_absolute_url()), "Topik mandiri")

    def test_thread_search_shows_reply_count_and_empty_state(self):
        matching = Thread.objects.create(
            author=self.author,
            title="Diskusi aljabar",
            body="Contoh pembahasan persamaan linear.",
        )
        Thread.objects.create(author=self.author, title="Pengumuman", body="Jadwal diskusi")
        Reply.objects.create(author=self.reader, thread=matching, body="Saya ikut berdiskusi.")

        response = self.client.get(reverse("forums:list"), {"q": "aljabar"})
        self.assertContains(response, "Diskusi aljabar")
        self.assertContains(response, "Contoh pembahasan persamaan linear.")
        self.assertContains(response, "1 balasan")
        self.assertContains(response, "1 topik ditemukan untuk")
        self.assertNotContains(response, "Pengumuman")
        self.assertContains(self.client.get(matching.get_absolute_url()), "Balasan (1)")

        empty = self.client.get(reverse("forums:list"), {"q": "tidak-ditemukan"})
        self.assertContains(empty, "Tidak ada topik yang cocok")
        self.assertContains(empty, "Hapus pencarian")

    def test_forum_pagination_keeps_search_query(self):
        for index in range(21):
            Thread.objects.create(
                author=self.author,
                title=f"Topik {index}",
                body="kata kunci forum",
            )

        response = self.client.get(reverse("forums:list"), {"q": "kunci", "sort": "active"})
        self.assertContains(response, "?q=kunci&amp;sort=active&amp;page=2")
        second_page = self.client.get(reverse("forums:list"), {"q": "kunci", "sort": "active", "page": 2})
        self.assertEqual(second_page.context["page_obj"].number, 2)
        self.assertEqual(second_page.context["sort"], "active")
        self.assertContains(second_page, 'value="kunci"')

    def test_forum_can_sort_by_reply_activity(self):
        active = Thread.objects.create(author=self.author, title="Diskusi aktif", body="Isi")
        newer = Thread.objects.create(author=self.author, title="Diskusi baru", body="Isi")
        Reply.objects.create(author=self.reader, thread=active, body="Balasan satu")
        Reply.objects.create(author=self.reader, thread=active, body="Balasan dua")
        Reply.objects.create(author=self.reader, thread=newer, body="Balasan baru")

        response = self.client.get(reverse("forums:list"), {"sort": "active"})
        self.assertEqual(response.context["thread_list"][0].pk, active.pk)
        self.assertContains(response, 'value="active" selected')

    def test_note_link_observes_visibility(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan rahasia", status=StudyPost.Status.PUBLISHED,
        )
        thread = Thread.objects.create(author=self.author, title="Judul", body="Isi", note=note)
        self.assertContains(self.client.get(thread.get_absolute_url()), note.title)
        note.status = StudyPost.Status.HIDDEN
        note.save()
        self.assertNotContains(self.client.get(thread.get_absolute_url()), note.title)
        self.client.force_login(self.reader)
        response = self.client.post(reverse("forums:create"), {
            "title": "Judul", "body": "Isi", "note": note.pk,
        })
        self.assertTrue(response.context["form"].errors["note"])

    def test_forum_uses_shared_editor_and_isolates_markdown_anchors(self):
        self.client.force_login(self.author)
        self.assertContains(self.client.get(reverse("forums:create")), "data-visual-editor")
        source = "## Contoh\n\nRujukan[^1] dan $x^2$.\n\n[^1]: Sumber\n\n<script>teks</script>"
        self.client.post(reverse("forums:create"), {"title": "Markdown", "body": source})
        thread = Thread.objects.get()
        reply = Reply.objects.create(thread=thread, author=self.reader, body=source)
        legacy = Reply.objects.create(
            thread=thread, author=self.reader, body="**teks lama**", body_format=BodyFormat.PLAIN,
        )
        page = self.client.get(thread.get_absolute_url())
        self.assertContains(page, f'id="topik-{thread.pk}-bagian-contoh"', count=1)
        self.assertContains(page, f'id="balasan-{reply.pk}-bagian-contoh"', count=1)
        self.assertContains(page, f'id="fn-topik-{thread.pk}-1"', count=1)
        self.assertContains(page, f'id="fn-balasan-{reply.pk}-1"', count=1)
        self.assertContains(page, "<math", count=2)
        self.assertContains(page, "&lt;script&gt;teks&lt;/script&gt;", count=2)
        self.assertContains(page, "**teks lama**")
        self.client.force_login(self.reader)
        self.assertNotContains(self.client.get(reverse("forums:reply_edit", args=[legacy.public_id])), "data-visual-editor")

    def test_inline_discussions_attach_to_valid_headings_and_survive_removal(self):
        thread = Thread.objects.create(author=self.author, title="Diskusi", body="## Bagian satu")
        note = StudyPost.objects.create(
            author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED, content="## Bagian satu",
        )
        self.client.force_login(self.reader)
        reply_url = reverse("forums:reply", args=[thread.public_id])
        reply_anchor = f"topik-{thread.pk}-bagian-bagian-satu"
        thread_page = self.client.get(thread.get_absolute_url())
        self.assertContains(thread_page, f'href="#diskusi-{reply_anchor}"')
        self.assertContains(thread_page, f'href="{reply_url}?bagian={reply_anchor}"')
        self.assertNotContains(thread_page, "data-discussion-entries")
        self.assertContains(self.client.get(reply_url, {"bagian": reply_anchor}), "Membalas bagian")
        invalid = self.client.post(reply_url, {"body": "Salah", "heading": "bagian-lain"})
        self.assertTrue(invalid.context["form"].non_field_errors())
        self.assertFalse(Reply.objects.exists())
        response = self.client.post(reply_url, {"body": "Balasan terarah", "heading": reply_anchor})
        self.assertEqual(response.url, f"{thread.get_absolute_url()}?page=1#diskusi-{reply_anchor}")
        self.assertContains(self.client.get(thread.get_absolute_url()), "Diskusi bagian Bagian satu (1)")
        thread.body = "## Bagian baru"
        thread.save()
        self.assertContains(self.client.get(thread.get_absolute_url()), "Bagian sebelumnya · Bagian satu")

        anchor = "bagian-bagian-satu"
        note_url = reverse("articles:detail", args=[note.public_id])
        note_page = self.client.get(note_url)
        self.assertContains(note_page, f'href="#diskusi-{anchor}"')
        self.assertContains(note_page, f'href="{note_url}?bagian={anchor}#comment-form"')
        self.assertContains(self.client.get(note_url, {"bagian": anchor}), f'name="heading" value="{anchor}"')
        comment_url = reverse("forums:add_comment", args=[note.public_id])
        self.client.post(comment_url, {"body": "Salah", "heading": "bagian-lain"})
        self.assertFalse(Comment.objects.exists())
        self.client.post(comment_url, {"body": "Diskusi catatan", "heading": anchor})
        self.assertEqual(Comment.objects.get().heading_anchor, anchor)
        self.assertContains(self.client.get(note_url), "Diskusi bagian Bagian satu (1)")
        note.content = "## Bagian baru"
        note.save()
        self.assertContains(self.client.get(note_url), "Bagian sebelumnya · Bagian satu")

    def test_heading_hint_when_markdown_has_no_sections(self):
        thread = Thread.objects.create(author=self.author, title="Diskusi", body="Paragraf biasa")
        note = StudyPost.objects.create(
            author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED, content="Paragraf biasa",
        )
        for url in (thread.get_absolute_url(), note.get_absolute_url()):
            response = self.client.get(url)
            self.assertContains(response, "<code>## Judul bagian</code>")
            self.assertNotContains(response, "data-inline-heading")

    def test_bounty_board_accepts_public_owned_notes_and_review_comments(self):
        self.client.force_login(self.author)
        self.client.post(reverse("forums:create"), {"title": "Bounty eksperimen", "body": "Butuh catatan", "is_bounty": "on"})
        bounty = Thread.objects.get()
        self.assertNotContains(self.client.get(reverse("forums:list")), bounty.title)
        self.assertContains(self.client.get(reverse("forums:bounties")), bounty.title)

        publish = StudyPost.Status.PUBLISHED
        public = StudyPost.objects.create(author=self.reader, title="Jawaban", status=publish)
        another = StudyPost.objects.create(author=self.author, title="Milik penulis", status=publish)
        draft = StudyPost.objects.create(author=self.reader, title="Draf privat")
        self.client.force_login(self.reader)
        submit = reverse("forums:bounty_submit", args=[bounty.public_id])
        for note in (another, draft):
            self.client.post(submit, {"note": note.pk})
        self.assertFalse(BountySubmission.objects.exists())
        for _ in range(2):
            self.client.post(submit, {"note": public.pk})
        submission = BountySubmission.objects.get()
        self.assertContains(self.client.get(bounty.get_absolute_url()), "Menunggu tanggapan")
        review = reverse("forums:bounty_review", args=[bounty.public_id, submission.public_id])
        self.assertEqual(self.client.post(review, {"status": "accepted", "review_comment": "Tepat"}).status_code, 403)
        self.client.force_login(self.author)
        invalid = self.client.post(review, {"status": "accepted", "review_comment": ""})
        self.assertIn("review_comment", invalid.context["form"].errors)
        for decision, label in (("declined", "Ditolak"), ("accepted", "Diterima")):
            self.client.post(review, {"status": decision, "review_comment": "Periksa contohnya."})
            result = self.client.get(bounty.get_absolute_url())
            self.assertContains(result, label)
            self.assertContains(result, "Periksa contohnya.")
        public.status = StudyPost.Status.HIDDEN
        public.save()
        self.assertNotContains(self.client.get(bounty.get_absolute_url()), public.title)
        self.assertEqual(self.client.get(review).status_code, 404)

    @override_settings(STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    def test_forum_uploads_are_private_until_embedded_in_a_saved_entry(self):
        self.client.force_login(self.author)
        raw = BytesIO()
        Image.new("RGB", (4, 4), "white").save(raw, format="PNG")
        upload = SimpleUploadedFile("contoh.png", raw.getvalue(), content_type="image/png")
        response = self.client.post(reverse("forums:upload_image"), {"image": upload})
        self.assertEqual(response.status_code, 201)
        url = response.json()["url"]
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.author)
        self.client.post(reverse("forums:create"), {"title": "Gambar", "body": f"![Contoh]({url})"})
        thread = Thread.objects.get()
        self.client.logout()
        self.assertEqual(self.client.get(url)["Content-Type"], "image/webp")
        self.client.force_login(self.author)
        self.client.post(reverse("forums:edit", args=[thread.public_id]), {"title": "Gambar", "body": "Gambar dihapus"})
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)
