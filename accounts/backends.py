from typing import Optional

from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, get_user_model
from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django_cas_ng.backends import CASBackend
from django_cas_ng.signals import cas_user_authenticated
from django_cas_ng.utils import get_cas_client

from .models import CASIdentity

CAS_BACKEND_PATH = "accounts.backends.CatetPacilCASBackend"
CAS_BACKEND_PATHS = frozenset({CAS_BACKEND_PATH, "django_cas_ng.backends.CASBackend"})


def is_cas_session(session) -> bool:
    return session.get(BACKEND_SESSION_KEY) in CAS_BACKEND_PATHS


def _allocate_sso_username(user_model, subject: str) -> str:
    """Return an unused username for a new SSO user without colliding with local accounts."""
    username_field = user_model.USERNAME_FIELD
    max_length = user_model._meta.get_field(username_field).max_length or 150
    base = subject[:max_length]
    lookup = f"{username_field}__iexact"

    if not user_model._default_manager.filter(**{lookup: base}).exists():
        return base

    suffix_index = 1
    while True:
        suffix = "-sso" if suffix_index == 1 else f"-sso-{suffix_index}"
        candidate = f"{subject[: max_length - len(suffix)]}{suffix}"
        if not user_model._default_manager.filter(**{lookup: candidate}).exists():
            return candidate
        suffix_index += 1


class CatetPacilCASBackend(CASBackend):
    """CAS v2 backend that isolates SSO accounts via CASIdentity without username collisions."""

    def configure_user(self, user):
        user.set_unusable_password()
        return user

    def _get_or_create_cas_user(self, subject: str):
        identity = (
            CASIdentity.objects.select_related("user")
            .filter(subject=subject)
            .first()
        )
        if identity is not None:
            return identity.user, False

        if not settings.CAS_CREATE_USER:
            return None, False

        user_model = get_user_model()
        username_field = user_model.USERNAME_FIELD
        try:
            with transaction.atomic():
                existing = (
                    CASIdentity.objects.select_related("user")
                    .filter(subject=subject)
                    .first()
                )
                if existing is not None:
                    return existing.user, False

                username = _allocate_sso_username(user_model, subject)
                user = user_model(**{username_field: username})
                user = self.configure_user(user)
                user.save()
                CASIdentity.objects.create(subject=subject, user=user)
                return user, True
        except IntegrityError:
            identity = (
                CASIdentity.objects.select_related("user")
                .filter(subject=subject)
                .first()
            )
            if identity is not None:
                return identity.user, False
            raise

    def authenticate(
        self,
        request: HttpRequest,
        ticket: str,
        service: str,
    ) -> Optional[object]:
        client = get_cas_client(service_url=service, request=request)
        username, attributes, pgtiou = client.verify_ticket(ticket)
        if attributes and request:
            request.session["attributes"] = attributes

        if (
            settings.CAS_USERNAME_ATTRIBUTE != "cas:user"
            and settings.CAS_VERSION != "CAS_2_SAML_1_0"
        ):
            if attributes:
                username = attributes.get(settings.CAS_USERNAME_ATTRIBUTE)
            else:
                return None

        if not username:
            return None

        username = self.clean_username(username)

        if attributes:
            if self.bad_attributes_reject(request, username, attributes):
                return None
            for cas_attr_name, req_attr_name in settings.CAS_RENAME_ATTRIBUTES.items():
                if cas_attr_name in attributes and cas_attr_name != req_attr_name:
                    attributes[req_attr_name] = attributes[cas_attr_name]
                    attributes.pop(cas_attr_name)

        user, created = self._get_or_create_cas_user(username)
        if not self.user_can_authenticate(user):
            return None

        if pgtiou and settings.CAS_PROXY_CALLBACK and request:
            request.session["pgtiou"] = pgtiou

        cas_user_authenticated.send(
            sender=self,
            user=user,
            created=created,
            username=username,
            attributes=attributes,
            pgtiou=pgtiou,
            ticket=ticket,
            service=service,
            request=request,
        )
        return user
