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


class ErrorPageTests(TestCase):
    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_404_template_renders_for_unknown_route(self):
        response = self.client.get("/halaman-yang-tidak-ada/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Halaman tidak ditemukan", status_code=404)

    def test_403_and_500_templates_render_cleanly(self):
        request = RequestFactory().get("/")
        rendered_403 = render_to_string("403.html", {}, request=request)
        self.assertIn("Akses ditolak", rendered_403)

        rendered_500 = render_to_string("500.html", {})
        self.assertIn("Terjadi kesalahan pada server", rendered_500)
