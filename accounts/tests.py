from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlparse

from django.contrib.auth import SESSION_KEY, get_backends, get_user_model
from django.test import TestCase, override_settings
from django.urls import resolve, reverse
from django_cas_ng.backends import CASBackend
from django_cas_ng.views import LoginView as CASLoginView
from django_cas_ng.views import LogoutView as CASLogoutView

from .models import CASIdentity


class AuthenticationTests(TestCase):
    def test_cas_routes_use_package_views(self):
        self.assertTrue(any(type(backend) is CASBackend for backend in get_backends()))
        self.assertIs(resolve(reverse("cas_ng_login")).func.view_class, CASLoginView)
        self.assertIs(resolve(reverse("cas_ng_logout")).func.view_class, CASLogoutView)
        response = self.client.post(reverse("cas_ng_login"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(urlparse(response.url).path, "/cas/login")

    def test_local_signup_login_and_logout(self):
        username = "mahasiswa"
        password = "Local-Test-Password-123"
        self.assertContains(
            self.client.get(reverse("account_login")),
            f'href="{reverse("cas_ng_login")}"',
        )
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

    @override_settings(CAS_STORE_NEXT=False)
    @patch("cas.CASClientV2.get_verification_response", autospec=True)
    def test_verified_cas_identity_stays_separate(self, validation_request):
        from django_cas_ng.models import SessionTicket

        user = get_user_model().objects.create_user(
            username="same", email="same@example.org", password="Local-Password-123",
        )
        validation_request.return_value = (
            '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">'
            "<cas:authenticationSuccess><cas:user>same</cas:user>"
            "<cas:attributes><cas:email>same@example.org</cas:email>"
            "<cas:is_staff>True</cas:is_staff></cas:attributes>"
            "</cas:authenticationSuccess></cas:serviceResponse>"
        ).encode()
        endpoint = reverse("cas_ng_login")
        rejected = self.client.get(endpoint, {"ticket": "unmapped"})
        self.assertEqual(rejected.status_code, 403)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(CASIdentity.objects.exists())
        validation_request.reset_mock()

        cas_user = get_user_model().objects.create_user(username="separate-sso-user")
        CASIdentity.objects.create(subject="same", user=cas_user)

        home = reverse("core:home")
        start = self.client.get(endpoint, {"next": reverse("articles:dashboard")})
        service = parse_qs(urlparse(start.url).query)["service"][0]
        self.assertEqual(service, f"http://testserver{endpoint}?{urlencode({'next': home})}")
        self.assertRedirects(
            self.client.get(endpoint, {"ticket": "test", "next": "//example.org"}), home,
        )
        self.assertNotEqual(cas_user.pk, user.pk)
        self.assertFalse(cas_user.has_usable_password())
        self.assertFalse(cas_user.is_staff)
        self.assertEqual(self.client.session[SESSION_KEY], str(cas_user.pk))
        validation_request.assert_called_once()
        cas_client, _ = validation_request.call_args.args
        self.assertEqual(cas_client.service_url, service)
        self.assertTrue(cas_client.verify_ssl_certificate)
        self.assertEqual(urlparse(self.client.post(reverse("account_logout")).url).hostname, "sso.ui.ac.id")
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(SessionTicket.objects.exists())

        cas_user.username = "renamed-sso"
        cas_user.save(update_fields=["username"])
        self.client.get(endpoint)
        self.client.get(endpoint, {"ticket": "another"})
        self.assertEqual(self.client.session[SESSION_KEY], str(cas_user.pk))
        self.assertEqual(CASIdentity.objects.count(), 1)

        response = self.client.get(reverse("cas_ng_logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(urlparse(response.url).path, "/cas/logout")
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(SessionTicket.objects.exists())

    @override_settings(CAS_STORE_NEXT=True)
    def test_cas_can_send_a_fixed_callback_instead(self):
        endpoint = reverse("cas_ng_login")
        start = self.client.get(endpoint, {"next": reverse("articles:dashboard")})
        service = parse_qs(urlparse(start.url).query)["service"][0]
        self.assertEqual(service, f"http://testserver{endpoint}")

    @patch("cas.CASClientV2.get_verification_response")
    def test_cas_failures_do_not_create_a_session(self, validation_request):
        endpoint = reverse("cas_ng_login")

        for code in ("INVALID_TICKET", "INVALID_SERVICE", "UNAUTHORIZED_SERVICE"):
            with self.subTest(code=code):
                self.client.get(endpoint)
                validation_request.return_value = (
                    '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">'
                    f'<cas:authenticationFailure code="{code}">detail penyedia</cas:authenticationFailure>'
                    "</cas:serviceResponse>"
                ).encode()
                response = self.client.get(endpoint, {"ticket": "invalid"})
                self.assertNotContains(response, "detail penyedia", status_code=403)

        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(CASIdentity.objects.exists())
