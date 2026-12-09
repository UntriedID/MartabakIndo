from io import BytesIO
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from forums.models import Comment

from .models import ArticleImage, StudyPost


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
if True:
    print(42)
```

```unknown-language
<strong>Plain code</strong>
```

```mermaid
flowchart LR
  A["A & B"] --> C["<strong>teks</strong>"]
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
        self.assertRedirects(response, reverse("articles:detail", args=[note.public_id]))
        self.assertContains(Client().get(explore), note.title)
        self.assertContains(Client().get(reverse("core:home")), note.title)


class ArticleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username="penulis")
        cls.other = get_user_model().objects.create_user(username="pengunjung")

    def test_note_links_accept_only_stable_uuids(self):
        note = StudyPost.objects.create(author=self.author, title="Catatan publik", status=StudyPost.Status.PUBLISHED)
        draft = StudyPost.objects.create(author=self.author, title="Draf privat")
        url = note.get_absolute_url()
        self.assertEqual(url, f"/catatan/{note.public_id}/")
        self.assertNotEqual(note.public_id, draft.public_id)
        self.assertContains(self.client.get(reverse("articles:list")), f'href="{url}"')
        self.assertEqual(self.client.get(f"/catatan/{note.pk}/?bagian=contoh").status_code, 404)
        self.assertEqual(self.client.get(f"/catatan/{draft.pk}/").status_code, 404)
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(f"/catatan/{uuid4()}/").status_code, 404)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(f"/catatan/{draft.pk}/").status_code, 404)
        self.assertContains(self.client.get(draft.get_absolute_url()), draft.title)
        note.title = "Judul disunting"
        note.save()
        note.refresh_from_db()
        self.assertEqual(note.get_absolute_url(), url)

    def test_article_editor_announces_progress_and_word_count(self):
        self.client.force_login(self.author)
        response = self.client.get(reverse("articles:create"))
        self.assertContains(response, 'aria-current="step"')
        self.assertContains(response, 'aria-live="polite" aria-atomic="true"')
        self.assertContains(response, "data-visual-editor")
        self.assertContains(response, "data-editor-toc")
        self.assertContains(response, reverse("articles:upload_image"))
        self.assertNotContains(response, "data-markdown-preview")

    def test_metadata_fields_show_word_limits(self):
        self.client.force_login(self.author)
        response = self.client.get(reverse("articles:create"))
        self.assertContains(response, 'data-word-count-for="id_title" data-word-limit="25"')
        self.assertContains(response, 'data-word-count-for="id_summary" data-word-limit="450"')
        self.assertContains(response, '<textarea')

    def test_table_of_contents_uses_rendered_headings_and_unique_anchors(self):
        post = StudyPost.objects.create(
            author=self.author, title="Daftar isi", status=StudyPost.Status.PUBLISHED,
            content=(
                '# **Topik**\n\n### Topik\n\n## Topik-2\n\n# Topik\n\n'
                '```python\n# bukan judul\n```\n\n## [Analisis](https://example.org)\n'
            ),
        )
        response = self.client.get(reverse("articles:detail", args=[post.public_id]))
        self.assertContains(response, 'aria-label="Daftar isi"')
        self.assertNotContains(response, 'href="#bagian-bukan-judul"')
        for anchor in ("topik", "topik-2", "topik-2-2", "topik-3", "analisis"):
            self.assertContains(response, f'href="#bagian-{anchor}"', count=1)
            self.assertContains(response, f'id="bagian-{anchor}"', count=1)
        self.assertContains(response, 'href="#bagian-analisis">Analisis</a>')

    def test_published_note_renders_milkdown_blank_paragraphs(self):
        post = StudyPost.objects.create(
            author=self.author, title="Jeda baris", status=StudyPost.Status.PUBLISHED,
            content=(
                "Paragraf pertama\n\n<br />\n\nParagraf kedua\n\n"
                "`<br />`\n\n"
                "```\n<br />\n```\n\n"
                "\\<br />\n\n"
                "Contoh <br /> di tengah paragraf.\n\n"
                "<br onclick=\"alert(1)\">\n\n"
                "| Kolom |\n| --- |\n| <br /> |"
            ),
        )
        response = self.client.get(reverse("articles:detail", args=[post.public_id]))
        self.assertContains(
            response, "<p>Paragraf pertama</p><p><br></p><p>Paragraf kedua</p>", html=True,
        )
        self.assertContains(response, "<td><br></td>", html=True)
        self.assertContains(response, "<code>&lt;br /&gt;</code>")
        self.assertContains(response, "<pre><code>&lt;br /&gt;\n</code></pre>")
        self.assertContains(response, "<p>&lt;br /&gt;</p>")
        self.assertContains(response, "Contoh &lt;br /&gt; di tengah paragraf.")
        self.assertContains(response, "&lt;br onclick=")

    @override_settings(STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    def test_article_image_upload_and_visibility_follow_the_saved_note(self):
        upload_url = reverse("articles:upload_image")
        self.assertEqual(self.client.post(upload_url).status_code, 302)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.author)
        self.assertEqual(csrf_client.post(upload_url).status_code, 403)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(upload_url).status_code, 405)
        malformed = SimpleUploadedFile("invalid.png", b"invalid image", content_type="image/png")
        self.assertEqual(self.client.post(upload_url, {"image": malformed}).status_code, 400)
        self.assertFalse(ArticleImage.objects.exists())

        output = BytesIO()
        Image.new("RGB", (10, 10), "white").save(output, format="PNG")
        upload = SimpleUploadedFile("tabel.png", output.getvalue(), content_type="image/png")
        uploaded = self.client.post(upload_url, {"image": upload})
        self.assertEqual(uploaded.status_code, 201)
        image_url = uploaded.json()["url"]
        image = ArticleImage.objects.get()
        self.assertIsNone(image.note_id)
        self.assertEqual(Client().get(image_url).status_code, 404)
        self.assertEqual(self.client.get(image_url)["Content-Type"], "image/webp")

        other_client = Client()
        other_client.force_login(self.other)
        self.assertEqual(other_client.get(image_url).status_code, 404)
        payload = {
            "title": "Tabel", "post_type": "article", "rights_confirmed": True, "action": "draft",
            "content": f"```\n![Contoh]({image_url})\n```",
        }
        self.assertEqual(self.client.post(reverse("articles:create"), payload).status_code, 302)
        note = StudyPost.objects.get()
        image.refresh_from_db()
        self.assertIsNone(image.note_id)

        markdown = f"![Tabel contoh]({image_url})"
        autosave = reverse("articles:autosave", args=[note.public_id])
        self.assertTrue(self.client.post(autosave, {
            "revision": note.updated_at.isoformat(), "title": note.title, "content": markdown,
        }).json()["saved"])
        self.assertEqual(Client().get(image_url).status_code, 404)
        image.refresh_from_db()
        self.assertEqual(image.note_id, note.pk)

        detail = reverse("articles:detail", args=[note.public_id])
        edit = reverse("articles:edit", args=[note.public_id])
        self.assertRedirects(self.client.post(edit, payload | {"content": markdown, "action": "publish"}), detail)
        response = Client().get(image_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertTrue(b"".join(response.streaming_content).startswith(b"RIFF"))
        self.assertContains(Client().get(detail), f'src="{image_url}"')
        self.assertContains(Client().get(detail), 'alt="Tabel contoh"')

        StudyPost.objects.filter(pk=note.pk).update(status=StudyPost.Status.HIDDEN)
        self.assertEqual(Client().get(image_url).status_code, 404)
        StudyPost.objects.filter(pk=note.pk).update(status=StudyPost.Status.PUBLISHED)

        self.assertRedirects(self.client.post(edit, payload | {"action": "publish"}), detail)
        self.assertEqual(Client().get(image_url).status_code, 404)
        self.assertEqual(self.client.get(image_url).status_code, 200)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("articles:delete", args=[note.public_id]))
        self.assertFalse(ArticleImage.objects.exists())
        self.assertFalse(default_storage.exists(image.file.name))

    def test_title_and_summary_word_limits_cover_form_and_autosave(self):
        self.client.force_login(self.author)
        create_url = reverse("articles:create")
        title = " ".join(["judul"] * 25)
        summary = " ".join(["deskripsi"] * 450)
        payload = {
            "title": title,
            "post_type": "article",
            "semester": "Semester 3",
            "academic_year": "2026/2027",
            "summary": summary,
            "content": "Isi catatan",
            "rights_confirmed": True,
            "action": "draft",
        }

        response = self.client.post(create_url, payload | {"title": " ".join(["judul"] * 26)})
        self.assertEqual(response.context["form"].errors["title"][0], "Judul maksimal 25 kata.")
        response = self.client.post(create_url, payload | {"summary": " ".join(["deskripsi"] * 451)})
        self.assertEqual(response.context["form"].errors["summary"][0], "Deskripsi maksimal 450 kata.")

        response = self.client.post(create_url, payload)
        self.assertEqual(response.status_code, 302)
        draft = StudyPost.objects.get()
        self.assertEqual(draft.title, title)
        self.assertEqual(draft.summary, summary)
        autosave_url = reverse("articles:autosave", args=[draft.public_id])
        fields = {
            "revision": draft.updated_at.isoformat(),
            "title": title,
            "summary": summary,
            "content": "Isi catatan",
        }
        self.assertEqual(
            self.client.post(autosave_url, fields | {"title": " ".join(["judul"] * 26)}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(autosave_url, fields | {"summary": " ".join(["deskripsi"] * 451)}).status_code,
            400,
        )
        self.assertTrue(self.client.post(autosave_url, fields).json()["saved"])
        draft.refresh_from_db()
        self.assertEqual(draft.summary, summary)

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
        for fragment in (
            "<table>", "<math", "<mfrac>", 'type="checkbox"', "<pre>", "footnote",
            '<span class="tok-k">if</span>', '<span class="tok-mi">42</span>',
            '<code class="language-unknown-language">&lt;strong&gt;Plain code&lt;/strong&gt;',
        ):
            self.assertContains(preview, fragment)

        saved = self.client.post(create_url, payload | {"action": "draft"})
        self.assertEqual(saved.status_code, 302, saved.context and saved.context["form"].errors)
        draft = StudyPost.objects.get()
        edit_url = reverse("articles:edit", args=[draft.public_id])
        detail_url = reverse("articles:detail", args=[draft.public_id])
        self.assertRedirects(saved, edit_url)
        self.assertContains(self.client.get(edit_url), f'data-revision="{draft.updated_at.isoformat()}"')
        self.assertEqual(Client().get(detail_url).status_code, 404)
        self.assertNotContains(Client().get(reverse("core:home")), draft.title)
        self.assertNotContains(Client().get(reverse("articles:list")), "Topik Catatan")

        autosave = reverse("articles:autosave", args=[draft.public_id])
        fields = {"revision": draft.updated_at.isoformat(), "title": draft.title, "content": "Updated"}
        self.assertTrue(self.client.post(autosave, fields).json()["saved"])
        self.assertEqual(self.client.post(autosave, fields).status_code, 409)
        self.assertRedirects(self.client.post(edit_url, payload | {"action": "publish"}), detail_url)
        published = Client().get(detail_url)
        self.assertContains(published, preview.content.decode().strip())
        self.assertContains(published, '<code class="language-mermaid">flowchart LR')
        self.assertContains(published, 'A["A &amp; B"]')
        self.assertNotContains(published, "<strong>teks</strong>")
        self.assertContains(Client().get(reverse("articles:list")), '<option value="Topik Catatan">')
        draft.refresh_from_db()
        self.assertEqual(draft.view_count, 0)
        view_url = reverse("articles:record_view", args=[draft.public_id])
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
        self.assertContains(self.client.get(reverse("articles:detail", args=[post.public_id])), "<mark>lama</mark>")

        self.client.force_login(self.author)
        self.assertNotContains(self.client.get(reverse("articles:edit", args=[post.public_id])), "data-visual-editor")
        saved = self.client.post(reverse("articles:create"), {
            "title": "PDF", "post_type": "pdf",
            "semester": "Semester 3-4", "rights_confirmed": True, "action": "draft",
            "files": SimpleUploadedFile("test.pdf", b"%PDF-1.5\n", content_type="application/pdf"),
        })
        self.assertEqual(saved.status_code, 302, saved.context and saved.context["form"].errors)
        pdf = StudyPost.objects.get(post_type=StudyPost.PostType.PDF)
        file = pdf.files.get()
        url = reverse("articles:preview", args=[pdf.public_id, file.public_id])
        self.assertEqual(url, f"/catatan/{pdf.public_id}/pratinjau/{file.public_id}/")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(Client().get(url).status_code, 404)
        old_url = f"/catatan/{pdf.pk}/pratinjau/{file.pk}/"
        self.assertEqual(self.client.get(old_url).status_code, 404)
        self.assertEqual(self.client.get(f"/catatan/{pdf.public_id}/pratinjau/{file.pk}/").status_code, 404)
        mismatched = reverse("articles:preview", args=[post.public_id, file.public_id])
        self.assertEqual(self.client.get(mismatched).status_code, 404)

    def test_comment_owner_or_staff_only(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan", status=StudyPost.Status.PUBLISHED,
        )
        self.client.force_login(self.author)
        add = reverse("forums:add_comment", args=[note.public_id])
        self.assertRedirects(
            self.client.post(add, {"body": "Lama"}),
            reverse("articles:detail", args=[note.public_id]),
        )
        comment = Comment.objects.get(note=note)
        view = reverse("articles:record_view", args=[note.public_id])
        self.assertEqual(self.client.post(view).status_code, 204)
        note.refresh_from_db()
        self.assertEqual(note.view_count, 0)
        edit = reverse("forums:comment_edit", args=[note.public_id, comment.public_id])
        delete = reverse("forums:comment_delete", args=[note.public_id, comment.public_id])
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
            reverse("articles:detail", args=[note.public_id]),
            {"action": "rate", "value": "5"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(response.json(), {"saved": True, "value": 5, "average": 5.0, "count": 1})

    def test_cas_session_can_publish(self):
        self.client.force_login(self.author, backend="django_cas_ng.backends.CASBackend")
        response = self.client.post(reverse("articles:create"), {
            "title": "Artikel SSO", "post_type": "article",
            "semester": "Semester 3-4", "rights_confirmed": True, "action": "publish",
            "content": "# Artikel SSO",
        })
        note = StudyPost.objects.get()
        self.assertRedirects(response, reverse("articles:detail", args=[note.public_id]))
        self.assertEqual(note.author, self.author)
        self.assertEqual(note.status, StudyPost.Status.PUBLISHED)
