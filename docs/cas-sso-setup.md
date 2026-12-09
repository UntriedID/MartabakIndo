# Menyiapkan SSO UI

CatetPacil menggunakan CAS v2 di `https://sso.ui.ac.id/cas2/`. Login membutuhkan dua hal. Pengelola SSO UI harus menyetujui callback layanan, dan pengelola CatetPacil harus memetakan identitas UI ke akun khusus SSO.

## 1. Daftarkan callback

| Lingkungan | Alamat dasar callback | Perilaku default |
| --- | --- | --- |
| Lokal | `http://localhost:8000/accounts/login` | Parameter `next` ikut pada alamat layanan jika ada tujuan setelah login. |
| Hosting dengan `DEBUG=False` | `https://<domain-catetpacil>/accounts/login` | Alamat layanan tetap. Tujuan setelah login disimpan di sesi CatetPacil. |

Gunakan domain HTTPS CatetPacil yang sebenarnya saat mendaftarkan layanan. Atur `CAS_STORE_NEXT=True` di `.env` jika UI mengizinkan callback tetap, atau `False` jika pendaftaran mengharuskan parameter `next` ikut pada layanan. Cocokkan nilai `service` yang dikirim ke CAS dengan pendaftaran UI.

Untuk pengembangan, jalankan `uv run python manage.py runserver localhost:8000` dan gunakan `localhost` sepanjang alur agar alamat layanan dan cookie sesi cocok. Mulai login dari **Masuk → Masuk dengan SSO UI**. Login dengan akun mandiri tetap tersedia untuk pengembangan lokal.

## 2. Siapkan akun SSO

Pastikan username CAS berasal dari identitas UI yang sudah diverifikasi. Gunakan ID pengguna CatetPacil tersendiri untuk SSO dengan kata sandi lokal yang tidak dapat digunakan. Setelah identitas dikonfirmasi, pengelola dapat membuat pasangan akun melalui `uv run python manage.py shell`.

```python
from django.contrib.auth import get_user_model
from django.db import transaction

from accounts.models import CASIdentity

with transaction.atomic():
    sso_user = get_user_model().objects.create_user(
        username="ui-contoh",
        password=None,
    )
    CASIdentity.objects.create(subject="username-ui-terverifikasi", user=sso_user)
```

Ganti kedua nilai contoh dengan username CatetPacil yang tersedia dan identitas CAS yang sudah dikonfirmasi. Untuk akun SSO lama, gunakan akun lama setelah pengelola memastikan bahwa akun itu khusus SSO dan benar milik identitas tersebut. Langkah ini mempertahankan kepemilikan catatan. Kesamaan username atau email saja tidak cukup untuk memetakan akun.

## Periksa jika login gagal

| Gejala | Pemeriksaan |
| --- | --- |
| CAS menolak layanan | Cocokkan skema, domain, port, path, dan parameter `service` dengan callback yang didaftarkan ke UI. |
| Tiket tidak berlaku | Mulai lagi dari halaman masuk dengan host yang sama untuk memperoleh tiket baru. |
| Tiket valid tetapi CatetPacil menolak login | Periksa pemetaan `CASIdentity`, nilai `subject`, dan status aktif akun tujuan. |
| Sertifikat gagal diverifikasi | Periksa tanggal sistem dan penyimpanan CA. Untuk CA yang disediakan pengelola jaringan, arahkan `REQUESTS_CA_BUNDLE` ke berkas CA yang sesuai. |
| Koneksi habis waktu atau respons tak terbaca | Periksa konektivitas server CatetPacil ke CAS UI dan kesesuaian endpoint CAS v2. |

Jalankan `uv run python manage.py test accounts` untuk menguji pemetaan, callback, dan penolakan tiket dengan respons CAS tiruan. Verifikasi login langsung dengan callback yang telah disetujui saat menyiapkan host. Saat melaporkan masalah, hapus tiket, kata sandi, dan identitas pribadi dari tangkapan layar atau log yang dibagikan.
