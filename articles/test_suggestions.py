from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.timezone import now
from PIL import Image

from forums.models import Thread

from .models import ArticleImage, EditSuggestion, Notification, StudyPost


class EditSuggestionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user(username="penulis")
        cls.reader = users.create_user(username="pembaca")
        cls.other = users.create_user(username="pengunjung")
        cls.staff = users.create_user(username="moderator", is_staff=True)
        cls.source = "# Teori\r\n\r\nIsi lama.\r\n\r\n## Praktik\r\n\r\nLatihan."
        cls.note = StudyPost.objects.create(
            title="Catatan", author=cls.owner, content=cls.source, status=StudyPost.Status.PUBLISHED,
        )

    def create_url(self, anchor="bagian-teori"):
        return reverse("articles:suggestion_create", args=[self.note.public_id, anchor])

    def submit(self, replacement="Isi pengganti.", revision=None):
        return self.client.post(self.create_url(), {
            "replacement": replacement, "reason": "Perbaiki definisi",
            "revision": revision or self.note.updated_at.isoformat(),
        })

    def test_create_review_and_apply_only_one_section(self):
        self.assertEqual(self.client.get(self.create_url()).status_code, 302)
        self.client.force_login(self.reader)
        self.assertContains(self.client.get(self.note.get_absolute_url()), self.create_url())
        form_page = self.client.get(self.create_url())
        self.assertContains(form_page, "Isi lama.")
        self.assertTemplateUsed(form_page, "core/editor_assets.html")
        self.assertContains(form_page, 'data-visual-editor')
        self.assertContains(form_page, 'data-editor-source')
        self.assertContains(form_page, reverse("articles:upload_image"))
        self.assertEqual(self.submit().status_code, 302)
        suggestion = EditSuggestion.objects.get()
        self.assertEqual(suggestion.original, "\r\nIsi lama.\r\n\r\n")
        self.assertEqual(self.note.content, self.source)
        self.assertEqual(Notification.objects.get(user=self.owner).target_url, suggestion.get_absolute_url())

        self.assertContains(self.client.get(suggestion.get_absolute_url()), "+Isi pengganti.")
        self.assertEqual(self.client.post(suggestion.get_absolute_url(), {"action": "accept"}).status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(suggestion.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("articles:suggestion_list", args=[self.note.public_id])), "Perbaiki definisi")

        self.client.force_login(self.staff)
        self.assertRedirects(self.client.post(suggestion.get_absolute_url(), {
            "action": "accept", "review_note": "Definisi diperbarui",
        }), suggestion.get_absolute_url())
        self.note.refresh_from_db()
        suggestion.refresh_from_db()
        self.assertEqual(self.note.content, self.source.replace("Isi lama.", "Isi pengganti."))
        self.assertEqual(suggestion.status, EditSuggestion.Status.ACCEPTED)
        self.assertEqual(suggestion.reviewer, self.staff)
        self.assertIsNotNone(suggestion.resolved_at)
        self.assertEqual(Notification.objects.get(user=self.reader).target_url, suggestion.get_absolute_url())
        self.assertEqual(self.client.post(suggestion.get_absolute_url(), {"action": "accept"}).status_code, 409)
        self.assertEqual(Notification.objects.filter(user=self.reader).count(), 1)

    @override_settings(STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    def test_editor_upload_stays_private_and_survives_until_suggestion_is_accepted(self):
        self.client.force_login(self.reader)
        output = BytesIO()
        Image.new("RGB", (5, 5), "white").save(output, format="PNG")
        upload_url = reverse("articles:upload_image")

        def upload_image():
            return self.client.post(upload_url, {
                "image": SimpleUploadedFile("contoh.png", output.getvalue(), content_type="image/png"),
            })

        image_url = upload_image().json()["url"]
        retained = ArticleImage.objects.get()
        upload_image()
        abandoned = ArticleImage.objects.exclude(pk=retained.pk).get()
        replacement = f"Definisi baru.\n\n![Ilustrasi]({image_url})"
        self.assertEqual(self.submit(replacement).status_code, 302)
        ArticleImage.objects.update(created_at=now() - timedelta(days=8))
        self.assertEqual(upload_image().status_code, 201)
        self.assertTrue(ArticleImage.objects.filter(pk=retained.pk).exists())
        self.assertFalse(ArticleImage.objects.filter(pk=abandoned.pk).exists())
        self.assertEqual(Client().get(image_url).status_code, 404)

        suggestion = EditSuggestion.objects.get()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(suggestion.get_absolute_url(), {"action": "accept"}).status_code, 302)
        retained.refresh_from_db()
        self.assertEqual(retained.note, self.note)
        self.assertTrue(retained.is_embedded)
        self.assertEqual(Client().get(image_url).status_code, 200)

    def test_stale_suggestion_and_stale_article_form_preserve_newer_content(self):
        self.client.force_login(self.reader)
        self.submit("Perbaikan pertama")
        first = EditSuggestion.objects.get()
        self.submit("Perbaikan kedua")
        second = EditSuggestion.objects.exclude(pk=first.pk).get()

        self.client.force_login(self.owner)
        edit = reverse("articles:edit", args=[self.note.public_id])
        stale_revision = self.client.get(edit).context["edit_revision"]
        self.assertEqual(self.client.post(first.get_absolute_url(), {"action": "accept"}).status_code, 302)
        self.assertEqual(self.client.post(second.get_absolute_url(), {"action": "accept"}).status_code, 409)
        stale_form = self.client.post(edit, {
            "title": self.note.title, "post_type": "article", "content": self.source,
            "rights_confirmed": "on", "action": "publish", "edit_revision": stale_revision,
        })
        self.assertEqual(stale_form.status_code, 409)
        second.refresh_from_db()
        self.note.refresh_from_db()
        self.assertEqual(second.status, EditSuggestion.Status.PENDING)
        self.assertIn("Perbaikan pertama", self.note.content)
        self.assertNotIn("Perbaikan kedua", self.note.content)

    def test_reject_and_withdraw_keep_the_original_content(self):
        self.client.force_login(self.reader)
        self.submit("Perbaikan pertama")
        first = EditSuggestion.objects.get()
        self.submit("Perbaikan kedua")
        second = EditSuggestion.objects.exclude(pk=first.pk).get()
        self.assertRedirects(self.client.post(first.get_absolute_url(), {"action": "withdraw"}), first.get_absolute_url())
        first.refresh_from_db()
        self.assertEqual(first.status, EditSuggestion.Status.WITHDRAWN)
        self.assertIsNone(first.reviewer)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(second.get_absolute_url(), {
            "action": "reject", "review_note": "Mohon tambahkan rujukan.",
        }), second.get_absolute_url())
        second.refresh_from_db()
        self.note.refresh_from_db()
        self.assertEqual(second.status, EditSuggestion.Status.REJECTED)
        self.assertEqual(second.review_note, "Mohon tambahkan rujukan.")
        self.assertEqual(self.note.content, self.source)

    def test_requires_current_section_and_rejects_markdown_that_changes_headings(self):
        self.client.force_login(self.reader)
        for replacement in ("# Judul baru", "\x60\x60\x60\nblok tak tertutup", "Isi lama."):
            with self.subTest(replacement=replacement):
                self.assertTrue(self.submit(replacement).context["form"].errors["replacement"])
        self.assertEqual(self.submit(revision="stale").status_code, 409)
        self.assertEqual(self.client.get(self.create_url("nonexistent")).status_code, 404)
        self.assertFalse(EditSuggestion.objects.exists())

    def test_hidden_article_revokes_reader_access_and_disables_acceptance(self):
        self.client.force_login(self.reader)
        self.submit()
        suggestion = EditSuggestion.objects.get()
        self.note.status = StudyPost.Status.HIDDEN
        self.note.save()
        self.assertEqual(self.client.get(suggestion.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(self.create_url()).status_code, 404)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(suggestion.get_absolute_url()), "Menunggu tinjauan")
        self.assertEqual(self.client.post(suggestion.get_absolute_url(), {"action": "accept"}).status_code, 409)

    def test_accepting_suggestion_keeps_threads_attached_to_repeated_heading(self):
        self.note.content = "## Teori\n\nDefinisi satu.\n\n## Teori\n\nDefinisi dua."
        self.note.save()
        self.client.force_login(self.reader)
        thread_url = reverse("forums:section_create", args=[self.note.public_id, "bagian-teori"])
        self.client.post(thread_url, {
            "title": "Diskusi teori", "body": "Isi", "section_revision": self.note.updated_at.isoformat(),
        })
        thread = Thread.objects.get()
        self.submit("Definisi satu diperbaiki.")
        suggestion = EditSuggestion.objects.get()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(suggestion.get_absolute_url(), {"action": "accept"}).status_code, 302)
        article = self.client.get(self.note.get_absolute_url())
        self.assertEqual(article.context["inline_sections"][0]["threads"], [thread])
        self.assertEqual(article.context["previous_section_threads"], [])
        self.assertContains(self.client.get(suggestion.get_absolute_url()), f'{self.note.get_absolute_url()}#diskusi-bagian-teori')
