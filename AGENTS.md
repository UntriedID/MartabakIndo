# AGENTS.md — Panduan kerja CatetPacil

CatetPacil adalah aplikasi Django untuk berbagi catatan kuliah Fasilkom UI. Aplikasi mendukung artikel Markdown, PDF, komentar umum, forum, diskusi per bagian, saran edit, dan pencarian publik. Pengguna dapat masuk lewat akun Django mandiri atau SSO UI. Lihat [README](README.md) untuk penyiapan, [arsitektur](project_rules_architecture.md) untuk alur dan kriteria penerimaan, dan [wireframe](docs/catetpacil-wireframes.md) untuk layar utama.

## Lingkungan dan verifikasi

- Pakai Python 3.12.7+ dan dependensi Django yang dinyatakan di `pyproject.toml`. Minimum proyek saat ini adalah Django 6.1.3. Gunakan `uv`, `pyproject.toml`, dan `uv.lock`. Jalankan perintah Python melalui `uv run`. Hindari `pip` dan `requirements.txt`.
- Pakai Django Template Language, Tailwind CSS, PostCSS, dan TypeScript strict. Pertahankan progressive enhancement. Gunakan modul ES yang dibangun oleh pipeline frontend. Proyek menghindari React, Vue, dan jQuery.
- Gunakan SQLite untuk pengembangan, atau PostgreSQL dengan variabel `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, dan `DB_PORT`.
- Mulai pencarian file dengan `rg --files` dan pencarian teks dengan `rg`. Hindari membaca berkas yang diabaikan Git atau berkas lock tanpa instruksi eksplisit. Jaga `.env`, `db.sqlite3`, `.venv/`, `media/`, dan `__pycache__/` di luar Git. Lacak `pyproject.toml` dan `uv.lock`.
- Periksa `git status` dan `git diff` sebelum commit dan push. Gunakan commit atomik dengan pesan Conventional Commits, misalnya `feat(articles): add section edit suggestions`.

```sh
uv sync --locked
npm ci
uv run python manage.py migrate
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
npm run build
uv run python manage.py runserver localhost:8000
```

`runserver` menjalankan build saat mulai. Jika server sudah berjalan, jalankan `npm run build` setelah mengubah sumber frontend. Untuk penyiapan host, ikuti [README](README.md#deployment).

## Batas aplikasi

| Lokasi | Tanggung jawab |
| --- | --- |
| `config/` | Settings, middleware, database, backend autentikasi, dan rute tingkat proyek. |
| `core/` | Beranda, navigasi, `core/templates/core/base.html`, serta penggabungan hasil pencarian untuk halaman dan dialog global. |
| `accounts/` | Daftar dan login mandiri, sesi, profil, serta pemetaan `CASIdentity` ke akun SSO. |
| `articles/` | `StudyPost`, `NoteFile`, `ArticleImage`, dan `EditSuggestion`. Juga mengelola `Semester`, `Course`, `Topic`, `Lecturer`, `Tag`, `Rating`, `Bookmark`, `Collection`, `CollectionItem`, `Report`, dan `Notification`. |
| `forums/` | `Comment` untuk komentar catatan, `Thread` dan `Reply` untuk forum dan diskusi bagian, `ThreadVote` dan `ReplyVote` untuk vote forum, `ForumImage` untuk gambar, serta `BountySubmission` untuk tanggapan bounty. |
| `frontend/` | TypeScript dan PostCSS untuk navigasi, pembaca, formulir, dan editor Milkdown. |

Pertahankan nama paket aktif `articles` dan `forums`, label app Django, URL, dan urutan migrasi. Query catatan dan forum berada di app pemilik model. `core` dan `accounts` dilarang mengimpor model konten di tingkat modul. Untuk pengguna, referensikan `settings.AUTH_USER_MODEL` pada relasi model dan gunakan `get_user_model()` di view dan form.

Gunakan ORM. Pakai `select_related` untuk `ForeignKey` atau `OneToOneField` dan `prefetch_related` untuk relasi balik atau banyak-ke-banyak jika diperlukan. Model utama baru memiliki `created_at` dan `updated_at`. Setiap model menyediakan `__str__(self) -> str` yang informatif. Perbarui tabel di atas saat menambah model.

## Akun, HTTP, dan izin

- **Akun.** `/akun/masuk/` menawarkan login mandiri dan SSO UI. CAS v2 memakai `https://sso.ui.ac.id/cas2/` serta callback `/accounts/login` dan `/accounts/logout`. Pakai `http://localhost:8000` secara konsisten untuk pengembangan. Pertahankan verifikasi TLS dan sesuaikan format callback dengan pendaftaran UI. [Panduan SSO UI](docs/cas-sso-setup.md)
- **Identitas.** Backend CAS memakai pemetaan `CASIdentity` untuk akun SSO yang disiapkan sebelumnya. Kesamaan username atau email tidak boleh mengaitkan akun mandiri. Akun SSO memakai kata sandi Django yang tidak dapat digunakan. Kedua jenis akun dapat menerbitkan dan berdiskusi. Atribut CAS tidak memberi hak staff secara otomatis.
- **HTTP.** Gunakan `GET` untuk membaca, dan `POST` dengan CSRF untuk mutasi, termasuk simpan, terbitkan, hapus, dan keluar dari `/akun/keluar/`. Rute CAS mengikuti metode view bawaan dan memvalidasi tiket sebelum membuat sesi.
- **Visibilitas.** Pengunjung dapat membaca catatan dan diskusi publik. Periksa kepemilikan serta peran staff saat mengedit atau menghapus. Terapkan izin catatan pada formulir, API, gambar, PDF, topik bagian, balasan, dan saran. Tautan forum ke catatan mengikuti hak baca catatan. Pencarian dan saran publik hanya mengambil data publik dan mengembalikan kolom yang diperlukan UI.
- **Markdown.** Pertahankan autoescape untuk teks pengguna. Tampilkan dengan HTML hanya hasil perender server yang telah disanitasi dan tidak menerima HTML mentah. Pertahankan keterbacaan artikel dan tulisan forum lama. Validasi struktur bagian dan revisi sebelum menerapkan saran.

