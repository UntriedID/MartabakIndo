from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import CASIdentity


class AuthenticationTests(TestCase):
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

    @patch("cas.CASClientV2.get_verification_response")
    def test_cas_login_does_not_collide_with_existing_local_username(self, validation_request):
        user_model = get_user_model()
        local_user = user_model.objects.create_user(
            username="budi.ui",
            email="budi@ui.ac.id",
            password="Local-Password-123!",
        )
        validation_request.return_value = (
            '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">'
            "<cas:authenticationSuccess>"
            "<cas:user>budi.ui</cas:user>"
            "</cas:authenticationSuccess>"
            "</cas:serviceResponse>"
        ).encode()

        endpoint = reverse("cas_ng_login")
        response = self.client.get(endpoint, {"ticket": "ST-valid-1"})
        self.assertRedirects(response, reverse("core:home"))

        identity = CASIdentity.objects.select_related("user").get(subject="budi.ui")
        sso_user = identity.user
        self.assertNotEqual(sso_user.pk, local_user.pk)
        self.assertEqual(sso_user.username, "budi.ui-sso")
        self.assertFalse(sso_user.has_usable_password())
        self.assertFalse(sso_user.is_staff)
        self.assertFalse(sso_user.is_superuser)
        self.assertEqual(str(sso_user.pk), self.client.session[SESSION_KEY])

        profile_page = self.client.get(reverse("account_profile"))
        self.assertContains(profile_page, "SSO UI")
        self.assertNotContains(profile_page, reverse("account_password_change"))

        # Subsequent SSO login reuses the same CASIdentity without creating another user.
        self.client.session.flush()
        response_again = self.client.get(endpoint, {"ticket": "ST-valid-2"})
        self.assertRedirects(response_again, reverse("core:home"))
        self.assertEqual(user_model.objects.count(), 2)
        self.assertEqual(str(sso_user.pk), self.client.session[SESSION_KEY])

        # The local user remains independent and still authenticates with their local password.
        local_client = self.client_class()
        local_login = local_client.post(
            reverse("account_login"),
            {"username": "budi.ui", "password": "Local-Password-123!"},
        )
        self.assertRedirects(local_login, reverse("core:home"))
        self.assertEqual(str(local_user.pk), local_client.session[SESSION_KEY])

    @patch("cas.CASClientV2.get_verification_response")
    def test_cas_login_allocates_exact_username_when_unoccupied(self, validation_request):
        validation_request.return_value = (
            '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">'
            "<cas:authenticationSuccess>"
            "<cas:user>siti.ui</cas:user>"
            "</cas:authenticationSuccess>"
            "</cas:serviceResponse>"
        ).encode()

        response = self.client.get(reverse("cas_ng_login"), {"ticket": "ST-valid-siti"})
        self.assertRedirects(response, reverse("core:home"))

        identity = CASIdentity.objects.select_related("user").get(subject="siti.ui")
        self.assertEqual(identity.user.username, "siti.ui")
        self.assertFalse(identity.user.has_usable_password())

    @patch("cas.CASClientV2.get_verification_response")
    def test_cas_login_uses_pre_mapped_identity_even_with_colliding_local_user(self, validation_request):
        user_model = get_user_model()
        local_user = user_model.objects.create_user(
            username="andi.ui",
            password="Local-Password-123!",
        )
        mapped_user = user_model.objects.create_user(username="mapped-andi-sso")
        mapped_user.set_unusable_password()
        mapped_user.save()
        CASIdentity.objects.create(subject="andi.ui", user=mapped_user)

        validation_request.return_value = (
            '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">'
            "<cas:authenticationSuccess>"
            "<cas:user>andi.ui</cas:user>"
            "</cas:authenticationSuccess>"
            "</cas:serviceResponse>"
        ).encode()

        response = self.client.get(reverse("cas_ng_login"), {"ticket": "ST-valid-andi"})
        self.assertRedirects(response, reverse("core:home"))
        self.assertEqual(str(mapped_user.pk), self.client.session[SESSION_KEY])
        self.assertNotEqual(str(local_user.pk), self.client.session[SESSION_KEY])

    @override_settings(CAS_CREATE_USER=False)
    @patch("cas.CASClientV2.get_verification_response")
    def test_cas_create_user_false_rejects_unmapped_even_when_local_username_exists(self, validation_request):
        get_user_model().objects.create_user(
            username="belum.dipetakan",
            password="Local-Password-123!",
        )
        validation_request.return_value = (
            '<cas:serviceResponse xmlns:cas="http://www.yale.edu/tp/cas">'
            "<cas:authenticationSuccess>"
            "<cas:user>belum.dipetakan</cas:user>"
            "</cas:authenticationSuccess>"
            "</cas:serviceResponse>"
        ).encode()

        response = self.client.get(reverse("cas_ng_login"), {"ticket": "ST-unmapped"})
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertFalse(CASIdentity.objects.exists())


class ProfileAndPasswordTests(TestCase):
    def test_profile_requires_login_and_updates_user_fields(self):
        profile_url = reverse("account_profile")
        self.assertEqual(self.client.get(profile_url).status_code, 302)

        user = get_user_model().objects.create_user(
            username="pembelajar",
            password="Initial-Password-123",
        )
        self.client.force_login(user)
        response = self.client.get(profile_url)
        self.assertContains(response, user.username)
        self.assertContains(response, reverse("account_password_change"))

        updated = self.client.post(
            profile_url,
            {
                "first_name": "Budi",
                "last_name": "Santoso",
                "email": "budi@example.com",
            },
        )
        self.assertRedirects(updated, profile_url)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Budi")
        self.assertEqual(user.last_name, "Santoso")
        self.assertEqual(user.email, "budi@example.com")

    def test_local_user_can_change_password_and_stays_signed_in(self):
        old_password = "Old-Password-123"
        new_password = "New-Password-456!"
        user = get_user_model().objects.create_user(
            username="lokal",
            password=old_password,
        )
        self.client.force_login(user)

        change_url = reverse("account_password_change")
        response = self.client.post(
            change_url,
            {
                "old_password": old_password,
                "new_password1": new_password,
                "new_password2": new_password,
            },
        )
        self.assertRedirects(response, reverse("account_profile"))
        user.refresh_from_db()
        self.assertTrue(user.check_password(new_password))
        self.assertIn(SESSION_KEY, self.client.session)

    def test_unusable_password_user_is_redirected_from_password_change(self):
        sso_user = get_user_model().objects.create_user(username="sso-only")
        sso_user.set_unusable_password()
        sso_user.save()
        self.client.force_login(sso_user)

        profile_page = self.client.get(reverse("account_profile"))
        self.assertNotContains(profile_page, reverse("account_password_change"))
        response = self.client.get(reverse("account_password_change"))
        self.assertRedirects(response, reverse("account_profile"))
