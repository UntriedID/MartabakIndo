# Menyiapkan login SSO CAS

CatetPacil memakai CAS SSO UI. Aplikasi hanya dapat menyelesaikan login setelah pengelola CAS mengizinkan alamat layanan (service callback) CatetPacil.

Rute login, logout, dan backend autentikasi memakai `django-cas-ng`. Integrasi UI memakai CAS v2 dan mengarahkan pengguna ke beranda setelah masuk. Setelah memverifikasi tiket, backend mencari akun khusus SSO melalui pemetaan `CASIdentity`. Pengguna baru memerlukan pemetaan ini sebelum dapat masuk. [Contoh proyek django-cas-ng](https://djangocas.dev/blog/django-cas-ng-example-project/)

## Untuk menjalankan di komputer sendiri

1. Jalankan Django di port `8000`.
2. Buka aplikasi melalui `http://localhost:8000`.
3. Buka `http://localhost:8000/akun/masuk/` lalu tekan **Masuk dengan SSO UI**. Mode pengembangan memakai format layanan awal, misalnya `http://localhost:8000/accounts/login?next=%2F` dari halaman masuk.
4. Jika layanan ditolak, periksa nilai `service` di URL login CAS dan cocokkan dengan alamat yang diizinkan UI. Tambahkan `CAS_STORE_NEXT=True` di `.env` jika UI mendaftarkan callback tanpa parameter `next`.

`localhost` dan `127.0.0.1` menuju komputer yang sama, tetapi CAS melihatnya sebagai alamat yang berbeda. Jangan berganti di tengah proses login.

## Untuk server yang dihosting

Minta pengelola mendaftarkan alamat HTTPS server, misalnya `https://catetpacil.example.edu/accounts/login`, sesuai nama domain dan jalur callback yang digunakan saat aplikasi dipasang. Jangan meminta pendaftaran alamat contoh di atas; ganti dengan domain CatetPacil yang sebenarnya.

## Jika login gagal

- **Alamat callback ditolak.** Jika CAS menampilkan **Application Not Authorized to Use CAS**, periksa alamat yang didaftarkan ke pengelola SSO UI. Penolakan izin layanan perlu ditangani di konfigurasi CAS UI.
- **Alamat callback berbeda atau tiket tidak berlaku.** Mulai lagi dari halaman masuk CatetPacil dengan host yang sama. Setiap upaya login memakai tiket baru.
- **Respons validasi tidak terbaca.** CAS v2 mengharapkan XML dari `/cas/serviceValidate`. Jika server atau gateway mengirim halaman HTML, parser XML bawaan dapat melaporkan `ParseError`. [Spesifikasi CAS v2](https://apereo.github.io/cas/development/protocol/CAS-Protocol-V2-Specification.html)
- **Timeout, kegagalan koneksi, atau respons HTTP.** Server CatetPacil gagal menyelesaikan permintaan validasi ke CAS UI. Coba ulang login dari halaman masuk CatetPacil. Gunakan akun mandiri jika CAS UI sedang tidak tersedia.
- **Verifikasi sertifikat gagal.** Periksa tanggal dan penyimpanan sertifikat CA pada server CatetPacil. Jika pengelola jaringan menyediakan berkas CA yang diperlukan, jalankan aplikasi dengan variabel shell `REQUESTS_CA_BUNDLE` yang menunjuk ke berkas CA tersebut.

Jangan mengirim kata sandi UI, tiket CAS, atau URL callback yang memuat `ticket=...` ke orang lain. Jika muncul error, kirim tangkapan layar yang tidak memperlihatkan tiket login.
