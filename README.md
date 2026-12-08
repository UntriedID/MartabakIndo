# CatetPacil

CatetPacil adalah ruang untuk mahasiswa Fasilkom UI berbagi dan mencari catatan kuliah untuk persiapan kuis, UTS, dan UAS. Project dibuat dengan Django dan SQLite untuk pengembangan lokal, serta memakai CAS SSO UI.

## Fitur utama

- Beranda sederhana dengan pencarian dan catatan terbaru.
- Masuk memakai SSO UI atau akun CatetPacil dengan nama pengguna dan kata sandi.
- Jelajah catatan dengan pencarian dan filter jurusan, semester, serta jenis catatan.
- Bagikan catatan sebagai artikel atau unggah satu atau beberapa file PDF (maksimal 50 MB per file).
- Dashboard untuk mengelola catatan sendiri dan melihat catatan tersimpan.
- Halaman catatan dengan pratinjau dan unduh berkas.
- Moderasi laporan melalui Django Admin.
- Tampilan responsif untuk komputer dan ponsel.

Rencana autentikasi, penerbitan Markdown, dan forum mandiri ada di [Arsitektur CatetPacil](project_rules_architecture.md). Rancangan layar ada di [Wireframe CatetPacil](docs/catetpacil-wireframes.md).

## Menjalankan di Windows

Buka PowerShell di folder project, lalu jalankan:

```powershell
uv sync --locked
uv run python manage.py migrate
uv run python manage.py loaddata catetpacil_demo
uv run python manage.py runserver localhost:8000
```

Buka `http://localhost:8000/`. Data awal menambahkan delapan semester dan sepuluh mata kuliah berlabel **DEMO** untuk contoh tampilan. Filter jurusan menyediakan empat pilihan program studi.

Untuk membuat akun admin lokal:

```powershell
uv run python manage.py createsuperuser
```

Lalu buka `http://localhost:8000/admin/`. Untuk pengguna biasa, buka `http://localhost:8000/akun/masuk/` untuk mengakses tombol SSO UI dan formulir akun CatetPacil. Akun baru bisa dibuat di `/akun/daftar/`.

Integrasi CAS memakai `https://sso.ui.ac.id/cas/`. Login SSO hanya bisa selesai jika pengelola UI mengizinkan alamat layanan CatetPacil. Akun CatetPacil biasa dapat dipakai terpisah dari SSO. Jangan simpan kata sandi SSO di project.

## Penyimpanan lokal

Database pengembangan berada di `db.sqlite3`. Berkas yang diunggah disimpan di folder `media/`. Database, file upload, dan lingkungan Python lokal tidak perlu dikirim ke GitHub.

## Catatan implementasi

- Konten artikel menggunakan format teks sederhana dari toolbar editor, lalu ditampilkan dengan tag yang diizinkan aplikasi.
- Catatan yang dibagikan dapat berupa artikel atau file PDF.
- Pratinjau PDF memakai viewer PDF bawaan browser. Berkas PDF hanya dapat dibaca melalui halaman catatan yang sesuai, supaya draf tidak terbuka lewat URL file langsung.
