# CatetPacil

CatetPacil adalah aplikasi web berbasis Django untuk mahasiswa Fasilkom UI berbagi, menemukan, dan mendiskusikan catatan kuliah. Catatan dapat berupa artikel Markdown kaya format atau berkas PDF. Pengunjung dapat membaca catatan publik dan forum secara terbuka; pengguna yang masuk lewat akun CatetPacil mandiri atau SSO UI dapat menerbitkan catatan, menyematkan catatan lain ala Obsidian, berdiskusi per bagian/halaman PDF/baris kode, memberi upvote, serta mengusulkan saran edit.

## Jalankan di komputer sendiri

Pasang [uv](https://docs.astral.sh/uv/getting-started/installation/) dan Node.js 24 beserta npm. `uv` memakai Python 3.12.7 dari `.python-version`. Dari direktori repositori, jalankan:

```sh
uv sync --locked
npm ci
uv run python manage.py migrate
uv run python manage.py runserver localhost:8000
```

Buka [http://localhost:8000/](http://localhost:8000/). Perintah `runserver` otomatis menjalankan `npm run build` sebelum server mulai. Jika mengubah berkas di `frontend/` saat server sudah berjalan, jalankan `npm run build` untuk memperbarui bundle. Hentikan server dengan `Ctrl+C`.

SQLite menyimpan data lokal di `db.sqlite3` dan berkas unggahan di `media/`. Salin `.env.example` ke `.env` untuk menyesuaikan pengaturan lokal atau koneksi PostgreSQL. Di Windows Command Prompt, gunakan `npm.cmd ci` bila `npm ci` tidak dikenali.

## Fitur & cara pakai

| Fitur | Cara penggunaan |
| --- | --- |
| **Masuk & akun** | Pilih **Masuk** (`/akun/masuk/`). Tersedia login akun CatetPacil mandiri dan tombol **Masuk dengan SSO UI** (CAS v2 dengan isolasi `CASIdentity` agar tidak bentrok dengan akun lokal). [Panduan SSO UI](docs/cas-sso-setup.md) |
| **Beranda & pencarian** | Kolom pencarian di beranda dan tombol **Cari** di navigasi mendukung pencarian langsung (*live fuzzy search*) untuk catatan dan forum publik, toleran terhadap typo ringan. Halaman **Jelajahi catatan** (`/jelajahi/`) mendukung filter multi-tag ber-chip, mata kuliah, topik mata kuliah, dosen pengampu, semester, jenis, tahun ajaran, rating, dan pengurutan. |
| **Buat & kelola catatan** | Pilih **Buat** (`/upload/`) untuk wizard 3 langkah: pilih jenis (Artikel Markdown atau PDF hingga 50 MB/berkas), tulis/unggah konten, lalu lengkapi metadata. Kolom **Mata kuliah**, **Topik mata kuliah**, **Dosen pengampu**, dan **Tag** berupa search box dengan saran dari database yang otomatis menambahkan entri baru jika belum ada. |
| **Editor Markdown & LaTeX** | Editor visual Milkdown Crepe mendukung judul (otomatis mengisi **Daftar isi**), tabel, daftar tugas, catatan kaki, blok kode ber-syntax highlight (`FiraCode Nerd Font Mono` dengan ligatures), LaTeX sebaris & blok (`$...$`, `$$...$$`), diagram Mermaid (Pele), unggah/tempel gambar JPEG/PNG/WebP hingga 5 MB, serta autosave draf. Judul, deskripsi, dan komentar juga mendukung LaTeX sebaris dengan pratinjau langsung. |
| **Sematkan catatan (ala Obsidian)** | Di editor, pilih **Sisipkan → Sematkan catatan** (atau ketik `/` → **Sematkan catatan**, atau ketik manual `![[Judul Catatan#Nama Heading]]`). Dialog picker menampilkan pratinjau langsung catatan penuh maupun heading spesifik (termasuk sub-heading di bawahnya). Setelah disisipkan, catatan tampil sebagai **pratinjau inline langsung di dalam editor** dengan tombol **Edit** dan **Hapus**. |
| **Tampilan berdampingan** | Catatan PDF tampil otomatis dalam mode berdampingan (viewer PDF dengan pemilih berkas & lompat halaman di kiri; tab **Diskusi PDF** & **Sematkan catatan** di kanan). Artikel Markdown juga memiliki tombol **Tampilan berdampingan** untuk membuka catatan/PDF lain di sisi kanan sambil membaca. |
| **Diskusi per bagian, baris kode, & PDF** | Pada artikel Markdown publik: buka **Diskusi** di bawah heading, atau klik **nomor baris** pada blok kode (`Shift+klik` untuk memilih rentang baris) untuk membuka diskusi khusus baris kode. Pada PDF: buat diskusi tertaut ke nomor halaman & bagian tertentu. Semua diskusi tampil dalam kontainer kartu terpisah dan tersinkronisasi dengan halaman Forum. |
| **Saran edit** | Buka **Diskusi → Sarankan edit** pada suatu bagian artikel, ubah isi Markdown, dan tulis alasan. Penulis atau staff meninjau diff pada halaman **Saran edit** untuk menerima (diterapkan secara atomik), menolak, atau pengusul menarik usulannya. |
| **Forum, upvote, & bounty** | Buat topik di **Forum** (`/forum/`) dengan pemilih **Catatan terkait** (tampil sebagai kartu), lakukan upvote/downvote ala Reddit pada topik maupun balasan, atau buka **Papan bounty** (`/forum/bounty/`) untuk meminta dan mengirim catatan. |
| **Dashboard, tema, & admin** | Gunakan menu akun di kanan atas untuk membuka **Dashboard** (draf, catatan sendiri, simpanan, folder koleksi, notifikasi, statistik) dan tombol tema (Sistem, Terang, Gelap monokrom, Catppuccin Mocha). Panel moderasi memakai **django-unfold** di `/admin/`. |

## Verifikasi

```sh
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
npm run build
```

Untuk menguji panel moderasi **django-unfold** di `/admin/`, buat akun superuser lokal:

```sh
uv run python manage.py createsuperuser
```

## Deployment

Sebelum deploy ke produksi:
1. Salin `.env.example` ke `.env` lalu isi variabel produksi: `DEBUG=False`, `SECRET_KEY` acak panjang (min. 50 karakter), `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` (HTTPS), `USE_X_FORWARDED_PROTO=True` (bila di belakang reverse proxy), kredensial PostgreSQL (`DB_*`), serta SMTP (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`).
2. Saat `DEBUG=False`, `config/settings.py` otomatis mengaktifkan `WhiteNoiseMiddleware` (`CompressedManifestStaticFilesStorage`), `CAS_VERIFY_SSL_CERTIFICATE = True`, `CAS_STORE_NEXT = True`, cookie & HSTS aman, dan backend email SMTP.
3. Pastikan direktori `MEDIA_ROOT` (`media/` atau path volume permanen) persisten antar-deploy, dan jalankan aplikasi lewat Gunicorn:

```sh
uv sync --locked
npm ci
npm run build
uv run python manage.py migrate
uv run python manage.py collectstatic --noinput
uv run python manage.py check --deploy
uv run gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
```

## Dokumentasi Lengkap

- [Panduan kerja repositori (AGENTS.md)](AGENTS.md) — standar pengembangan, batas app, dan aturan verifikasi.
- [Arsitektur CatetPacil](project_rules_architecture.md) — batas aplikasi, sistem rendering, visibilitas data, dan kriteria penerimaan.
- [Skema Database & Relasi ORM](docs/database-schema.md) — ERD lengkap 23 model aplikasi (+ `User`), kolom, constraint, indeks, dan sejarah migrasi.
- [Alur Data, Logika Bisnis, & Referensi Endpoint](docs/data-flows-and-logic.md) — daftar lengkap seluruh rute/API, pipeline sanitasi Markdown/LaTeX/Obsidian embed, fuzzy search, diskusi anchor, dan grafik modul frontend.
- [Wireframe & Alur Layar](docs/catetpacil-wireframes.md) — tata letak antarmuka terbaru dari beranda hingga panel admin.
- [Penyiapan SSO UI](docs/cas-sso-setup.md) — konfigurasi CAS v2, `CatetPacilCASBackend`, isolasi akun `CASIdentity`, dan troubleshooting.