## Formulir dan tampilan

- Simpan template di `<app>/templates/<app>/` dan warisi `core/base.html`. Gunakan `{{ user.get_full_name }}` tanpa tanda kurung dan `{% with %}` untuk variabel lokal. Letakkan logika bisnis di Python.
- Simpan interaksi DOM di `frontend/`, gunakan utilitas Tailwind untuk tata letak, dan kelola token tema di `frontend/styles/theme.pcss`. Pertahankan palet datar untuk tema monokrom dan Catppuccin Mocha. Muat modul halaman dengan tag `static` dan `<script type="module">`.
- Gunakan editor Markdown bersama untuk artikel, forum, dan saran edit, dengan toolbar yang dapat dipakai melalui keyboard dan fallback textarea. Dukungan mencakup tabel, daftar tugas, catatan kaki, blok kode berwarna, LaTeX, dan Mermaid melalui Pele.
- Semester baru menerima bilangan bulat opsional. Pertahankan nilai teks pada data lama. Tag dan pemilih catatan terkait mengambil saran dari API. Pertahankan dukungan keyboard dan label formulir.

## Cara mengerjakan perubahan

1. Baca `config/settings.py`, model, dan URL yang terkait sebelum mengubah kode lintas file. Kerjakan irisan fitur dari model atau migrasi, ke form, view dan izin, URL, lalu template dan frontend.
2. Verifikasi sesuai perubahan dengan perintah Django dan npm di atas. Periksa jalur baca dan tulis, izin, serta kompatibilitas data lama yang relevan.
3. Saat menjelaskan perubahan, ringkas siklus MVT dari browser dan `urls.py` ke view, ORM, template, dan HTTP response. Jika memperkenalkan class, jelaskan pewarisan dan metode yang di-override jika ada.
4. Cantumkan perintah `uv run python manage.py ...` yang relevan serta pesan commit yang disarankan atau commit yang dibuat.
