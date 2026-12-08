from django.contrib import messages
from django.contrib.auth import BACKEND_SESSION_KEY, login, logout
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_cas_ng.views import LogoutView as CASLogoutView

from .forms import CatetPacilAuthenticationForm, CatetPacilUserCreationForm


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = CatetPacilAuthenticationForm
    redirect_authenticated_user = True


def signup(request):
    if request.user.is_authenticated:
        return redirect("core:home")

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
            return redirect("core:home")

    else:
        form = CatetPacilUserCreationForm()

    return render(request, "accounts/signup.html", {"form": form})


@require_POST
def logout_user(request):
    if request.session.get(BACKEND_SESSION_KEY) == "django_cas_ng.backends.CASBackend":
        return CASLogoutView.as_view()(request)

    logout(request)
    messages.success(request, "Kamu sudah keluar dari CatetPacil.")
    return redirect("core:home")
