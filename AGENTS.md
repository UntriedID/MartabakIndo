# AGENTS.md — Panduan kerja CatetPacil

CatetPacil adalah aplikasi Django untuk berbagi catatan kuliah Fasilkom UI. Aplikasi mendukung artikel Markdown, PDF, ruang baca berdampingan (*side-by-side*), komentar umum, forum dengan voting & bounty, diskusi per bagian/PDF/baris kode, penyematan catatan ala Obsidian (`![[...]]`) lengkap dengan pratinjau inline di editor, saran edit, combobox pencarian + tambah otomatis (mata kuliah, topik, dosen, tag), pencarian global/fuzzy, dan panel moderasi `django-unfold`. Pengguna dapat masuk lewat akun Django mandiri atau SSO UI.

Lihat:
- [README.md](README.md) untuk penyiapan, panduan fitur, dan deployment.
- [project_rules_architecture.md](project_rules_architecture.md) untuk batas arsitektur dan kriteria penerimaan.
- [docs/database-schema.md](docs/database-schema.md) untuk ERD, seluruh tabel/kolom/constraint/indeks, dan urutan migrasi.
- [docs/data-flows-and-logic.md](docs/data-flows-and-logic.md) untuk inventaris URL/API, pipeline pemrosesan data, keamanan, dan grafik modul frontend.
- [docs/catetpacil-wireframes.md](docs/catetpacil-wireframes.md) untuk wireframe layar dan alur antarmuka.
- [docs/cas-sso-setup.md](docs/cas-sso-setup.md) untuk konfigurasi dan pengujian SSO UI.

## Lingkungan dan verifikasi

- Pakai Python 3.12.7+ dan dependensi Django yang dinyatakan di `pyproject.toml`. Minimum proyek saat ini adalah Django 6.1.3. Gunakan `uv`, `pyproject.toml`, dan `uv.lock`. Jalankan perintah Python melalui `uv run`. Hindari `pip` dan `requirements.txt`.
- Pakai Django Template Language, Bootstrap 5.3.9 (CDN) + Tailwind CSS v4, PostCSS (`postcss-nesting`), dan TypeScript strict dengan tipografi **Inter Variable** (UI) serta **FiraCode Nerd Font Mono** (kode dengan ligatures `calt`/`liga`). Pertahankan *progressive enhancement*. Gunakan modul ES yang dibangun `esbuild`. Proyek menghindari React, Vue, dan jQuery.
- Gunakan SQLite (`db.sqlite3`) untuk pengembangan, atau PostgreSQL dengan variabel `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, dan `DB_PORT`.
- Mulai pencarian file dengan `rg --files` dan pencarian teks dengan `rg`. Hindari membaca berkas yang diabaikan Git atau berkas lock tanpa instruksi eksplisit. Jaga `.env`, `db.sqlite3`, `.venv/`, `media/`, `articles/static/articles/assets/`, dan `__pycache__/` di luar Git. Lacak `pyproject.toml` dan `uv.lock`.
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

`runserver` (`core/management/commands/runserver.py`) menjalankan `npm run build` saat mulai. Jika server sudah berjalan, jalankan `npm run build` setelah mengubah sumber frontend. Untuk penyiapan host produksi, ikuti [README](README.md#deployment).

## Batas aplikasi

| Lokasi | Tanggung jawab |
| --- | --- |
| `config/` | Settings (`unfold`, `django_cas_ng`, DB, keamanan), middleware, backend autentikasi, dan rute tingkat proyek. |
| `core/` | Beranda, navigasi, `core/templates/core/base.html`, halaman error (`400.html`, `403.html`, `404.html`, `500.html`), pencarian global & fuzzy (`core/fuzzy.py`), favicon, dan perintah `runserver` kustom. |
| `accounts/` | Daftar dan login mandiri, sesi, profil, ubah kata sandi, `CASIdentity`, serta `CatetPacilCASBackend`. |
| `articles/` | `StudyPost`, `NoteFile`, `ArticleImage`, `EditSuggestion`, `Semester`, `Course`, `Topic`, `Lecturer`, `Tag`, `Rating`, `Bookmark`, `Collection`, `CollectionItem`, `Report`, dan `Notification`. Juga mengelola perender Markdown/LaTeX (`markdown.py`), transclusion Obsidian (`embeds.py`), potongan heading/blok kode (`sections.py`), dan API saran/embed. |
| `forums/` | `Comment` untuk komentar catatan, `Thread` dan `Reply` untuk forum mandiri, bounty, diskusi bagian, diskusi PDF, dan diskusi baris kode; `ThreadVote` dan `ReplyVote` untuk upvote/downvote; `ForumImage` untuk gambar; serta `BountySubmission` untuk tanggapan bounty. |
| `frontend/` | TypeScript strict dan PostCSS untuk tema, navigasi, pencarian, pembaca (Mermaid, kode bernomor baris, diskusi inline), ruang baca berdampingan (`pdf-workspace.ts`), combobox & wizard unggah, vote, dan editor Milkdown Crepe beserta plugin pratinjau embed inline. |

Pertahankan nama paket aktif `articles` dan `forums`, label app Django, URL, dan urutan migrasi. Query catatan dan forum berada di app pemilik model. `core` dan `accounts` dilarang mengimpor model konten di tingkat modul. Untuk pengguna, referensikan `settings.AUTH_USER_MODEL` pada relasi model dan gunakan `get_user_model()` di view dan form.

Gunakan ORM. Pakai `select_related` untuk `ForeignKey` atau `OneToOneField` dan `prefetch_related` untuk relasi balik atau banyak-ke-banyak jika diperlukan (termasuk `list_select_related` pada semua `ModelAdmin` Unfold). Model utama baru memiliki `created_at` dan `updated_at`. Setiap model menyediakan `__str__(self) -> str` yang informatif. Perbarui tabel di atas dan [docs/database-schema.md](docs/database-schema.md) saat menambah atau mengubah model.

## Akun, HTTP, dan izin

- **Akun.** `/akun/masuk/` menawarkan login mandiri dan SSO UI. CAS v2 memakai `https://sso.ui.ac.id/cas2/` serta callback `/accounts/login` dan `/accounts/logout`. Pakai `http://localhost:8000` secara konsisten untuk pengembangan. Pertahankan verifikasi TLS di produksi (`CAS_VERIFY_SSL_CERTIFICATE = True` saat rilis) dan sesuaikan format callback dengan pendaftaran UI. [Panduan SSO UI](docs/cas-sso-setup.md)
- **Identitas.** `accounts.backends.CatetPacilCASBackend` memetakan akun SSO melalui `CASIdentity` dan membuat akun terpisah ber-password unusable (`CAS_CREATE_USER = True`) dengan akhiran `-sso` jika username lokal sudah dipakai. Kesamaan username atau email tidak pernah mengaitkan akun mandiri. Kedua jenis akun memiliki hak menerbitkan dan berdiskusi yang sama. Atribut CAS tidak memberi hak staff secara otomatis.
- **Admin.** `/admin/` memakai `django-unfold` (`CAS_ADMIN_REDIRECT = False`) dan seluruh model terdaftar mewarisi `unfold.admin.ModelAdmin`.
- **HTTP.** Gunakan `GET` untuk membaca, dan `POST` dengan CSRF untuk mutasi, termasuk simpan, terbitkan, hapus, vote, pratinjau LaTeX/embed, catat kunjungan, dan keluar dari `/akun/keluar/`. Rute CAS mengikuti metode view bawaan dan memvalidasi tiket sebelum membuat sesi.
- **Visibilitas.** Pengunjung dapat membaca catatan dan diskusi publik. Periksa kepemilikan serta peran staff saat mengedit atau menghapus. Terapkan izin catatan (`can_read_note`) pada formulir, API embed/pratinjau, gambar, PDF, topik bagian, diskusi PDF, diskusi baris kode, balasan, dan saran edit. Tautan forum ke catatan mengikuti hak baca catatan (`readable_threads`). Pencarian dan saran publik hanya mengambil data catatan `PUBLISHED`; saran pada form unggah menambahkan katalog admin tanpa catatan (`notes__isnull=True`) dan tidak pernah membocorkan draf privat.
- **Markdown & transclusion.** Pertahankan autoescape untuk teks pengguna. Tampilkan dengan HTML hanya hasil perender server yang telah disanitasi `nh3` (`html=False`, tidak menerima HTML mentah). Pertahankan keterbacaan artikel dan tulisan forum lama. Validasi struktur heading dan revisi sebelum menerapkan saran edit. Terapkan batas kedalaman (`MAX_EMBED_DEPTH=2`), jumlah (`MAX_EMBEDS_PER_DOC=10`), dan proteksi siklus pada penyematan catatan `![[...]]`.

