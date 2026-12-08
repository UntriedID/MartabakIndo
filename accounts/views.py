from django.conf import settings
from django.contrib import messages
from django.contrib.auth import BACKEND_SESSION_KEY, login, logout
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .forms import CatetPacilAuthenticationForm, CatetPacilUserCreationForm


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = CatetPacilAuthenticationForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cas_enabled"] = settings.CAS_ENABLED
        return context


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

    return render(
        request,
        "accounts/signup.html",
        {"form": form, "cas_enabled": settings.CAS_ENABLED},
    )


@require_POST
def logout_user(request):
    if settings.CAS_ENABLED and request.session.get(BACKEND_SESSION_KEY) == "accounts.backends.UICASBackend":
        from django_cas_ng.views import LogoutView as CASLogoutView

        return CASLogoutView.as_view()(request)

    logout(request)
    messages.success(request, "Kamu sudah keluar dari CatetPacil.")
    return redirect("articles:home")
