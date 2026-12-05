# CatetPacil

CatetPacil adalah ruang untuk mahasiswa Fasilkom UI berbagi dan mencari catatan kuliah untuk persiapan kuis, UTS, dan UAS. Project dibuat dengan Django dan SQLite untuk pengembangan lokal, serta memakai CAS SSO UI.

## Fitur utama

- Beranda sederhana dengan pencarian dan catatan terbaru.
- Masuk memakai SSO UI atau akun CatetPacil dengan nama pengguna dan kata sandi.
- Jelajah catatan dengan pencarian dan filter semester bebas, jenis catatan, tahun ajaran, dan rating.
- Bagikan catatan sebagai artikel atau unggah satu atau beberapa file PDF (maksimal 50 MB per file).
- Dashboard untuk mengelola catatan sendiri dan melihat catatan tersimpan.
- Halaman catatan dengan pratinjau, unduh berkas, rating, dan komentar yang dikelola aplikasi `forums`.
- Moderasi laporan melalui Django Admin.
- Tampilan responsif berbasis Bootstrap untuk komputer dan ponsel.

Wireframe halaman dan catatan fitur yang masih sederhana ada di [docs/catetpacil-wireframes.md](docs/catetpacil-wireframes.md).

## Menjalankan di Windows

Buka PowerShell di folder project, lalu jalankan:

```powershell
uv sync --locked
uv run python manage.py migrate
uv run python manage.py loaddata catetpacil_demo
uv run python manage.py runserver
```

Buka `http://127.0.0.1:8000/`. Data awal menambahkan delapan semester dan sepuluh mata kuliah berlabel **DEMO** untuk contoh tampilan. Semester pada catatan dapat ditulis bebas, misalnya `Semester 3` atau `Semester 3-4`.

Untuk membuat akun admin lokal:

```powershell
uv run python manage.py createsuperuser
```

Lalu buka `http://127.0.0.1:8000/admin/`. Untuk pengguna biasa, buka `http://127.0.0.1:8000/akun/masuk/`; di sana tersedia tombol SSO UI dan formulir akun CatetPacil. Akun baru bisa dibuat di `/akun/daftar/`.

Integrasi CAS memakai `https://sso.ui.ac.id/cas/`. `CAS_STORE_NEXT` menyimpan tujuan setelah login di sesi lokal supaya alamat layanan yang dikirim ke CAS tetap sederhana. SSO hanya dapat selesai jika pengelola UI mengizinkan alamat callback CatetPacil. Untuk server lokal, gunakan dan daftarkan alamat yang sama persis dengan yang dibuka di browser, misalnya `http://localhost:8000/accounts/login` atau `http://127.0.0.1:8000/accounts/login`; untuk server yang dihosting, daftarkan alamat HTTPS aplikasi. Jika CAS belum mengizinkan alamat tersebut, aplikasi menampilkan pesan bantuan dan login SSO tetap belum bisa selesai sampai izin diberikan. Petunjuk pendaftaran ada di [docs/cas-sso-setup.md](docs/cas-sso-setup.md). Akun CatetPacil biasa dapat dipakai terpisah dari SSO. Jangan simpan kata sandi SSO di project.

## Penyimpanan lokal

Database pengembangan berada di `db.sqlite3`. Berkas yang diunggah disimpan di folder `media/`. Database, file upload, dan lingkungan Python lokal tidak perlu dikirim ke GitHub.

## Catatan implementasi

- Konten artikel menggunakan format teks sederhana dari toolbar editor, lalu ditampilkan dengan tag yang diizinkan aplikasi.
- Catatan yang dibagikan dapat berupa artikel atau file PDF.
- Pratinjau PDF memakai viewer PDF bawaan browser. Berkas PDF hanya dapat dibaca melalui halaman catatan yang sesuai, supaya draf tidak terbuka lewat URL file langsung.
- Pemeriksaan kata sandi bawaan Django tetap aktif: kemiripan dengan nama pengguna, kata sandi umum, panjang minimum, dan kata sandi numerik penuh akan ditolak.
- Bootstrap dimuat dari CDN resmi, jadi koneksi internet diperlukan agar gaya Bootstrap dan komponen menu responsif muncul.
