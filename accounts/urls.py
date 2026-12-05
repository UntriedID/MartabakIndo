from django.urls import path

from .views import AccountLoginView, logout_user, signup

urlpatterns = [
    path("masuk/", AccountLoginView.as_view(), name="account_login"),
    path("daftar/", signup, name="account_signup"),
    path("keluar/", logout_user, name="account_logout"),
]
