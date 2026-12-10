# Menyiapkan & Menguji SSO UI (CAS v2)

CatetPacil menggunakan protokol **CAS v2** ke `https://sso.ui.ac.id/cas2/` melalui `django-cas-ng` dan backend kustom `accounts.backends.CatetPacilCASBackend`.

---

## 1. Cara kerja isolasi akun (`CatetPacilCASBackend`)

Berbeda dari backend CAS standar yang mencocokkan langsung ke `User.username` (berisiko membajak akun lokal dengan username sama), CatetPacil mengisolasi akun SSO lewat model `accounts.CASIdentity`:

1. Pengguna mengklik **Masuk dengan SSO UI** pada `/akun/masuk/` → diarahkan ke `/accounts/login` (`cas_ng_login`) → CAS UI memvalidasi login dan mengembalikan tiket `ticket=...`.
2. `CatetPacilCASBackend.authenticate()` memvalidasi tiket ke CAS v2 lalu mencari `CASIdentity(subject=username)`.
3. **Jika pemetaan sudah ada:** langsung mengembalikan `identity.user` (mempertahankan semua catatan/forum milik akun SSO tersebut).
4. **Jika belum ada dan `CAS_CREATE_USER = True`:**
   - Dalam satu transaksi atomik, `_allocate_sso_username()` memilih username baru yang belum dipakai di `User` (jika `username` lokal sudah ada, otomatis memberi akhiran `-sso`, `-sso-2`, dst.).
   - Akun baru dibuat dengan `set_unusable_password()` (tidak bisa dipakai login formulir kata sandi lokal) dan dikaitkan melalui `CASIdentity.objects.create(subject=username, user=user)`.
   - Kesamaan username atau email **tidak pernah** menggabungkan akun mandiri dan akun SSO.
   - Atribut CAS tidak pernah memberikan hak `is_staff` atau `is_superuser` secara otomatis.
5. **Logout:** `POST /akun/keluar/` menutup sesi lokal. Jika `is_cas_session(request.session)` bernilai `True`, pengguna diteruskan ke `/accounts/logout` (`cas_ng_logout`).

---

## 2. Konfigurasi saat ini di `config/settings.py`

| Pengaturan | Nilai Saat Ini | Catatan Produksi |
| --- | --- | --- |
| `AUTHENTICATION_BACKENDS` | `ModelBackend`, `accounts.backends.CatetPacilCASBackend` | Mendukung login mandiri dan SSO UI secara bersamaan. |
| `CAS_SERVER_URL` | `"https://sso.ui.ac.id/cas2/"` | Endpoint CAS v2 UI. |
| `CAS_VERSION` | `"2"` | Protokol CAS v2. |
| `CAS_CREATE_USER` | `True` | Membuat akun SSO terisolasi otomatis saat login pertama; ubah ke `False` jika ingin hanya mengizinkan akun yang dipetakan manual. |
| `CAS_LOCAL_NAME_FIELD` | `"cas_identity__subject"` | Menjaga konsistensi field pemetaan. |
| `CAS_ADMIN_REDIRECT` | `False` | Login `/admin/` (Unfold) tetap memakai form login Django lokal. |
| `CAS_REDIRECT_URL` | `"/"` | Tujuan default setelah login SSO. |
| `CAS_VERIFY_SSL_CERTIFICATE` | `not DEBUG` (env-driven) | Otomatis `True` saat `DEBUG=False` di produksi agar validasi sertifikat TLS aktif. Jika jaringan memakai CA internal, arahkan `REQUESTS_CA_BUNDLE` ke berkas CA tersebut. |
| `CAS_STORE_NEXT` | `not DEBUG` (env-driven) | Otomatis `True` saat `DEBUG=False` untuk callback tetap; bisa ditimpa di `.env`. |

---

## 3. Daftarkan callback layanan

| Lingkungan | Alamat dasar callback | Catatan |
| --- | --- | --- |
| Pengembangan lokal | `http://localhost:8000/accounts/login` | Gunakan `localhost:8000` (bukan `127.0.0.1`) secara konsisten agar cookie sesi dan `service` URL cocok. |
| Produksi (`DEBUG=False`) | `https://<domain-catetpacil>/accounts/login` | Daftarkan domain HTTPS asli ke pengelola SSO UI. Atur `CAS_STORE_NEXT=True` jika pendaftaran UI mengharuskan callback tetap tanpa query `next`. |

---

## 4. Pemetaan akun SSO manual (opsional)

Jika ingin menonaktifkan pembuatan otomatis (`CAS_CREATE_USER = False`) atau memetakan identitas UI ke akun khusus sebelum login pertama, buat pasangan `User` + `CASIdentity` melalui `/admin/accounts/casidentity/` (Unfold) atau `uv run python manage.py shell`:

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

---

## 5. Pemeriksaan saat login gagal & pengujian

| Gejala | Pemeriksaan |
| --- | --- |
| CAS menolak layanan | Cocokkan skema (`http`/`https`), domain, port, path `/accounts/login`, dan parameter `service` dengan pendaftaran layanan UI. |
| Tiket tidak berlaku | Mulai ulang alur dari `/akun/masuk/` pada host yang sama agar tiket baru dibuat. |
| Tiket valid tetapi login ditolak | Periksa `CAS_CREATE_USER`, entri `CASIdentity`, dan status `is_active` akun tujuan. |
| Sertifikat TLS gagal diverifikasi | Periksa jam sistem, paket CA OS, atau atur `REQUESTS_CA_BUNDLE` ke CA yang benar; hindari mematikan verifikasi TLS di produksi. |
| Koneksi habis waktu / respons tak terbaca | Periksa akses keluar server ke `https://sso.ui.ac.id/cas2/`. |

Jalankan uji otomatis backend SSO (menggunakan respons CAS tiruan untuk isolasi username, pemetaan ulang, dan penolakan tiket):

```sh
uv run python manage.py test accounts
```

Saat melaporkan kendala SSO, selalu hapus tiket CAS, cookie sesi, kata sandi, dan data pribadi dari log atau tangkapan layar.
