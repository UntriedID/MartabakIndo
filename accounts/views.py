from django.contrib import messages
from django.contrib.auth import BACKEND_SESSION_KEY, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_cas_ng.views import LogoutView as CASLogoutView

from .forms import (
    CatetPacilAuthenticationForm,
    CatetPacilPasswordChangeForm,
    CatetPacilProfileForm,
    CatetPacilUserCreationForm,
)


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


@login_required
def profile(request):
    if request.method == "POST":
        form = CatetPacilProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil berhasil diperbarui.")
            return redirect("account_profile")
    else:
        form = CatetPacilProfileForm(instance=request.user)

    return render(
        request,
        "accounts/profile.html",
        {
            "form": form,
            "can_change_password": request.user.has_usable_password(),
            "is_sso_session": request.session.get(BACKEND_SESSION_KEY)
            == "django_cas_ng.backends.CASBackend",
        },
    )


class AccountPasswordChangeView(LoginRequiredMixin, PasswordChangeView):
    form_class = CatetPacilPasswordChangeForm
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("account_profile")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.has_usable_password():
            messages.info(
                request,
                "Akun SSO UI dikelola melalui SSO UI dan tidak memiliki kata sandi lokal.",
            )
            return redirect("account_profile")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, "Kata sandi berhasil diperbarui.")
        return super().form_valid(form)
