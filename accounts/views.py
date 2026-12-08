from django.contrib import messages
from django.contrib.auth import BACKEND_SESSION_KEY, login, logout
from django.contrib.auth.views import LoginView
from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render, resolve_url
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_cas_ng.views import LoginView as CASLoginView
from django_cas_ng.views import LogoutView as CASLogoutView
from requests.exceptions import RequestException

from .forms import CatetPacilAuthenticationForm, CatetPacilUserCreationForm


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = CatetPacilAuthenticationForm
    redirect_authenticated_user = True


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
            messages.error(request, "SSO UI sedang tidak dapat dihubungi. Coba lagi atau masuk secara mandiri.")
            return redirect("account_login")

    def post(self, request, *args, **kwargs):
        # The provider may post a single logout notification to this callback.
        request.POST = request.POST.copy()
        request.POST["next"] = resolve_url("articles:home")
        return super().post(request, *args, **kwargs)


def signup(request):
    if request.user.is_authenticated:
        return redirect("articles:home")

    if request.method == "POST":
        form = CatetPacilUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, "Akun CatetPacil berhasil dibuat.")
            next_url = request.POST.get("next", "")
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("articles:home")

    else:
        form = CatetPacilUserCreationForm()

    return render(request, "accounts/signup.html", {"form": form})


@require_POST
def logout_user(request):
    if request.session.get(BACKEND_SESSION_KEY) == "accounts.backends.UICASBackend":
        return CASLogoutView.as_view()(request)

    logout(request)
    messages.success(request, "Kamu sudah keluar dari CatetPacil.")
    return redirect("articles:home")
