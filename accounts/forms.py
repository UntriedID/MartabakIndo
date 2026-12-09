from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm


class CatetPacilAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nama pengguna"
        self.fields["username"].widget.attrs.update(
            {"class": "field", "autocomplete": "username", "placeholder": "Nama pengguna"}
        )
        self.fields["password"].label = "Kata sandi"
        self.fields["password"].widget.attrs.update(
            {"class": "field", "autocomplete": "current-password", "placeholder": "Kata sandi"}
        )


class CatetPacilUserCreationForm(UserCreationForm):
    class Meta:
        model = get_user_model()
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nama pengguna"
        self.fields["username"].widget.attrs.update(
            {"class": "field", "autocomplete": "username", "placeholder": "Pilih nama pengguna"}
        )
        self.fields["password1"].label = "Kata sandi"
        self.fields["password1"].widget.attrs.update(
            {"class": "field", "autocomplete": "new-password", "placeholder": "Buat kata sandi"}
        )
        self.fields["password2"].label = "Ulangi kata sandi"
        self.fields["password2"].widget.attrs.update(
            {"class": "field", "autocomplete": "new-password", "placeholder": "Ketik ulang kata sandi"}
        )


class CatetPacilProfileForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ("first_name", "last_name", "email")
        labels = {
            "first_name": "Nama depan",
            "last_name": "Nama belakang",
            "email": "Email",
        }
        widgets = {
            "first_name": forms.TextInput(
                attrs={"class": "field", "autocomplete": "given-name", "placeholder": "Nama depan"}
            ),
            "last_name": forms.TextInput(
                attrs={"class": "field", "autocomplete": "family-name", "placeholder": "Nama belakang"}
            ),
            "email": forms.EmailInput(
                attrs={"class": "field", "autocomplete": "email", "placeholder": "nama@contoh.com"}
            ),
        }


class CatetPacilPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Kata sandi saat ini"
        self.fields["old_password"].widget.attrs.update(
            {"class": "field", "autocomplete": "current-password", "placeholder": "Kata sandi saat ini"}
        )
        self.fields["new_password1"].label = "Kata sandi baru"
        self.fields["new_password1"].widget.attrs.update(
            {"class": "field", "autocomplete": "new-password", "placeholder": "Kata sandi baru"}
        )
        self.fields["new_password2"].label = "Ulangi kata sandi baru"
        self.fields["new_password2"].widget.attrs.update(
            {"class": "field", "autocomplete": "new-password", "placeholder": "Ketik ulang kata sandi baru"}
        )
