from unittest import skipUnless
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
from xml.etree.ElementTree import ParseError

from django.conf import settings
from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import TestCase
from django.urls import reverse
from requests.exceptions import SSLError

from .models import CASIdentity


class AuthenticationTests(TestCase):
    def test_local_signup_login_and_logout(self):
        username = "mahasiswa"
        password = "Local-Test-Password-123"
        response = self.client.post(reverse("account_signup"), {
            "username": username, "password1": password, "password2": password,
        })
        self.assertRedirects(response, reverse("articles:home"))
        logout = reverse("account_logout")
        self.assertEqual(self.client.get(logout).status_code, 405)
        self.client.post(logout)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertRedirects(self.client.post(reverse("account_login"), {
            "username": username, "password": password, "next": "//example.org",
        }), reverse("articles:home"))

    @skipUnless(settings.CAS_ENABLED, "CAS is disabled")
    @patch("accounts.backends.get_cas_client")
    def test_verified_cas_identity_stays_separate(self, cas_client):
        from django_cas_ng.models import SessionTicket

        user = get_user_model().objects.create_user(
            username="same", email="same@example.org", password="Local-Password-123",
        )
        cas_client.return_value.verify_ticket.return_value = (
            "same", {"email": "same@example.org", "is_staff": True}, None,
        )
        endpoint = reverse("cas_ng_login")
        dashboard = reverse("articles:dashboard")
        start = self.client.get(endpoint, {"next": dashboard})
        service = parse_qs(urlparse(start.url).query)["service"][0]
        self.assertEqual(service, f"http://testserver{endpoint}")
        self.assertRedirects(self.client.get(endpoint, {"ticket": "test"}), dashboard)
        cas_user = CASIdentity.objects.get(subject="same").user
        self.assertNotEqual(cas_user.pk, user.pk)
        self.assertFalse(cas_user.has_usable_password())
        self.assertFalse(cas_user.is_staff)
        self.assertEqual(self.client.session[SESSION_KEY], str(cas_user.pk))
        cas_client.assert_called_once()
        self.assertEqual(cas_client.call_args.kwargs["service_url"], service)
        self.assertEqual(self.client.get(reverse("cas_ng_logout")).status_code, 405)
        self.assertEqual(urlparse(self.client.post(reverse("account_logout")).url).hostname, "sso.ui.ac.id")
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(SessionTicket.objects.exists())

        self.client.get(endpoint)
        self.client.get(endpoint, {"ticket": "another"})
        self.assertEqual(self.client.session[SESSION_KEY], str(cas_user.pk))
        self.assertEqual(CASIdentity.objects.count(), 1)

    @skipUnless(settings.CAS_ENABLED, "CAS is disabled")
    @patch("accounts.backends.get_cas_client")
    def test_cas_failures_do_not_create_a_session(self, cas_client):
        endpoint = reverse("cas_ng_login")
        self.assertEqual(self.client.get(endpoint, {"ticket": "unexpected"}).status_code, 400)
        cas_client.assert_not_called()
        self.client.get(endpoint)
        cas_client.return_value.verify_ticket.return_value = (None, {}, None)
        self.assertEqual(self.client.get(endpoint, {"ticket": "invalid"}).status_code, 403)
        self.client.get(endpoint)
        cas_client.return_value.verify_ticket.side_effect = SSLError()
        self.assertRedirects(self.client.get(endpoint, {"ticket": "offline"}), reverse("account_login"))
        self.client.get(endpoint)
        cas_client.return_value.verify_ticket.side_effect = ParseError()
        self.assertRedirects(self.client.get(endpoint, {"ticket": "malformed"}), reverse("account_login"))
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(CASIdentity.objects.exists())
