from django.test import TestCase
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
