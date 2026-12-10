from io import BytesIO
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from forums.models import Comment

from .models import ArticleImage, Collection, NoteFile, Notification, Rating, StudyPost, Tag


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

    def test_note_detail_shows_one_download_form_per_file(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan PDF",
            post_type=StudyPost.PostType.PDF, status=StudyPost.Status.PUBLISHED,
        )
        files = [
            NoteFile.objects.create(note=note, original_name=name, file=f"notes/{name}")
            for name in ("catatan.pdf", "lampiran.pdf")
        ]

        response = self.client.get(note.get_absolute_url())
        for attachment in files:
            url = reverse("articles:download", args=[note.public_id, attachment.public_id])
            self.assertContains(response, f'action="{url}"', count=1)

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

    def test_tag_search_only_returns_names_used_on_published_notes(self):
        url = reverse("articles:tag_search")
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('account_login')}?next={url}")

        public_tag = Tag.objects.create(name="Kuis Aljabar", slug="kuis-aljabar")
        Tag.objects.create(name="Kuis Belum Dipakai", slug="kuis-belum-dipakai")
        for status in StudyPost.Status.values:
            note = StudyPost.objects.create(author=self.other, title=status, status=status)
            note.tags.add(
                public_tag if status == StudyPost.Status.PUBLISHED
                else Tag.objects.create(name=f"Kuis {status}", slug=f"kuis-{status}"),
            )
        second_note = StudyPost.objects.create(
            author=self.other, title="Catatan kedua", status=StudyPost.Status.PUBLISHED,
        )
        second_note.tags.add(public_tag)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(url).json(), {"results": [public_tag.name]})
        self.assertEqual(self.client.get(url, {"q": "  ALJABAR  "}).json(), {"results": [public_tag.name]})
        self.assertEqual(self.client.get(url, {"q": "belum"}).json(), {"results": []})
        self.assertEqual(self.client.post(url).status_code, 405)

        extra = Tag.objects.bulk_create([
            Tag(name=f"Kuis {index}", slug=f"kuis-{index}") for index in range(12)
        ])
        second_note.tags.add(*extra)
        self.assertEqual(len(self.client.get(url, {"q": "kuis"}).json()["results"]), 10)

    def test_note_tag_input_reuses_existing_names_and_saves_new_tags(self):
        existing = Tag.objects.create(name="Kuis Aljabar", slug="aljabar")
        self.client.force_login(self.author)
        create = reverse("articles:create")
        self.assertContains(self.client.get(create), reverse("articles:tag_search"))
        payload = {
            "title": "Catatan bertag", "post_type": "article", "content": "Isi catatan",
            "rights_confirmed": True, "action": "draft",
        }
        rejected = self.client.post(create, payload | {"tags_text": "a" * 41})
        self.assertContains(rejected, "Setiap tag maksimal 40 karakter.")
        self.assertFalse(StudyPost.objects.exists())

        self.assertEqual(self.client.post(create, payload | {"tags_text": "Kuis Aljabar, UTS,"}).status_code, 302)
        note = StudyPost.objects.get()
        self.assertEqual(set(note.tags.all()), {existing, Tag.objects.get(slug="uts")})
        edit = reverse("articles:edit", args=[note.public_id])
        self.assertContains(self.client.get(edit), 'value="Kuis Aljabar, UTS"')
        self.assertEqual(self.client.post(edit, payload | {"tags_text": "UTS"}).status_code, 302)
        self.assertEqual(list(note.tags.values_list("name", flat=True)), ["UTS"])

    def test_note_semester_rejects_free_text_and_preserves_legacy_values_on_edit(self):
        self.client.force_login(self.author)
        create = reverse("articles:create")
        payload = {
            "title": "Catatan semester", "post_type": "article", "content": "Isi catatan",
            "rights_confirmed": True, "action": "draft",
        }
        self.assertContains(self.client.get(create), 'type="number" name="semester"')
        for value in ("Semester 3", "3-4", "3.5", "3.0", "3e1"):
            with self.subTest(value=value):
                rejected = self.client.post(create, payload | {"semester": value})
                self.assertTrue(rejected.context["form"].has_error("semester", "invalid"))
        self.assertFalse(StudyPost.objects.exists())

        self.assertEqual(self.client.post(create, payload | {"semester": "+026"}).status_code, 302)
        note = StudyPost.objects.get()
        self.assertEqual(note.semester, "26")
        note.semester = "Semester 3-4"
        note.save(update_fields=["semester"])
        edit = reverse("articles:edit", args=[note.public_id])
        self.assertContains(self.client.get(edit), "Semester lama adalah Semester 3-4.")
        self.assertEqual(self.client.post(edit, payload | {"semester": ""}).status_code, 302)
        note.refresh_from_db()
        self.assertEqual(note.semester, "Semester 3-4")
        self.assertEqual(self.client.post(edit, payload | {"semester": "0"}).status_code, 302)
        note.refresh_from_db()
        self.assertEqual(note.semester, "0")

    def test_explore_filters_by_whole_semester_number(self):
        for semester in ("3", "13", "-3", "Semester 3", "Semester 3-4", "0"):
            StudyPost.objects.create(
                author=self.author, title=f"Catatan {semester}", semester=semester,
                status=StudyPost.Status.PUBLISHED,
            )
        explore = reverse("articles:list")
        response = self.client.get(explore, {"semester": "3"})
        self.assertContains(response, 'type="number" name="semester"')
        self.assertSetEqual({note.semester for note in response.context["posts"]}, {"3", "Semester 3", "Semester 3-4"})
        for value, expected in (("0", {"0"}), ("-3", {"-3"}), ("4", {"Semester 3-4"})):
            with self.subTest(value=value):
                response = self.client.get(explore, {"semester": value})
                self.assertSetEqual({note.semester for note in response.context["posts"]}, expected)
        self.assertContains(self.client.get(explore, {"semester": "3-4"}), "Masukkan angka bulat untuk semester.")

    def test_article_tags_link_to_tag_filtered_explore_results(self):
        tag_db = Tag.objects.create(name="Basis Data", slug="basis-data")
        tag_other = Tag.objects.create(name="Jaringan", slug="jaringan")
        tagged_note = StudyPost.objects.create(
            author=self.author,
            title="Ringkasan SQL",
            status=StudyPost.Status.PUBLISHED,
        )
        tagged_note.tags.add(tag_db)
        draft_tagged = StudyPost.objects.create(
            author=self.author,
            title="Draf SQL",
            status=StudyPost.Status.DRAFT,
        )
        draft_tagged.tags.add(tag_db)
        title_only_note = StudyPost.objects.create(
            author=self.author,
            title="Catatan Basis Data Tanpa Tag",
            status=StudyPost.Status.PUBLISHED,
        )
        other_tag_note = StudyPost.objects.create(
            author=self.author,
            title="Ringkasan TCP",
            status=StudyPost.Status.PUBLISHED,
        )
        other_tag_note.tags.add(tag_other)

        explore_url = reverse("articles:list")
        expected_href = f'href="{explore_url}?tag=basis-data"'

        detail_response = self.client.get(reverse("articles:detail", args=[tagged_note.public_id]))
        self.assertContains(detail_response, expected_href)
        self.assertContains(detail_response, "#Basis Data")

        list_response = self.client.get(explore_url)
        self.assertContains(list_response, expected_href)

        filtered = self.client.get(explore_url, {"tag": "basis-data"})
        self.assertEqual(list(filtered.context["posts"]), [tagged_note])
        self.assertContains(filtered, "Hasil untuk tag")
        self.assertContains(filtered, "#Basis Data ×")
        self.assertNotContains(filtered, "Hasil untuk tag #Basis Data")
        self.assertNotContains(filtered, title_only_note.title)
        self.assertNotContains(filtered, other_tag_note.title)
        self.assertNotContains(filtered, draft_tagged.title)

        filtered_by_name = self.client.get(explore_url, {"tag": "basis data"})
        self.assertEqual(list(filtered_by_name.context["posts"]), [tagged_note])

        tag_uts = Tag.objects.create(name="UTS", slug="uts")
        both_tags_note = StudyPost.objects.create(
            author=self.author,
            title="Latihan UTS Basis Data",
            status=StudyPost.Status.PUBLISHED,
        )
        both_tags_note.tags.add(tag_db, tag_uts)

        multi_comma = self.client.get(explore_url, {"tag": "basis-data,uts"})
        self.assertEqual(list(multi_comma.context["posts"]), [both_tags_note])
        self.assertContains(multi_comma, 'data-tag-picker')
        self.assertContains(multi_comma, f'data-search-url="{reverse("articles:public_tag_search")}"')
        self.assertContains(multi_comma, 'value="Basis Data, UTS"')
        self.assertContains(multi_comma, "#Basis Data ×")
        self.assertContains(multi_comma, "#UTS ×")
        self.assertContains(multi_comma, f'href="{explore_url}?tag=uts"')
        self.assertContains(multi_comma, f'href="{explore_url}?tag=basis-data"')

        multi_repeated = self.client.get(f"{explore_url}?tag=basis-data&tag=uts")
        self.assertEqual(list(multi_repeated.context["posts"]), [both_tags_note])

        draft_only_tag = Tag.objects.create(name="Rahasia", slug="rahasia")
        draft_tagged.tags.add(draft_only_tag)
        public_tag_url = reverse("articles:public_tag_search")
        self.assertEqual(
            self.client.get(public_tag_url, {"q": "basis"}).json(),
            {"results": ["Basis Data"]},
        )
        self.assertEqual(
            self.client.get(public_tag_url, {"q": "rahasia"}).json(),
            {"results": []},
        )

    def test_note_admin_uses_the_same_semester_validation(self):
        staff = get_user_model().objects.create_superuser(username="semester-admin")
        self.client.force_login(staff)
        add = reverse("admin:articles_studypost_add")
        self.assertContains(self.client.get(add), 'type="number" name="semester"')
        payload = {
            "author": staff.pk, "title": "Catatan admin", "post_type": "article",
            "content_format": "markdown", "status": "draft",
        }
        rejected = self.client.post(add, payload | {"semester": "bebas"})
        self.assertTrue(rejected.context["adminform"].form.has_error("semester", "invalid"))
        self.assertEqual(self.client.post(add, payload | {"semester": "12"}).status_code, 302)
        self.assertEqual(StudyPost.objects.get().semester, "12")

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
            "semester": "3",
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
            "semester": "3", "rights_confirmed": True, "content": SOURCE,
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
            "semester": "3", "rights_confirmed": True, "action": "draft",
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
        self.client.force_login(self.author, backend="accounts.backends.CatetPacilCASBackend")
        response = self.client.post(reverse("articles:create"), {
            "title": "Artikel SSO", "post_type": "article",
            "semester": "3", "rights_confirmed": True, "action": "publish",
            "content": "# Artikel SSO",
        })
        note = StudyPost.objects.get()
        self.assertRedirects(response, reverse("articles:detail", args=[note.public_id]))
        self.assertEqual(note.author, self.author)
        self.assertEqual(note.status, StudyPost.Status.PUBLISHED)

    def test_notifications_created_on_rating_and_can_be_marked_read(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan Bernilai", status=StudyPost.Status.PUBLISHED,
        )
        self.client.force_login(self.other)
        self.client.post(
            note.get_absolute_url(),
            {"action": "rate", "value": "5"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        ajax_notification = Notification.objects.get(user=self.author)
        self.assertEqual(ajax_notification.get_target_url(), note.get_absolute_url())

        ajax_notification.delete()
        Rating.objects.filter(note=note, author=self.other).delete()

        self.client.post(note.get_absolute_url(), {"action": "rate", "value": "4"})
        notification = Notification.objects.get(user=self.author)
        self.assertFalse(notification.is_read)

        read_url = reverse("articles:notification_read", args=[notification.pk])
        self.assertEqual(self.client.get(read_url).status_code, 405)
        self.assertEqual(self.client.post(read_url).status_code, 404)

        self.client.force_login(self.author)
        dashboard = self.client.get(reverse("articles:dashboard"))
        self.assertContains(dashboard, notification.message)

        opened = self.client.post(read_url, {"open": "1"})
        self.assertRedirects(opened, note.get_absolute_url())
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

        extra = Notification.objects.create(
            user=self.author, note=note, message="Notifikasi tambahan",
        )
        self.client.post(reverse("articles:notifications_read_all"))
        extra.refresh_from_db()
        self.assertTrue(extra.is_read)

    def test_collection_crud_and_uuid_enforcement(self):
        note = StudyPost.objects.create(
            author=self.author, title="Catatan Folder", status=StudyPost.Status.PUBLISHED,
        )
        self.client.force_login(self.author)
        create_url = reverse("articles:collection_create")
        self.client.post(create_url, {"name": "Persiapan UTS"})
        collection = Collection.objects.get(user=self.author)

        duplicate = self.client.post(create_url, {"name": "Persiapan UTS"}, follow=True)
        self.assertContains(duplicate, "Kamu sudah punya folder dengan nama ini.")
        self.assertEqual(Collection.objects.filter(user=self.author).count(), 1)

        self.assertEqual(
            self.client.post(note.get_absolute_url(), {"action": "collection", "collection": str(collection.pk)}).status_code,
            404,
        )
        self.client.post(
            note.get_absolute_url(),
            {"action": "collection", "collection": str(collection.public_id)},
        )
        detail_url = reverse("articles:collection_detail", args=[collection.public_id])
        self.assertContains(self.client.get(detail_url), note.title)

        other_client = Client()
        other_client.force_login(self.other)
        rename_url = reverse("articles:collection_rename", args=[collection.public_id])
        remove_url = reverse("articles:collection_remove_note", args=[collection.public_id, note.public_id])
        delete_url = reverse("articles:collection_delete", args=[collection.public_id])
        for url in (detail_url, rename_url, remove_url, delete_url):
            self.assertEqual(other_client.post(url, {"name": "Diambil"}).status_code, 404)

        self.client.post(rename_url, {"name": "Persiapan UAS"})
        collection.refresh_from_db()
        self.assertEqual(collection.name, "Persiapan UAS")

        self.client.post(remove_url)
        self.assertFalse(collection.notes.exists())

        self.client.post(delete_url)
        self.assertFalse(Collection.objects.filter(pk=collection.pk).exists())

    @override_settings(STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    })
    def test_edit_pdf_can_reorder_and_delete_existing_files(self):
        note = StudyPost.objects.create(
            author=self.author,
            title="Kumpulan PDF",
            post_type=StudyPost.PostType.PDF,
            status=StudyPost.Status.PUBLISHED,
        )
        first = NoteFile.objects.create(
            note=note,
            file=SimpleUploadedFile("satu.pdf", b"%PDF-1.5\nfirst", content_type="application/pdf"),
            original_name="satu.pdf",
            position=0,
        )
        second = NoteFile.objects.create(
            note=note,
            file=SimpleUploadedFile("dua.pdf", b"%PDF-1.5\nsecond", content_type="application/pdf"),
            original_name="dua.pdf",
            position=1,
        )
        self.client.force_login(self.author)
        edit_url = reverse("articles:edit", args=[note.public_id])

        page = self.client.get(edit_url)
        self.assertContains(page, "satu.pdf")
        self.assertContains(page, "dua.pdf")

        base_payload = {
            "title": note.title,
            "post_type": "pdf",
            "rights_confirmed": True,
            "action": "publish",
        }
        invalid = self.client.post(
            edit_url,
            base_payload | {"remove_files": [str(first.public_id), str(second.public_id)]},
        )
        self.assertEqual(invalid.context["form"].errors["files"][0], "Pilih setidaknya satu file PDF.")
        self.assertEqual(note.files.count(), 2)

        with self.captureOnCommitCallbacks(execute=True):
            reordered = self.client.post(
                edit_url,
                base_payload
                | {
                    "existing_file_order": [str(second.public_id), str(first.public_id)],
                    "remove_files": [str(first.public_id)],
                },
            )
        self.assertRedirects(reordered, note.get_absolute_url())
        self.assertFalse(NoteFile.objects.filter(pk=first.pk).exists())
        self.assertFalse(default_storage.exists(first.file.name))
        second.refresh_from_db()
        self.assertEqual(second.position, 0)

    def test_inline_latex_rendering_sanitization_and_preview_endpoint(self):
        preview_url = reverse("articles:preview_inline_latex")
        self.assertEqual(self.client.post(preview_url, {"text": "$x^2$"}).status_code, 302)

        self.client.force_login(self.author)
        self.assertEqual(self.client.get(preview_url).status_code, 405)

        too_long = self.client.post(preview_url, {"text": "a" * 5_001})
        self.assertEqual(too_long.status_code, 400)

        math_resp = self.client.post(
            preview_url,
            {
                "text": r"<script>alert(1)</script> Teorema $a^2 + b^2 = c^2$ dan \$100",
                "multiline": "0",
            },
        )
        self.assertEqual(math_resp.status_code, 200)
        self.assertEqual(math_resp["Cache-Control"], "no-store")
        payload = math_resp.json()
        self.assertTrue(payload["has_math"])
        self.assertIn("<math", payload["html"])
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", payload["html"])
        self.assertIn("dan $100", payload["html"])
        self.assertNotIn("<script>", payload["html"])

        multiline_resp = self.client.post(
            preview_url,
            {"text": "Baris 1 $\\frac{1}{2}$\nBaris 2", "multiline": "1"},
        )
        self.assertTrue(multiline_resp.json()["has_math"])
        self.assertIn("<br>", multiline_resp.json()["html"])
        self.assertIn("<mfrac>", multiline_resp.json()["html"])

        price_resp = self.client.post(preview_url, {"text": "Harga $5 dan $10"})
        self.assertFalse(price_resp.json()["has_math"])
        self.assertEqual(price_resp.json()["html"], "Harga $5 dan $10")

        trig_resp = self.client.post(preview_url, {"text": r"Fungsi $\sin x$, $\sin{x}$, dan $\sin(x)$"})
        trig_html = trig_resp.json()["html"]
        self.assertIn('<mi>sin</mi><mspace width="0.167em"></mspace><mi>x</mi>', trig_html)
        self.assertIn('<mi>sin</mi><mspace width="0.167em"></mspace><mrow><mi>x</mi></mrow>', trig_html)
        self.assertIn('<mi>sin</mi><mo stretchy="false">(</mo><mi>x</mi>', trig_html)

        note = StudyPost.objects.create(
            author=self.author,
            title=r"Teorema $a^2 + b^2 = c^2$",
            summary="Penjelasan $\\frac{1}{2}$\nBaris kedua",
            content="Isi artikel",
            status=StudyPost.Status.PUBLISHED,
        )
        detail = self.client.get(note.get_absolute_url())
        self.assertContains(detail, f"<title>{note.title} · CatetPacil</title>")
        self.assertContains(detail, "<math")
        self.assertContains(detail, "<mfrac>")
        self.assertContains(detail, "<br>")
        self.assertContains(detail, 'data-inline-latex-preview="multiline"')
        self.assertContains(detail, f'data-latex-preview-url="{preview_url}"')

        explore = self.client.get(reverse("articles:list"))
        self.assertContains(explore, "<math")

        create_page = self.client.get(reverse("articles:create"))
        self.assertContains(create_page, 'data-inline-latex-preview="line"')
        self.assertContains(create_page, 'data-inline-latex-preview="multiline"')
        self.assertContains(create_page, 'data-embed-picker-template')

    def test_pdf_workspace_embeds_other_note_sections_and_respects_permissions(self):
        pdf_note = StudyPost.objects.create(
            author=self.author,
            title="Diktat Aljabar PDF",
            post_type=StudyPost.PostType.PDF,
            status=StudyPost.Status.PUBLISHED,
        )
        NoteFile.objects.create(
            note=pdf_note,
            file="notes/diktat.pdf",
            original_name="diktat.pdf",
        )
        reference_article = StudyPost.objects.create(
            author=self.other,
            title="Rangkuman Matriks",
            post_type=StudyPost.PostType.ARTICLE,
            content=(
                "## Definisi\n\n"
                "Matriks identitas $I_n$ punya determinan $1$.\n\n"
                "## Eliminasi Gauss\n\n"
                "Operasi baris elementer <script>alert(1)</script>."
            ),
            status=StudyPost.Status.PUBLISHED,
        )
        draft_article = StudyPost.objects.create(
            author=self.other,
            title="Draf Matriks Rahasia",
            post_type=StudyPost.PostType.ARTICLE,
            content="## Rahasia\n\nIsi privat.",
            status=StudyPost.Status.DRAFT,
        )

        # Public embed search excludes current note and omits drafts.
        search_url = reverse("articles:embed_note_search")
        search_resp = self.client.get(search_url, {"q": "Matriks", "exclude": str(pdf_note.public_id)})
        self.assertEqual(search_resp.status_code, 200)
        ids = [item["public_id"] for item in search_resp.json()["results"]]
        self.assertEqual(ids, [str(reference_article.public_id)])

        # Embed content endpoint returns headings and sanitized HTML for a specific section.
        content_url = reverse("articles:embed_note_content", args=[reference_article.public_id])
        full_resp = self.client.get(content_url).json()
        self.assertEqual([h["title"] for h in full_resp["headings"]], ["Definisi", "Eliminasi Gauss"])

        section_anchor = full_resp["headings"][1]["anchor"]
        section_resp = self.client.get(content_url, {"bagian": section_anchor}).json()
        self.assertEqual(section_resp["selected_section"], section_anchor)
        self.assertIn("Operasi baris elementer", section_resp["body_html"])
        self.assertNotIn("<script>", section_resp["body_html"])
        self.assertNotIn("Matriks identitas", section_resp["body_html"])

        # Draft note cannot be embedded by unauthorized users.
        self.assertEqual(
            self.client.get(reverse("articles:embed_note_content", args=[draft_article.public_id])).status_code,
            404,
        )

        # Shareable SSR URL renders the embedded section side-by-side next to the PDF.
        ssr_page = self.client.get(
            pdf_note.get_absolute_url(),
            {"embed": str(reference_article.public_id), "bagian": section_anchor},
        )
        self.assertContains(ssr_page, "data-pdf-workspace")
        self.assertContains(ssr_page, "Operasi baris elementer")
        self.assertNotContains(ssr_page, "<script>alert(1)</script>")

        # Markdown articles also support the side-by-side toggle and embedding PDFs or other notes.
        article_default = self.client.get(reference_article.get_absolute_url())
        self.assertContains(article_default, 'data-note-workspace')
        self.assertContains(article_default, 'data-side-by-side-toggle')
        self.assertContains(article_default, 'aria-expanded="false"')

        article_with_pdf_embed = self.client.get(
            reference_article.get_absolute_url(),
            {"embed": str(pdf_note.public_id), "embed_page": "3"},
        )
        self.assertContains(article_with_pdf_embed, 'aria-expanded="true"')
        self.assertContains(article_with_pdf_embed, "note-detail-grid mt-2 is-split")
        self.assertContains(article_with_pdf_embed, "#page=3")
        self.assertContains(article_with_pdf_embed, pdf_note.title)

    def test_obsidian_style_inline_transclusion_and_picker_apis(self):
        from forums.models import Thread

        source_note = StudyPost.objects.create(
            author=self.other,
            title="Rangkuman Matriks",
            content=(
                "## Definisi\n\n"
                "Matriks identitas $I_n$ punya determinan $1$.\n\n"
                "## Eliminasi Gauss\n\n"
                "Operasi baris elementer <script>alert(1)</script>."
            ),
            status=StudyPost.Status.PUBLISHED,
        )
        pdf_note = StudyPost.objects.create(
            author=self.other,
            title="Slide Aljabar PDF",
            post_type=StudyPost.PostType.PDF,
            summary="Slide pekan 2.",
            status=StudyPost.Status.PUBLISHED,
        )
        NoteFile.objects.create(
            note=pdf_note,
            file="notes/slide-2.pdf",
            original_name="slide-2.pdf",
        )
        draft_note = StudyPost.objects.create(
            author=self.other,
            title="Catatan Rahasia",
            content="## Privat\n\nRahasia negara.",
            status=StudyPost.Status.DRAFT,
        )

        # Picker APIs expose only readable notes and return heading sections.
        search_resp = self.client.get(reverse("articles:embed_note_search"), {"q": "Matriks"})
        self.assertEqual(search_resp.status_code, 200)
        self.assertEqual(
            [item["public_id"] for item in search_resp.json()["results"]],
            [str(source_note.public_id)],
        )
        sections_resp = self.client.get(
            reverse("articles:embed_note_sections", args=[source_note.public_id])
        )
        self.assertEqual(sections_resp.status_code, 200)
        headings = sections_resp.json()["headings"]
        self.assertEqual([item["title"] for item in headings], ["Definisi", "Eliminasi Gauss"])
        self.assertEqual(
            self.client.get(
                reverse("articles:embed_note_sections", args=[draft_note.public_id])
            ).status_code,
            404,
        )

        gauss_anchor = headings[1]["anchor"]
        host_note = StudyPost.objects.create(
            author=self.author,
            title="Panduan UTS Aljabar",
            content=(
                "## Bagian utama\n\n"
                rf"!\[\[note:{source_note.public_id}#{gauss_anchor}|Matriks — Eliminasi Gauss\]\]" "\n\n"
                "![[Rangkuman Matriks#Definisi]]\n\n"
                f"![[note:{pdf_note.public_id}]]\n\n"
                f"![[note:{draft_note.public_id}]]\n\n"
                "```markdown\n"
                f"![[note:{source_note.public_id}]]\n"
                "```\n"
            ),
            status=StudyPost.Status.PUBLISHED,
        )

        detail = self.client.get(host_note.get_absolute_url())
        self.assertContains(detail, "data-note-transclusion", count=4)
        self.assertContains(detail, "Matriks — Eliminasi Gauss")
        self.assertContains(detail, "Operasi baris elementer")
        self.assertNotContains(detail, "<script>alert(1)</script>")
        self.assertContains(detail, "Matriks identitas")
        self.assertContains(detail, "<math")
        self.assertContains(detail, "slide-2.pdf")
        # Private draft embed falls back safely without leaking title or body.
        self.assertContains(detail, "Catatan yang disematkan tidak tersedia atau bersifat privat.")
        self.assertNotContains(detail, "Catatan Rahasia")
        self.assertNotContains(detail, "Rahasia negara")
        # Literal embed syntax inside a fenced code block stays literal.
        self.assertContains(detail, f"![[note:{source_note.public_id}]]")

        # Cycle protection: A embeds B and B embeds A, plus self-embed.
        note_a = StudyPost.objects.create(
            author=self.author, title="Siklus A", content="", status=StudyPost.Status.PUBLISHED,
        )
        note_b = StudyPost.objects.create(
            author=self.author,
            title="Siklus B",
            content=f"Isi B\n\n![[note:{note_a.public_id}]]",
            status=StudyPost.Status.PUBLISHED,
        )
        note_a.content = f"Isi A\n\n![[note:{note_b.public_id}]]\n\n![[note:{note_a.public_id}]]"
        note_a.save(update_fields=["content"])
        cycle_page = self.client.get(note_a.get_absolute_url())
        self.assertEqual(cycle_page.status_code, 200)
        self.assertContains(cycle_page, "Isi B")
        self.assertContains(cycle_page, "Referensi berulang tidak dapat disematkan lagi di sini.")

        # Forum threads also resolve Obsidian-style note transclusions.
        thread = Thread.objects.create(
            author=self.author,
            title="Tanya Eliminasi Gauss",
            body=f"Lihat bagian ini:\n\n![[note:{source_note.public_id}#{gauss_anchor}]]",
        )
        thread_page = self.client.get(thread.get_absolute_url())
        self.assertContains(thread_page, "data-note-transclusion")
        self.assertContains(thread_page, "Operasi baris elementer")

    def test_specific_heading_subtree_embedding_and_live_preview_api(self):
        structured_note = StudyPost.objects.create(
            author=self.other,
            title="Struktur Algoritma",
            content=(
                "## Algoritma Greedy\n\n"
                "Pengantar greedy.\n\n"
                "### Contoh Coin Change\n\n"
                "Pilih koin terbesar $c_i$ terlebih dahulu.\n\n"
                "### Analisis Kompleksitas\n\n"
                "Kompleksitas waktu $O(n \\log n)$.\n\n"
                "## Pemrograman Dinamis\n\n"
                "Submasalah tumpang tindih.\n"
            ),
            status=StudyPost.Status.PUBLISHED,
        )
        private_draft = StudyPost.objects.create(
            author=self.other,
            title="Draf Privat",
            content="## Rahasia\n\nTidak boleh bocor.",
            status=StudyPost.Status.DRAFT,
        )

        # Sections API returns integer levels for all headings.
        sections_resp = self.client.get(
            reverse("articles:embed_note_sections", args=[structured_note.public_id])
        )
        self.assertEqual(sections_resp.status_code, 200)
        headings = sections_resp.json()["headings"]
        self.assertEqual(
            [(h["level"], h["title"]) for h in headings],
            [
                (2, "Algoritma Greedy"),
                (3, "Contoh Coin Change"),
                (3, "Analisis Kompleksitas"),
                (2, "Pemrograman Dinamis"),
            ],
        )

        # Content API for H2 includes its H3 children and stops before the next H2.
        greedy_anchor = headings[0]["anchor"]
        coin_anchor = headings[1]["anchor"]
        content_url = reverse("articles:embed_note_content", args=[structured_note.public_id])

        h2_payload = self.client.get(content_url, {"bagian": greedy_anchor}).json()
        self.assertIn("Pengantar greedy.", h2_payload["body_html"])
        self.assertIn("Contoh Coin Change", h2_payload["body_html"])
        self.assertIn("Analisis Kompleksitas", h2_payload["body_html"])
        self.assertNotIn("Submasalah tumpang tindih", h2_payload["body_html"])

        # Content API for a specific H3 includes only that H3 section.
        h3_payload = self.client.get(content_url, {"bagian": coin_anchor}).json()
        self.assertIn("Pilih koin terbesar", h3_payload["body_html"])
        self.assertNotIn("Analisis Kompleksitas", h3_payload["body_html"])
        self.assertNotIn("Submasalah tumpang tindih", h3_payload["body_html"])

        # Preview API requires login.
        preview_url = reverse("articles:embed_note_preview")
        anon_resp = self.client.post(preview_url, {"source": "![[Struktur Algoritma#Contoh Coin Change]]"})
        self.assertEqual(anon_resp.status_code, 302)

        # Authenticated preview resolves specific heading by title, slug without prefix, and Milkdown-escaped token.
        self.client.force_login(self.author)
        create_page = self.client.get(reverse("articles:create"))
        self.assertContains(create_page, "data-embed-content-template")
        self.assertContains(create_page, "data-embed-preview-url")
        self.assertContains(create_page, "data-embed-picker-preview")
        self.assertNotContains(create_page, "data-embed-live-preview")

        preview_resp = self.client.post(
            preview_url,
            {
                "source": (
                    "Teks biasa.\n\n"
                    r"!\[\[Struktur Algoritma#contoh-coin-change\]\]" "\n\n"
                    f"![[note:{private_draft.public_id}]]"
                ),
            },
        )
        self.assertEqual(preview_resp.status_code, 200)
        preview_data = preview_resp.json()
        self.assertEqual(preview_data["count"], 2)
        self.assertEqual(len(preview_data["items"]), 2)
        self.assertEqual(preview_data["items"][0]["token"], "![[Struktur Algoritma#contoh-coin-change]]")
        self.assertIn("Pilih koin terbesar", preview_data["items"][0]["html"])
        self.assertIn("Pilih koin terbesar", preview_data["html"])
        self.assertNotIn("Analisis Kompleksitas", preview_data["html"])
        self.assertIn("Catatan yang disematkan tidak tersedia atau bersifat privat.", preview_data["html"])
        self.assertNotIn("Tidak boleh bocor", preview_data["html"])

        # Preview API detects self-embedding when host_id matches the embedded note.
        self_resp = self.client.post(
            preview_url,
            {
                "source": f"![[note:{structured_note.public_id}#{coin_anchor}]]",
                "host_id": str(structured_note.public_id),
            },
        )
        self.assertEqual(self_resp.status_code, 200)
        self.assertIn("Referensi berulang tidak dapat disematkan lagi di sini.", self_resp.json()["html"])

        # Plain text without embeds returns count 0 and empty HTML.
        empty_resp = self.client.post(preview_url, {"source": "## Judul biasa\n\nTanpa sematan."})
        self.assertEqual(empty_resp.status_code, 200)
        self.assertEqual(empty_resp.json(), {"count": 0, "html": "", "items": []})

    def test_course_subject_lecturer_wiring_and_model_constraints(self):
        from django.db import IntegrityError, transaction
        from .models import Course, Rating, Semester

        sem3 = Semester.objects.create(number=3)
        sda = Course.objects.create(semester=sem3, code="CSGE602040", name="Struktur Data dan Algoritma")
        elective = Course.objects.create(name="Pemrograman Fungsional")

        self.assertEqual(sda.display_name, "CSGE602040 · Struktur Data dan Algoritma")
        self.assertEqual(elective.display_name, "Pemrograman Fungsional")
        self.assertIn("CSGE602040", str(sda))

        # UniqueConstraint prevents duplicate course names without semester.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Course.objects.create(name="Pemrograman Fungsional")

        # Creating a note via upload form saves course, lecturer, and auto-fills semester from course.
        self.client.force_login(self.author)
        create_resp = self.client.post(
            reverse("articles:create"),
            {
                "action": "publish",
                "post_type": StudyPost.PostType.ARTICLE,
                "title": "Rangkuman Tree dan Heap",
                "course": sda.pk,
                "subject": "",
                "semester": "",
                "academic_year": "2026/2027",
                "lecturer": "Dr. Rahmat Hidayat",
                "summary": "Catatan lengkap binary heap.",
                "content": "## Binary Heap\n\nStruktur data pohon biner lengkap.",
                "tags_text": "UTS",
                "rights_confirmed": "on",
            },
        )
        self.assertEqual(create_resp.status_code, 302)
        created_note = StudyPost.objects.get(title="Rangkuman Tree dan Heap")
        self.assertEqual(created_note.course, sda)
        self.assertEqual(created_note.semester, "3")
        self.assertEqual(created_note.lecturer, "Dr. Rahmat Hidayat")
        self.assertEqual(created_note.course_label, "CSGE602040 · Struktur Data dan Algoritma")

        # Another note in a different course + same course for related/filter verification.
        same_course_note = StudyPost.objects.create(
            author=self.other,
            title="Latihan Graph BFS DFS",
            course=sda,
            lecturer="Dr. Siti Aminah",
            content="Isi graph.",
            status=StudyPost.Status.PUBLISHED,
        )
        other_course_note = StudyPost.objects.create(
            author=self.other,
            title="Catatan Lambda Calculus",
            course=elective,
            lecturer="Prof. Adi Wijaya",
            content="Isi lambda.",
            status=StudyPost.Status.PUBLISHED,
        )

        # Detail page displays course_label, lecturer, and prioritizes same-course related notes.
        detail_resp = self.client.get(created_note.get_absolute_url())
        self.assertContains(detail_resp, "CSGE602040 · Struktur Data dan Algoritma")
        self.assertContains(detail_resp, "Dr. Rahmat Hidayat")
        self.assertEqual(list(detail_resp.context["related"]), [same_course_note])

        # Explore filters by course, lecturer, and searches by course code & lecturer.
        by_course = self.client.get(reverse("articles:list"), {"course": str(sda.pk)})
        self.assertEqual(
            {p.pk for p in by_course.context["posts"]},
            {created_note.pk, same_course_note.pk},
        )
        self.assertIn(f"course={sda.pk}", by_course.context["query_string"])

        by_lecturer = self.client.get(reverse("articles:list"), {"lecturer": "Rahmat"})
        self.assertEqual([p.pk for p in by_lecturer.context["posts"]], [created_note.pk])

        by_code = self.client.get(reverse("articles:list"), {"q": "CSGE602040"})
        self.assertEqual(
            {p.pk for p in by_code.context["posts"]},
            {created_note.pk, same_course_note.pk},
        )

        by_other_lecturer = self.client.get(reverse("articles:list"), {"q": "Adi Wijaya"})
        self.assertEqual([p.pk for p in by_other_lecturer.context["posts"]], [other_course_note.pk])

        # Informative __str__ and DB CheckConstraint on Rating.
        rating = Rating.objects.create(note=created_note, author=self.other, value=5)
        self.assertIn("5★", str(rating))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Rating.objects.create(note=other_course_note, author=self.other, value=9)

    def test_course_topic_lecturer_search_boxes_auto_create_and_respect_privacy(self):
        from .models import Course, Lecturer, Topic

        self.client.force_login(self.author)
        create_page = self.client.get(reverse("articles:create"))
        self.assertContains(create_page, 'data-combo-picker')
        self.assertContains(create_page, reverse("articles:course_search"))
        self.assertContains(create_page, reverse("articles:topic_search"))
        self.assertContains(create_page, reverse("articles:lecturer_search"))
        self.assertContains(create_page, 'data-allow-create="1"')

        # Creating a published note with brand-new course, topic, and lecturer adds them to DB.
        resp = self.client.post(
            reverse("articles:create"),
            {
                "action": "publish",
                "post_type": StudyPost.PostType.ARTICLE,
                "title": "Rangkuman Pemrograman Web",
                "course_text": "CSGE602022 · Pemrograman Berbasis Platform",
                "subject": "Django ORM & Migrasi",
                "semester": "3",
                "academic_year": "2026/2027",
                "lecturer": "Dr. Anita Rahmawati",
                "summary": "Ringkasan PBP.",
                "content": "## ORM\n\nQuerySet dan migrasi Django.",
                "tags_text": "PBP",
                "rights_confirmed": "on",
            },
        )
        self.assertEqual(resp.status_code, 302)
        note = StudyPost.objects.select_related("course", "course__semester", "topic", "lecturer_profile").get(
            title="Rangkuman Pemrograman Web"
        )
        self.assertIsNotNone(note.course)
        self.assertEqual(note.course.code, "CSGE602022")
        self.assertEqual(note.course.name, "Pemrograman Berbasis Platform")
        self.assertEqual(note.course.semester.number, 3)
        self.assertIsNotNone(note.topic)
        self.assertEqual(note.topic.name, "Django ORM & Migrasi")
        self.assertEqual(note.subject, "Django ORM & Migrasi")
        self.assertIsNotNone(note.lecturer_profile)
        self.assertEqual(note.lecturer_profile.name, "Dr. Anita Rahmawati")
        self.assertEqual(note.lecturer, "Dr. Anita Rahmawati")

        # Re-submitting same entries with different casing reuses existing DB rows (no duplicates).
        resp2 = self.client.post(
            reverse("articles:create"),
            {
                "action": "publish",
                "post_type": StudyPost.PostType.ARTICLE,
                "title": "Latihan PBP Pekan 4",
                "course_text": "pemrograman berbasis platform",
                "subject": "django orm & migrasi",
                "semester": "",
                "academic_year": "2026/2027",
                "lecturer": "dr. anita rahmawati",
                "summary": "Latihan.",
                "content": "## Latihan\n\nContoh query.",
                "tags_text": "PBP",
                "rights_confirmed": "on",
            },
        )
        self.assertEqual(resp2.status_code, 302)
        note2 = StudyPost.objects.get(title="Latihan PBP Pekan 4")
        self.assertEqual(note2.course_id, note.course_id)
        self.assertEqual(note2.semester, "3")
        self.assertEqual(note2.topic_id, note.topic_id)
        self.assertEqual(note2.lecturer_profile_id, note.lecturer_profile_id)
        self.assertEqual(Course.objects.filter(name__iexact="Pemrograman Berbasis Platform").count(), 1)
        self.assertEqual(Topic.objects.filter(name__iexact="Django ORM & Migrasi").count(), 1)
        self.assertEqual(Lecturer.objects.filter(name__iexact="Dr. Anita Rahmawati").count(), 1)

        # Draft-only entries must NOT leak into public or upload suggestions.
        self.client.post(
            reverse("articles:create"),
            {
                "action": "draft",
                "post_type": StudyPost.PostType.ARTICLE,
                "title": "Draf Rahasia",
                "course_text": "Mata Kuliah Rahasia",
                "subject": "Topik Rahasia",
                "semester": "5",
                "academic_year": "2026/2027",
                "lecturer": "Dosen Rahasia",
                "summary": "Privat.",
                "content": "## Privat\n\nBelum terbit.",
                "tags_text": "",
                "rights_confirmed": "on",
            },
        )

        # Upload search APIs return published items & exclude draft-only items.
        self.assertEqual(
            self.client.get(reverse("articles:course_search"), {"q": "Platform"}).json()["results"],
            ["CSGE602022 · Pemrograman Berbasis Platform"],
        )
        self.assertEqual(
            self.client.get(reverse("articles:course_search"), {"q": "Rahasia"}).json()["results"],
            [],
        )
        self.assertEqual(
            self.client.get(reverse("articles:topic_search"), {"q": "Django"}).json()["results"],
            ["Django ORM & Migrasi"],
        )
        self.assertEqual(
            self.client.get(reverse("articles:topic_search"), {"q": "Rahasia"}).json()["results"],
            [],
        )
        self.assertEqual(
            self.client.get(reverse("articles:lecturer_search"), {"q": "Anita"}).json()["results"],
            ["Dr. Anita Rahmawati"],
        )
        self.assertEqual(
            self.client.get(reverse("articles:lecturer_search"), {"q": "Rahasia"}).json()["results"],
            [],
        )

        # Public search APIs & explore text filters work for anonymous visitors without leaking drafts.
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("articles:public_course_search"), {"q": "Platform"}).json()["results"],
            ["CSGE602022 · Pemrograman Berbasis Platform"],
        )
        self.assertEqual(
            self.client.get(reverse("articles:public_topic_search"), {"q": "Django"}).json()["results"],
            ["Django ORM & Migrasi"],
        )
        self.assertEqual(
            self.client.get(reverse("articles:public_lecturer_search"), {"q": "Anita"}).json()["results"],
            ["Dr. Anita Rahmawati"],
        )
        self.assertEqual(
            self.client.get(reverse("articles:public_course_search"), {"q": "Rahasia"}).json()["results"],
            [],
        )

        explore_by_text = self.client.get(
            reverse("articles:list"),
            {"course": "CSGE602022 · Pemrograman Berbasis Platform", "topic": "Django ORM"},
        )
        self.assertContains(explore_by_text, reverse("articles:public_course_search"))
        self.assertContains(explore_by_text, reverse("articles:public_topic_search"))
        self.assertContains(explore_by_text, reverse("articles:public_lecturer_search"))
        self.assertEqual({p.pk for p in explore_by_text.context["posts"]}, {note.pk, note2.pk})
