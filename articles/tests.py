from unittest import skipUnless

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from forums.models import Comment

from .models import StudyPost


SOURCE = """
## Contoh

| A | B |
|---|---|
| 1 | 2 |

- [x] Selesai

Rujukan[^1] dan $x^2$.

$$
\\frac{1}{2}
$$

[^1]: Catatan kaki

```python
print(42)
```

<strong>HTML teks biasa</strong>
"""


class EmptySiteTests(TestCase):
    def test_first_user_can_publish_without_seed_data(self):
        self.assertContains(
            self.client.get(reverse("articles:home")), "Belum ada catatan yang dibagikan",
        )
        explore = reverse("articles:list")
        self.assertContains(self.client.get(explore), "Belum ada catatan yang dibagikan")
        self.assertContains(self.client.get(explore, {"q": "matematika"}), "Tidak ada catatan yang cocok")
        self.assertContains(self.client.get(reverse("forums:list")), "Belum ada topik")

        self.assertRedirects(self.client.post(reverse("account_signup"), {
            "username": "penulis-pertama",
            "password1": "Choice-Lemon-57",
            "password2": "Choice-Lemon-57",
        }), reverse("articles:home"))
        self.assertContains(self.client.get(reverse("articles:dashboard")), "Belum ada catatan")

        response = self.client.post(reverse("articles:create"), {
            "title": "Catatan pertama", "post_type": "article", "content": "# Halo",
            "rights_confirmed": True, "action": "publish",
        })
        note = StudyPost.objects.get(title="Catatan pertama")
        self.assertRedirects(response, reverse("articles:detail", args=[note.pk]))
        self.assertContains(Client().get(explore), note.title)
        self.assertContains(Client().get(reverse("core:home")), note.title)


class ArticleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username="penulis")
        cls.other = get_user_model().objects.create_user(username="pengunjung")

    def test_draft_preview_autosave_and_publish(self):
        self.client.force_login(self.author)
        payload = {
            "title": "Contoh Markdown", "post_type": "article",
            "semester": "Semester 3-4", "rights_confirmed": True, "content": SOURCE,
            "tags_text": "Topik Catatan",
        }
        create_url = reverse("articles:create")
        preview = self.client.post(reverse("articles:preview_article"), {"content": SOURCE})
        self.assertEqual(StudyPost.objects.count(), 0)
        for fragment in ("<table>", "<math", "<mfrac>", 'type="checkbox"', "<pre>", "footnote", 'style="color:', "&lt;strong&gt;"):
            self.assertContains(preview, fragment)

        saved = self.client.post(create_url, payload | {"action": "draft"})
        self.assertEqual(saved.status_code, 302, saved.context and saved.context["form"].errors)
        draft = StudyPost.objects.get()
        edit_url = reverse("articles:edit", args=[draft.pk])
        detail_url = reverse("articles:detail", args=[draft.pk])
        self.assertRedirects(saved, edit_url)
        self.assertContains(self.client.get(edit_url), f'data-revision="{draft.updated_at.isoformat()}"')
        self.assertEqual(Client().get(detail_url).status_code, 404)
        self.assertNotContains(Client().get(reverse("core:home")), draft.title)
        self.assertNotContains(Client().get(reverse("articles:list")), "Topik Catatan")

        autosave = reverse("articles:autosave", args=[draft.pk])
        fields = {"revision": draft.updated_at.isoformat(), "title": draft.title, "content": "Updated"}
        self.assertTrue(self.client.post(autosave, fields).json()["saved"])
        self.assertEqual(self.client.post(autosave, fields).status_code, 409)
        self.assertRedirects(self.client.post(edit_url, payload | {"action": "publish"}), detail_url)
        self.assertContains(Client().get(detail_url), preview.content.decode().strip())
        self.assertContains(Client().get(reverse("articles:list")), '<option value="Topik Catatan">')
        draft.refresh_from_db()
        self.assertEqual(draft.view_count, 0)
        view_url = reverse("articles:record_view", args=[draft.pk])
        self.assertEqual(self.client.get(view_url).status_code, 405)
        self.assertEqual(self.client.post(view_url).status_code, 204)

    @override_settings(STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    def test_legacy_and_pdf_visibility(self):
        post = StudyPost.objects.create(
            author=self.author, title="Lama", content="==lama==",
            content_format=StudyPost.ContentFormat.LEGACY, status=StudyPost.Status.PUBLISHED,
        )
        self.assertContains(self.client.get(reverse("articles:detail", args=[post.pk])), "<mark>lama</mark>")

        self.client.force_login(self.author)
        saved = self.client.post(reverse("articles:create"), {
            "title": "PDF", "post_type": "pdf",
            "semester": "Semester 3-4", "rights_confirmed": True, "action": "draft",
            "files": SimpleUploadedFile("test.pdf", b"%PDF-1.5\n", content_type="application/pdf"),
        })
        self.assertEqual(saved.status_code, 302, saved.context and saved.context["form"].errors)
        pdf = StudyPost.objects.get(post_type=StudyPost.PostType.PDF)
        file = pdf.files.get()
        url = reverse("articles:preview", args=[pdf.pk, file.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(Client().get(url).status_code, 404)

    def test_comment_owner_or_staff_only(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED,
        )
        self.client.force_login(self.author)
        add = reverse("forums:add_comment", args=[note.pk])
        self.assertRedirects(
            self.client.post(add, {"body": "Lama"}),
            reverse("articles:detail", args=[note.pk]),
        )
        comment = Comment.objects.get(note=note)
        view = reverse("articles:record_view", args=[note.pk])
        self.assertEqual(self.client.post(view).status_code, 204)
        note.refresh_from_db()
        self.assertEqual(note.view_count, 0)
        edit = reverse("forums:comment_edit", args=[note.pk, comment.pk])
        delete = reverse("forums:comment_delete", args=[note.pk, comment.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(edit, {"body": "Ubah"}).status_code, 403)
        self.assertEqual(self.client.post(delete).status_code, 403)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(delete).status_code, 200)
        self.assertTrue(Comment.objects.filter(pk=comment.pk).exists())
        self.assertEqual(self.client.post(edit, {"body": "Baru"}).status_code, 302)
        comment.refresh_from_db()
        self.assertEqual(comment.body, "Baru")
        self.assertEqual(self.client.post(delete).status_code, 302)
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())

    def test_article_rating_still_returns_json(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED,
        )
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("articles:detail", args=[note.pk]),
            {"action": "rate", "value": "5"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(response.json(), {"saved": True, "value": 5, "average": 5.0, "count": 1})

    @skipUnless(settings.CAS_ENABLED, "CAS is disabled")
    def test_cas_session_can_publish(self):
        self.client.force_login(self.author, backend="accounts.backends.UICASBackend")
        response = self.client.post(reverse("articles:create"), {
            "title": "Artikel SSO", "post_type": "article",
            "semester": "Semester 3-4", "rights_confirmed": True, "action": "publish",
            "content": "# Artikel SSO",
        })
        note = StudyPost.objects.get()
        self.assertRedirects(response, reverse("articles:detail", args=[note.pk]))
        self.assertEqual(note.author, self.author)
        self.assertEqual(note.status, StudyPost.Status.PUBLISHED)
