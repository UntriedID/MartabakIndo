from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from articles.models import Notification, StudyPost

from .models import BodyFormat, BountySubmission, Comment, ForumImage, Reply, ReplyVote, Thread, ThreadVote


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
            "title": "Judul", "body": "Isi", "note": note.public_id,
        })
        self.assertTrue(response.context["form"].errors["note"])

    def test_related_note_search_returns_only_bounded_public_title_matches(self):
        url = reverse("forums:related_note_search")
        self.assertRedirects(self.client.get(url), f"{reverse('account_login')}?next={url}")
        matching = StudyPost.objects.create(
            author=self.author, title="A Aljabar", status=StudyPost.Status.PUBLISHED,
        )
        for status in (StudyPost.Status.DRAFT, StudyPost.Status.HIDDEN):
            StudyPost.objects.create(author=self.author, title=f"Aljabar {status}", status=status)
        latest = StudyPost.objects.create(
            author=self.author, title="Kalkulus", content="Aljabar", status=StudyPost.Status.PUBLISHED,
        )
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(url, {"q": "  ALJABAR  "}).json(), {
            "results": [{"public_id": str(matching.public_id), "title": matching.title}],
        })
        self.assertEqual(self.client.get(url).json(), {"results": [
            {"public_id": str(latest.public_id), "title": latest.title},
            {"public_id": str(matching.public_id), "title": matching.title},
        ]})
        self.assertEqual(self.client.post(url).status_code, 405)

        StudyPost.objects.bulk_create([
            StudyPost(author=self.author, title=f"Aljabar {index}", status=StudyPost.Status.PUBLISHED)
            for index in range(12)
        ])
        self.assertEqual(len(self.client.get(url, {"q": "aljabar"}).json()["results"]), 10)
        self.assertEqual(len(self.client.get(url).json()["results"]), 10)

    def test_related_note_picker_preserves_and_clears_selection(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan terpilih", status=StudyPost.Status.PUBLISHED,
        )
        self.client.force_login(self.reader)
        create = reverse("forums:create")
        create_page = self.client.get(create)
        self.assertContains(create_page, 'role="combobox"')
        self.assertContains(create_page, reverse("forums:related_note_search"))
        self.assertNotContains(create_page, note.title)
        data = {"title": "Topik baru", "body": "Isi", "note": str(note.public_id)}
        invalid = self.client.post(create, data | {"title": ""})
        self.assertContains(invalid, f'value="{note.public_id}"')
        self.assertContains(invalid, note.title)

        created = self.client.post(create, data)
        thread = Thread.objects.get()
        self.assertRedirects(created, thread.get_absolute_url())
        self.assertEqual(thread.note_id, note.pk)
        edit = reverse("forums:edit", args=[thread.public_id])
        self.assertContains(self.client.get(edit), f'value="{note.public_id}"')
        self.assertRedirects(self.client.post(edit, data | {"note": ""}), thread.get_absolute_url())
        thread.refresh_from_db()
        self.assertIsNone(thread.note_id)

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
        self.assertContains(note_page, reverse("forums:section_create", args=[note.public_id, anchor]))
        self.assertNotContains(note_page, 'name="heading"')
        comment_url = reverse("forums:add_comment", args=[note.public_id])
        self.client.post(comment_url, {"body": "Diskusi catatan", "heading": anchor})
        self.assertFalse(Comment.objects.exists())
        legacy = Comment.objects.create(
            note=note, author=self.reader, body="Komentar dari versi lama",
            heading_anchor=anchor, heading_title="Bagian satu",
        )
        self.client.post(comment_url, {"body": "Balas", "parent": legacy.public_id})
        self.assertFalse(legacy.replies.exists())
        note_page = self.client.get(note_url)
        self.assertContains(note_page, "Komentar dari versi lama")
        self.assertNotContains(note_page, "data-comment-reply")
        self.client.logout()
        self.assertContains(self.client.get(note_url), f'?next={note_url}%23diskusi-{anchor}')
        note.content = "## Bagian baru"
        note.save()
        self.assertContains(self.client.get(note_url), "Bagian sebelumnya · Bagian satu")

    def test_article_section_thread_reuses_forum_replies_and_follows_note_visibility(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED,
            content="## Teori\n\nPenjelasan\n\n## Praktik\n\nLatihan",
        )
        create = reverse("forums:section_create", args=[note.public_id, "bagian-teori"])
        self.assertEqual(self.client.get(create).status_code, 302)
        self.client.force_login(self.reader)
        form_page = self.client.get(create)
        revision = form_page.context["section_revision"]
        self.assertNotContains(form_page, 'name="note"')
        self.client.post(create, {"title": "Usang", "body": "Isi", "section_revision": "stale"})
        self.assertFalse(Thread.objects.exists())
        created = self.client.post(create, {
            "title": "Pertanyaan tentang teori", "body": "**Isi topik**", "section_revision": revision,
            "is_bounty": "on", "note": str(note.public_id),
        })
        thread = Thread.objects.get()
        self.assertRedirects(created, thread.get_absolute_url())
        self.assertEqual((thread.note, thread.heading_title, thread.is_bounty), (note, "Teori", False))
        permalink = f"{note.get_absolute_url()}#topik-{thread.public_id}"
        self.assertEqual(Notification.objects.get(user=self.author).target_url, permalink)

        reply_url = reverse("forums:reply", args=[thread.public_id])
        self.assertContains(self.client.get(note.get_absolute_url()), reply_url)
        self.assertRedirects(self.client.post(reply_url, {"body": "Jawaban langsung", "article_inline_reply": "1"}), permalink)
        self.assertContains(self.client.get(thread.get_absolute_url()), "Jawaban langsung")
        self.assertContains(self.client.get(note.get_absolute_url()), "Jawaban langsung")
        thread_edit = reverse("forums:edit", args=[thread.public_id])
        self.assertRedirects(self.client.post(thread_edit, {
            "title": thread.title, "body": thread.body, "note": "", "is_bounty": "on",
        }), thread.get_absolute_url())
        thread.refresh_from_db()
        self.assertEqual(thread.note_id, note.pk)
        self.assertFalse(thread.is_bounty)

        note.content = "## Nama baru\n\nPenjelasan\n\n## Praktik\n\nLatihan"
        note.save()
        page = self.client.get(note.get_absolute_url())
        self.assertContains(page, "Bagian sebelumnya (1)")
        self.assertContains(page, f'id="topik-{thread.public_id}"')

        self.client.logout()
        self.assertContains(self.client.get(thread.get_absolute_url()), thread.title)
        note.status = StudyPost.Status.HIDDEN
        note.save()
        self.assertNotContains(self.client.get(reverse("forums:list")), thread.title)
        self.assertEqual(self.client.get(thread.get_absolute_url()).status_code, 404)
        self.client.force_login(self.reader)
        self.assertEqual(self.client.post(reply_url, {"body": "Balasan privat"}).status_code, 404)
        self.assertEqual(self.client.get(thread_edit).status_code, 404)
        self.client.force_login(self.author)
        self.assertContains(self.client.get(thread.get_absolute_url()), thread.title)
        self.assertEqual(self.client.post(reply_url, {"body": "Belum publik"}).status_code, 404)

    def test_repeated_heading_thread_follows_matching_section_body(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED,
            content="## Contoh\n\nPertama\n\n## Contoh\n\nKedua",
        )
        self.client.force_login(self.reader)
        url = reverse("forums:section_create", args=[note.public_id, "bagian-contoh"])
        self.client.post(url, {
            "title": "Topik", "body": "Diskusi", "section_revision": note.updated_at.isoformat(),
        })
        thread = Thread.objects.get()
        self.assertTrue(thread.heading_fingerprint)
        note.content = "## Contoh\n\nKedua\n\n## Contoh\n\nPertama"
        note.save()
        sections = self.client.get(note.get_absolute_url()).context["inline_sections"]
        self.assertEqual(sections[0]["threads"], [])
        self.assertEqual(sections[1]["threads"], [thread])

    @override_settings(STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    def test_section_reply_image_follows_article_visibility(self):
        note = StudyPost.objects.create(author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED)
        thread = Thread.objects.create(
            author=self.reader, title="Topik", body="Isi", note=note,
            heading_anchor="bagian-teori", heading_title="Teori",
        )
        reply = Reply.objects.create(author=self.reader, thread=thread, body="Isi balasan")
        image = ForumImage.objects.create(
            uploader=self.reader, reply=reply, file=SimpleUploadedFile("lampiran.webp", b"image"),
        )
        url = reverse("forums:image", args=[image.pk])
        reply.body = f"![Lampiran]({url})"
        reply.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        note.status = StudyPost.Status.HIDDEN
        note.save()
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(url).status_code, 200)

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

    def test_comment_reply_uses_public_id_and_triggers_notifications(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan Diskusi", status=StudyPost.Status.PUBLISHED,
        )
        parent_comment = Comment.objects.create(
            note=note, author=self.reader, body="Komentar awal",
        )
        add_url = reverse("forums:add_comment", args=[note.public_id])

        self.client.force_login(self.staff)
        numeric_attempt = self.client.post(
            add_url, {"body": "Balasan numerik", "parent": str(parent_comment.pk)},
        )
        self.assertEqual(numeric_attempt.status_code, 404)

        self.client.post(
            add_url, {"body": "Balasan valid", "parent": str(parent_comment.public_id)},
        )
        self.assertTrue(
            Notification.objects.filter(user=self.author, note=note).exists()
        )
        reply_notif = Notification.objects.get(user=self.reader, note=note)
        self.assertIn("membalas komentarmu", reply_notif.message)

    def test_forum_reply_and_bounty_events_create_notifications(self):
        thread = Thread.objects.create(
            author=self.author, title="Topik Tanya", body="Pertanyaan",
        )
        self.client.force_login(self.reader)
        self.client.post(
            reverse("forums:reply", args=[thread.public_id]),
            {"body": "Ini jawabannya."},
        )
        reply_notif = Notification.objects.get(user=self.author)
        self.assertIn("membalas topikmu", reply_notif.message)

        bounty = Thread.objects.create(
            author=self.author, title="Bounty Soal", body="Cari catatan", is_bounty=True,
        )
        public_note = StudyPost.objects.create(
            author=self.reader, title="Catatan Jawaban", status=StudyPost.Status.PUBLISHED,
        )
        self.client.post(
            reverse("forums:bounty_submit", args=[bounty.public_id]),
            {"note": public_note.pk},
        )
        submission = BountySubmission.objects.get(thread=bounty, note=public_note)
        self.assertTrue(
            Notification.objects.filter(
                user=self.author, note=public_note, target_url=f"{bounty.get_absolute_url()}#bounty",
            ).exists()
        )

        self.client.force_login(self.author)
        self.client.post(
            reverse("forums:bounty_review", args=[bounty.public_id, submission.public_id]),
            {"status": "accepted", "review_comment": "Bagus dan lengkap."},
        )
        review_notif = Notification.objects.get(user=self.reader, note=public_note)
        self.assertIn("diterima", review_notif.message)

    def test_forum_titles_comments_and_bounty_reviews_render_inline_latex(self):
        note = StudyPost.objects.create(
            author=self.author,
            title=r"Catatan $x^2$",
            status=StudyPost.Status.PUBLISHED,
        )
        thread = Thread.objects.create(
            author=self.author,
            title=r"Diskusi $\alpha + \beta$",
            body=r"Apakah $\frac{1}{2} = 0.5$?",
            note=note,
            is_bounty=True,
        )
        Comment.objects.create(
            note=note,
            author=self.reader,
            body=r"Bukti $n! > 2^n$ untuk $n \ge 4$.",
        )
        BountySubmission.objects.create(
            thread=thread,
            note=note,
            status=BountySubmission.Status.ACCEPTED,
            review_comment=r"Pembuktian $\sum_{i=1}^n i$ sudah rapi.",
        )

        self.client.force_login(self.author)
        self.assertContains(self.client.get(reverse("forums:create")), 'data-inline-latex-preview="line"')
        thread_page = self.client.get(thread.get_absolute_url())
        self.assertContains(thread_page, "<math")
        self.assertContains(thread_page, "<msubsup>")

        bounty_board = self.client.get(reverse("forums:bounties"))
        self.assertContains(bounty_board, "<math")

        note_page = self.client.get(note.get_absolute_url())
        self.assertContains(note_page, "<math")

    def test_thread_and_reply_voting_toggle_switch_ajax_and_top_sort(self):
        lower = Thread.objects.create(author=self.author, title="Topik biasa", body="Isi")
        top = Thread.objects.create(author=self.author, title="Topik populer", body="Isi")
        Reply.objects.create(author=self.reader, thread=top, body="Balasan satu")
        reply = Reply.objects.create(author=self.staff, thread=top, body="Balasan dua")

        vote_url = reverse("forums:vote", args=[top.public_id])
        reply_vote_url = reverse("forums:reply_vote", args=[reply.public_id])

        self.assertEqual(self.client.post(vote_url, {"value": "1"}).status_code, 302)

        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(vote_url).status_code, 405)
        self.assertEqual(self.client.post(vote_url, {"value": "99"}).status_code, 400)

        resp = self.client.post(vote_url, {"value": "1", "next": "//evil.example"})
        self.assertRedirects(resp, top.get_absolute_url())
        self.assertEqual(ThreadVote.objects.get(thread=top, user=self.reader).value, 1)

        ajax_headers = {"X-Requested-With": "XMLHttpRequest"}
        toggled = self.client.post(vote_url, {"value": "1"}, headers=ajax_headers)
        self.assertEqual(toggled.json(), {"score": 0, "user_vote": 0})
        self.assertFalse(ThreadVote.objects.filter(thread=top, user=self.reader).exists())

        self.assertEqual(
            self.client.post(vote_url, {"value": "1"}, headers=ajax_headers).json(),
            {"score": 1, "user_vote": 1},
        )
        self.assertEqual(
            self.client.post(vote_url, {"value": "-1"}, headers=ajax_headers).json(),
            {"score": -1, "user_vote": -1},
        )
        self.client.post(vote_url, {"value": "1"}, headers=ajax_headers)
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.post(vote_url, {"value": "1"}, headers=ajax_headers).json(),
            {"score": 2, "user_vote": 1},
        )

        self.assertEqual(
            self.client.post(reply_vote_url, {"value": "1"}, headers=ajax_headers).json(),
            {"score": 1, "user_vote": 1},
        )
        self.assertEqual(ReplyVote.objects.get(reply=reply, user=self.staff).value, 1)

        board = self.client.get(reverse("forums:list"), {"sort": "top"})
        threads = list(board.context["thread_list"])
        self.assertEqual(threads[0].pk, top.pk)
        self.assertEqual(threads[0].vote_score, 2)
        self.assertEqual(threads[0].reply_count, 2)
        self.assertEqual(threads[0].user_vote, 1)
        self.assertEqual(threads[1].pk, lower.pk)
        self.assertContains(board, 'value="top" selected')

        detail = self.client.get(top.get_absolute_url())
        self.assertEqual(detail.context["thread_vote_score"], 2)
        self.assertEqual(detail.context["thread_user_vote"], 1)

    def test_voting_respects_section_thread_visibility(self):
        draft_note = StudyPost.objects.create(
            author=self.author, title="Draf privat", content="## Bagian", status=StudyPost.Status.DRAFT,
        )
        private_thread = Thread.objects.create(
            author=self.author,
            note=draft_note,
            title="Diskusi draf",
            body="Isi",
            heading_anchor="bagian-bagian",
            heading_title="Bagian",
        )
        private_reply = Reply.objects.create(author=self.author, thread=private_thread, body="Balasan")

        self.client.force_login(self.reader)
        self.assertEqual(
            self.client.post(reverse("forums:vote", args=[private_thread.public_id]), {"value": "1"}).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("forums:reply_vote", args=[private_reply.public_id]), {"value": "1"}).status_code,
            404,
        )
        self.assertFalse(ThreadVote.objects.exists())
        self.assertFalse(ReplyVote.objects.exists())

    def test_pdf_part_inline_discussions_and_visibility(self):
        from articles.models import NoteFile, Notification

        pdf_note = StudyPost.objects.create(
            author=self.author,
            title="Slide Kalkulus",
            post_type=StudyPost.PostType.PDF,
            status=StudyPost.Status.PUBLISHED,
        )
        pdf_file = NoteFile.objects.create(
            note=pdf_note,
            file="notes/test-slide.pdf",
            original_name="slide-pekan-3.pdf",
        )
        article_note = StudyPost.objects.create(
            author=self.author,
            title="Artikel biasa",
            post_type=StudyPost.PostType.ARTICLE,
            status=StudyPost.Status.PUBLISHED,
        )

        create_url = reverse("forums:pdf_thread_create", args=[pdf_note.public_id])
        self.assertEqual(self.client.post(create_url).status_code, 302)

        self.client.force_login(self.reader)
        # Cannot attach PDF discussions to non-PDF notes.
        self.assertEqual(
            self.client.post(
                reverse("forums:pdf_thread_create", args=[article_note.public_id]),
                {"pdf_page": "2", "title": "Salah jenis", "body": "Isi"},
            ).status_code,
            404,
        )

        response = self.client.post(
            create_url,
            {
                "note_file": str(pdf_file.public_id),
                "pdf_page": "4",
                "pdf_part": "Teorema 2.1",
                "title": r"Langkah integral $\int x\,dx$",
                "body": "Kenapa batas bawah berubah jadi 0?",
            },
        )
        thread = Thread.objects.get()
        expected_url = f"{pdf_note.get_absolute_url()}?file={pdf_file.public_id}&page=4#topik-{thread.public_id}"
        self.assertRedirects(response, expected_url)
        self.assertEqual(thread.note, pdf_note)
        self.assertEqual(thread.note_file, pdf_file)
        self.assertEqual(thread.pdf_page, 4)
        self.assertEqual(thread.pdf_part, "Teorema 2.1")
        self.assertTrue(Notification.objects.filter(user=self.author, note=pdf_note).exists())

        # Side-by-side PDF page renders the anchored discussion and jump button.
        pdf_page = self.client.get(pdf_note.get_absolute_url())
        self.assertContains(pdf_page, "data-pdf-workspace")
        self.assertContains(pdf_page, "Hal. 4 · Teorema 2.1")
        self.assertContains(pdf_page, "<math")

        # Forum detail links back to the exact PDF file and page.
        thread_page = self.client.get(thread.get_absolute_url())
        self.assertContains(thread_page, "Hal. 4 · Teorema 2.1")
        self.assertContains(thread_page, f"?file={pdf_file.public_id}&amp;page=4#topik-{thread.public_id}")

        # Inline reply from the PDF workspace redirects right back to the PDF page and thread.
        reply_resp = self.client.post(
            reverse("forums:reply", args=[thread.public_id]),
            {"body": "Karena substitusi $u = x - 1$.", "article_inline_reply": "1"},
        )
        self.assertRedirects(reply_resp, expected_url)

        # Hiding the PDF note also hides its PDF-part discussion from non-owners and public search.
        pdf_note.status = StudyPost.Status.HIDDEN
        pdf_note.save(update_fields=["status"])
        self.assertEqual(self.client.get(thread.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("forums:list")), thread.title)
        self.assertEqual(
            self.client.get(reverse("core:search_preview"), {"q": "Teorema"}).json(),
            {"results": []},
        )

    def test_article_code_line_discussions_ranges_detach_and_visibility(self):
        from articles.models import Notification

        article = StudyPost.objects.create(
            author=self.author,
            title="Implementasi Binary Search",
            content=(
                "## Algoritma\n\n"
                "```mermaid\nflowchart LR\n  A --> B\n```\n\n"
                "```python\n"
                "def bsearch(arr, target):\n"
                "    lo, hi = 0, len(arr) - 1\n"
                "    mid = (lo + hi) // 2\n"
                "    return mid\n"
                "```\n"
            ),
            status=StudyPost.Status.PUBLISHED,
        )

        create_url = reverse("forums:code_line_create", args=[article.public_id])
        self.assertEqual(self.client.post(create_url).status_code, 302)

        self.client.force_login(self.reader)
        # Invalid line range is rejected without creating a thread.
        rejected = self.client.post(
            create_url,
            {
                "code_block_index": "1",
                "code_line_start": "2",
                "code_line_end": "99",
                "title": "Baris tidak ada",
                "body": "Seharusnya gagal",
            },
        )
        self.assertRedirects(rejected, article.get_absolute_url())
        self.assertFalse(Thread.objects.exists())

        # Mermaid block is skipped so the Python block is index 1.
        created = self.client.post(
            create_url,
            {
                "code_block_index": "1",
                "code_line_start": "2",
                "code_line_end": "3",
                "title": r"Apakah $lo + hi$ bisa overflow?",
                "body": "Di C++ biasanya pakai `lo + (hi - lo) // 2`.",
            },
        )
        thread = Thread.objects.get()
        expected_url = f"{article.get_absolute_url()}#topik-{thread.public_id}"
        self.assertRedirects(created, expected_url)
        self.assertEqual(thread.code_block_index, 1)
        self.assertEqual(thread.code_line_start, 2)
        self.assertEqual(thread.code_line_end, 3)
        self.assertEqual(thread.code_line_label, "Baris 2–3")
        self.assertEqual(thread.heading_title, "Algoritma")
        self.assertIn("lo, hi = 0, len(arr) - 1", thread.code_excerpt)
        self.assertIn("mid = (lo + hi) // 2", thread.code_excerpt)
        self.assertTrue(Notification.objects.filter(user=self.author, note=article).exists())

        # Article detail renders code-line group & inline composer template.
        detail = self.client.get(article.get_absolute_url())
        self.assertContains(detail, 'data-code-discussions-enabled="1"')
        self.assertContains(detail, 'data-code-line-group')
        self.assertContains(detail, 'data-code-block="1"')
        self.assertContains(detail, 'data-code-line-end="3"')
        self.assertContains(detail, "Baris 2–3")
        self.assertContains(detail, 'id="code-line-composer-template"')

        # Forum detail shows line range badge, quoted code snippet, and link back to article.
        thread_page = self.client.get(thread.get_absolute_url())
        self.assertContains(thread_page, "Kode · Baris 2–3")
        self.assertContains(thread_page, "mid = (lo + hi) // 2")
        self.assertContains(thread_page, f'href="{expected_url}"')

        # Inline quick reply redirects back to the article code-line thread.
        reply_resp = self.client.post(
            reverse("forums:reply", args=[thread.public_id]),
            {"body": "Di Python int arbitrary precision, jadi aman.", "article_inline_reply": "1"},
        )
        self.assertRedirects(reply_resp, expected_url)

        # If the code block is removed later, the thread stays readable in Bagian sebelumnya.
        article.content = "## Algoritma\n\nKode dipindah."
        article.save(update_fields=["content"])
        updated_detail = self.client.get(article.get_absolute_url())
        self.assertContains(updated_detail, "Bagian sebelumnya (1)")
        self.assertContains(updated_detail, "mid = (lo + hi) // 2")

        # Hiding the article hides its code-line discussions from non-owners and public search.
        article.status = StudyPost.Status.HIDDEN
        article.save(update_fields=["status"])
        self.assertEqual(self.client.get(thread.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("forums:list")), thread.title)
        self.assertEqual(
            self.client.get(reverse("core:search_preview"), {"q": "overflow"}).json(),
            {"results": []},
        )
