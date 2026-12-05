from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm


class CatetPacilAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nama pengguna"
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "autocomplete": "username", "placeholder": "Nama pengguna"}
        )
        self.fields["password"].label = "Kata sandi"
        self.fields["password"].widget.attrs.update(
            {"class": "form-control", "autocomplete": "current-password", "placeholder": "Kata sandi"}
        )


class CatetPacilUserCreationForm(UserCreationForm):
    class Meta:
        model = get_user_model()
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nama pengguna"
        self.fields["username"].widget.attrs.update(
            {"class": "form-control", "autocomplete": "username", "placeholder": "Pilih nama pengguna"}
        )
        self.fields["password1"].label = "Kata sandi"
        self.fields["password1"].widget.attrs.update(
            {"class": "form-control", "autocomplete": "new-password", "placeholder": "Buat kata sandi"}
        )
        self.fields["password2"].label = "Ulangi kata sandi"
        self.fields["password2"].widget.attrs.update(
            {"class": "form-control", "autocomplete": "new-password", "placeholder": "Ketik ulang kata sandi"}
        )