## Formulir dan tampilan

- Simpan template di `<app>/templates/<app>/` (dan halaman error `400.html`, `403.html`, `404.html`, `500.html` di `core/templates/`). Warisi `core/base.html` (kecuali `500.html` yang mandiri agar tetap aman tanpa context/DB). Gunakan `{{ user.get_full_name }}` tanpa tanda kurung dan `{% with %}` untuk variabel lokal. Letakkan logika bisnis di Python.
- Simpan interaksi DOM di `frontend/`, gunakan utilitas Bootstrap/Tailwind secara konsisten untuk tata letak, dan kelola token warna tema di `frontend/styles/theme.pcss`. Pertahankan palet datar (*flat*) ber-border `1px` untuk tema Terang, Gelap monokrom, dan Catppuccin Mocha; hindari judul kartu berupa tautan biru standar. Muat modul halaman dengan tag `static` dan `<script type="module">`.
- Gunakan editor Markdown bersama (Milkdown Crepe) untuk artikel, forum, dan saran edit, dengan toolbar keyboard, fallback textarea, dialog **Sematkan catatan atau heading** (dengan pratinjau), dan pratinjau embed inline langsung di dalam editor (`inline-embed-plugin.ts`). Dukungan mencakup tabel, daftar tugas, catatan kaki, blok kode berwarna (Pygments), LaTeX (`latex2mathml`), dan Mermaid melalui Pele.
- Semester baru menerima bilangan bulat opsional dan mempertahankan nilai teks pada data lama. Mata kuliah (`Course`), topik mata kuliah (`Topic`), dosen pengampu (`Lecturer`), dan tag (`Tag`) memakai combobox pencarian dengan saran API dan penambahan otomatis ke database saat disimpan. Pertahankan dukungan keyboard dan label formulir.

## Cara mengerjakan perubahan

1. Baca `config/settings.py`, model, dan URL yang terkait sebelum mengubah kode lintas file. Kerjakan irisan fitur dari model atau migrasi, ke form, view dan izin, URL, lalu template dan frontend.
2. Verifikasi sesuai perubahan dengan perintah Django dan npm di atas. Periksa jalur baca dan tulis, izin, serta kompatibilitas data lama yang relevan.
3. Saat menjelaskan perubahan, ringkas siklus MVT dari browser dan `urls.py` ke view, ORM, template, dan HTTP response. Jika memperkenalkan class, jelaskan pewarisan dan metode yang di-override jika ada.
4. Cantumkan perintah `uv run python manage.py ...` yang relevan serta pesan commit yang disarankan atau commit yang dibuat.
