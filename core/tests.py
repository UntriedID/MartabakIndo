from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase, override_settings
from django.urls import resolve, reverse



class HomePageTests(TestCase):
    def test_homepage_uses_core_and_preserves_original_url_name(self):
        url = reverse("core:home")
        self.assertEqual(url, reverse("articles:home"))
        self.assertEqual(resolve(url).view_name, "core:home")
        response = self.client.get(url)
        self.assertTemplateUsed(response, "core/home.html")
        self.assertTemplateUsed(response, "core/base.html")
        self.assertContains(response, "Belum ada catatan yang dibagikan")
        self.assertContains(response, "Belum ada diskusi di forum")
        self.assertContains(response, 'data-home-search')
        self.assertContains(response, f'data-search-api="{reverse("core:search_preview")}"')
        self.assertContains(response, 'rel="icon"')
        self.assertContains(response, "articles/images/favicon.png")

        favicon_response = self.client.get(reverse("core:favicon"))
        self.assertEqual(favicon_response.status_code, 302)
        self.assertTrue(favicon_response["Location"].endswith("articles/images/favicon.png"))

    def test_homepage_displays_latest_public_forum_threads(self):
        from articles.models import StudyPost
        from forums.models import Thread

        author = get_user_model().objects.create_user(username="penulis-beranda")
        public_thread = Thread.objects.create(
            author=author,
            title="Diskusi Kalkulus Pekan 3",
            body="Ada yang punya rangkuman integral lipat?",
        )
        draft_note = StudyPost.objects.create(
            author=author,
            title="Draf Rahasia",
            status=StudyPost.Status.DRAFT,
        )
        private_thread = Thread.objects.create(
            author=author,
            note=draft_note,
            title="Diskusi Draf Pribadi",
            body="Tidak boleh tampil ke pengunjung",
            heading_anchor="bagian-1",
            heading_title="Bagian 1",
        )
        bounty_thread = Thread.objects.create(
            author=author,
            title="Bounty Catatan SDA",
            body="Minta catatan",
            is_bounty=True,
        )

        response = self.client.get(reverse("core:home"))
        self.assertContains(response, "Forum terbaru")
        self.assertContains(response, public_thread.title)
        self.assertContains(response, public_thread.get_absolute_url())
        self.assertNotContains(response, private_thread.title)
        self.assertNotContains(response, bounty_thread.title)


class GlobalSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from articles.models import StudyPost, Tag
        from forums.models import Thread

        cls.owner = get_user_model().objects.create_user(username="penulis-pencarian")
        cls.article = StudyPost.objects.create(
            author=cls.owner, title="Aljabar linear", status=StudyPost.Status.PUBLISHED,
        )
        cls.pdf = StudyPost.objects.create(
            author=cls.owner, title="Latihan matriks", post_type=StudyPost.PostType.PDF, status=StudyPost.Status.PUBLISHED,
        )
        cls.pdf.tags.add(
            Tag.objects.create(name="Aljabar", slug="aljabar"),
            Tag.objects.create(name="Aljabar dasar", slug="aljabar-dasar"),
        )
        cls.thread = Thread.objects.create(author=cls.owner, title="Diskusi aljabar", body="Contoh soal")
        cls.bounty = Thread.objects.create(
            author=cls.owner, title="Bounty latihan", body="Butuh catatan aljabar", is_bounty=True,
        )
        cls.inline_thread = Thread.objects.create(
            author=cls.owner, note=cls.article, title="Pertanyaan matriks", body="Contoh perhitungan",
            heading_anchor="bagian-aljabar", heading_title="Aljabar",
        )
        hidden = StudyPost.objects.create(author=cls.owner, title="Aljabar tersembunyi", status=StudyPost.Status.HIDDEN)
        cls.draft = StudyPost.objects.create(author=cls.owner, title="Aljabar draf")
        cls.hidden_thread = Thread.objects.create(
            author=cls.owner, note=hidden, title="Diskusi aljabar privat", body="Pribadi",
            heading_anchor="bagian-aljabar", heading_title="Aljabar",
        )

    def test_global_search_groups_public_matches_without_duplicates(self):
        url = reverse("core:search")
        self.assertContains(self.client.get(reverse("core:home")), f'action="{url}"')
        response = self.client.get(url, {"q": "  ALJABAR  "})
        results = {group["scope"]: group["results"] for group in response.context["groups"]}
        self.assertEqual(results["notes"], [self.article, self.pdf])
        self.assertCountEqual(results["forum"], [self.thread, self.bounty, self.inline_thread])
        self.assertContains(response, self.inline_thread.get_absolute_url())
        self.client.force_login(self.owner)
        response = self.client.get(url, {"q": "aljabar"})
        self.assertNotContains(response, self.draft.title)
        self.assertNotContains(response, self.hidden_thread.title)
        self.assertNotContains(response, "Aljabar tersembunyi")

    def test_search_category_and_pagination_keep_the_query(self):
        from forums.models import Thread

        Thread.objects.bulk_create([
            Thread(author=self.owner, title=f"Aljabar {index}", body="Latihan")
            for index in range(13)
        ])
        url = reverse("core:search")
        response = self.client.get(url, {"q": "aljabar", "scope": "forum"})
        self.assertContains(response, "?q=aljabar&amp;scope=forum&amp;page=2")
        self.assertEqual(len(response.context["groups"][0]["results"]), 12)
        self.assertEqual(response.context["groups"][0]["scope"], "forum")
        second_page = self.client.get(url, {"q": "aljabar", "scope": "forum", "page": 2})
        self.assertEqual(second_page.context["page_obj"].number, 2)
        self.assertContains(self.client.get(url, {"q": "tidak ditemukan"}), "Tidak ada hasil")
        self.assertContains(self.client.get(url), 'id="global-query"')

    def test_search_preview_handles_typos_and_omits_private_content(self):
        from articles.models import StudyPost
        from forums.models import Thread

        hidden = StudyPost.objects.create(author=self.owner, title="Alajbar privat", status=StudyPost.Status.HIDDEN)
        related = Thread.objects.create(
            author=self.owner, note=hidden, title="Alajbar percakapan privat",
            heading_anchor="bagian-aljabar", heading_title="Alajbar",
        )
        self.client.force_login(self.owner)
        url = reverse("core:search_preview")
        response = self.client.get(url, {"q": "alajbar"})
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.json()["results"], [
            {"title": self.article.title, "url": self.article.get_absolute_url(), "kind": "Artikel"},
            {"title": self.thread.title, "url": self.thread.get_absolute_url(), "kind": "Forum"},
        ])
        self.assertNotContains(response, related.title)
        self.assertEqual(self.client.get(url, {"q": "a"}).json(), {"results": []})
        self.assertEqual(self.client.post(url).status_code, 405)
        full = self.client.get(reverse("core:search"), {"q": "alajbar", "scope": "notes"})
        self.assertContains(full, self.article.get_absolute_url())

    def test_search_preview_keeps_exact_content_matches_ahead_of_fuzzy_titles(self):
        response = self.client.get(reverse("core:search_preview"), {"q": "aljabar"})
        self.assertEqual(response.json()["results"][0]["title"], self.article.title)
        self.assertIn({
            "title": self.pdf.title, "url": self.pdf.get_absolute_url(), "kind": "PDF",
        }, response.json()["results"])
        self.assertIn({
            "title": self.bounty.title, "url": self.bounty.get_absolute_url(), "kind": "Bounty",
        }, response.json()["results"])


class ErrorPageTests(TestCase):
    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_404_template_renders_for_unknown_route(self):
        response = self.client.get("/halaman-yang-tidak-ada/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Halaman tidak ditemukan", status_code=404)

    def test_400_403_and_500_templates_render_cleanly(self):
        request = RequestFactory().get("/")
        rendered_400 = render_to_string("400.html", {}, request=request)
        self.assertIn("Permintaan tidak dapat diproses", rendered_400)

        rendered_403 = render_to_string("403.html", {}, request=request)
        self.assertIn("Akses ditolak", rendered_403)

        rendered_500 = render_to_string("500.html", {})
        self.assertIn("Terjadi kesalahan pada server", rendered_500)


class AdminUnfoldTests(TestCase):
    def test_unfold_admin_pages_render_for_superuser(self):
        superuser = get_user_model().objects.create_superuser(
            username="admin-unfold",
            email="admin@example.com",
            password="Admin-Password-123!",
        )
        self.client.force_login(superuser)
        for path in (
            "/admin/",
            "/admin/auth/user/",
            "/admin/accounts/casidentity/",
            "/admin/articles/studypost/",
            "/admin/articles/studypost/add/",
            "/admin/articles/editsuggestion/",
            "/admin/articles/report/",
            "/admin/forums/thread/",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
        self.assertContains(self.client.get("/admin/"), "CatetPacil")
