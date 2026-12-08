from django.contrib import messages
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, resolve_url
from django.utils.http import url_has_allowed_host_and_scheme
from django_cas_ng.views import LoginView as CASLoginView
from requests.exceptions import RequestException


class UICASLoginView(CASLoginView):
    def get(self, request, *args, **kwargs):
        query = request.GET.copy()
        next_url = query.pop("next", [""])[-1]
        if query.get("ticket"):
            # A returning ticket must belong to a browser that started login.
            if not request.session.get("CASNEXT"):
                return HttpResponseBadRequest("Mulai masuk SSO dari halaman masuk CatetPacil.")
        elif url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            query["next"] = next_url
        request.GET = query

        try:
            return super().get(request, *args, **kwargs)
        except RequestException:
            messages.error(
                request,
                "Login SSO UI gagal. Periksa apakah alamat callback sudah terdaftar, "
                "atau masuk dengan akun CatetPacil.",
            )
            return redirect("account_login")

    def post(self, request, *args, **kwargs):
        # The provider may post a single logout notification to this callback.
        request.POST = request.POST.copy()
        request.POST["next"] = resolve_url("articles:home")
        return super().post(request, *args, **kwargs)
