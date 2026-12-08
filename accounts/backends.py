from uuid import uuid4
from xml.etree.ElementTree import ParseError

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django_cas_ng.signals import cas_user_authenticated
from django_cas_ng.utils import get_cas_client
from requests import Session
from requests.exceptions import RequestException

from .models import CASIdentity


class CASTransport(Session):
    def request(self, method, url, **kwargs):
        kwargs.setdefault("timeout", (3, 8))
        response = super().request(method, url, **kwargs)
        response.raise_for_status()
        return response


def create_cas_user():
    # Keep the provider identifier private. The public username is app-generated.
    return get_user_model().objects.create_user(username=f"sso-{uuid4().hex}")


class UICASBackend(ModelBackend):
    """Resolve verified CAS subjects without looking up local credentials."""

    def authenticate(self, request, ticket, service):
        client = get_cas_client(service_url=service, request=request)
        with client.session:
            try:
                subject, attributes, pgtiou = client.verify_ticket(ticket)
            except (ParseError, AttributeError, IndexError, ValueError) as exc:
                # Provider error pages and malformed responses cannot establish identity.
                raise RequestException("Invalid CAS response.") from exc
        if not isinstance(subject, str) or not subject or len(subject) > 255:
            return None

        identity, created = CASIdentity.objects.select_related("user").get_or_create(
            subject=subject,
            defaults={"user": create_cas_user},
        )
        user = identity.user
        if not self.user_can_authenticate(user):
            return None

        cas_user_authenticated.send(
            sender=self,
            user=user,
            created=created,
            username=subject,
            attributes=attributes,
            pgtiou=pgtiou,
            ticket=ticket,
            service=service,
            request=request,
        )
        return user
