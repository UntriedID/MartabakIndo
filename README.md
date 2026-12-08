# CatetPacil

CatetPacil adalah ruang untuk mahasiswa Fasilkom UI berbagi dan mencari catatan kuliah untuk persiapan kuis, UTS, dan UAS. Project dibuat dengan Django dan SQLite untuk pengembangan lokal, serta memakai CAS SSO UI.

## Fitur utama

- Beranda sederhana dengan pencarian dan catatan terbaru.
- Masuk memakai SSO UI atau akun CatetPacil dengan nama pengguna dan kata sandi.
- Jelajah catatan dengan pencarian dan filter jurusan, semester, serta jenis catatan.
- Tulis artikel Markdown dengan pratinjau dan draf otomatis, atau unggah satu atau beberapa file PDF (maksimal 50 MB per file).
- Beri komentar pada catatan atau buat topik dan balasan di forum mandiri.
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

Untuk memeriksa instalasi dan menjalankan pengujian.

```powershell
uv run python manage.py check
uv run python manage.py test
```

## Penyimpanan lokal

Database pengembangan berada di `db.sqlite3`. Berkas yang diunggah disimpan di folder `media/`. Database, file upload, dan lingkungan Python lokal tidak perlu dikirim ke GitHub.

## Catatan implementasi

- Artikel baru menyimpan sumber Markdown dan dirender di server melalui jalur yang sama untuk pratinjau dan publikasi. Tabel, daftar tugas, catatan kaki, penyorotan kode, dan rumus LaTeX didukung. Artikel lama tetap memakai format sebelumnya.
- Catatan yang dibagikan dapat berupa artikel atau file PDF.
- Pratinjau PDF memakai viewer PDF bawaan browser. Berkas PDF hanya dapat dibaca melalui halaman catatan yang sesuai, supaya draf tidak terbuka lewat URL file langsung.
