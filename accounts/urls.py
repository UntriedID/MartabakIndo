from django.urls import path

from .views import (
    AccountLoginView,
    AccountPasswordChangeView,
    logout_user,
    profile,
    signup,
)

urlpatterns = [
    path("masuk/", AccountLoginView.as_view(), name="account_login"),
    path("daftar/", signup, name="account_signup"),
    path("keluar/", logout_user, name="account_logout"),
    path("profil/", profile, name="account_profile"),
    path("kata-sandi/", AccountPasswordChangeView.as_view(), name="account_password_change"),
]
