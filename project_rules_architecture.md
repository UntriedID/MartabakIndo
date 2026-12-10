# Arsitektur CatetPacil

CatetPacil adalah platform berbagi catatan kuliah Fasilkom UI berbasis Django 6.1.3 dan Python 3.12.7+. Dokumen ini menjelaskan batas arsitektur, alur HTTP/MVT, keamanan konten, pipeline frontend, dan kriteria penerimaan. Untuk spesifikasi kolom database dan endpoint yang lebih rinci, lihat [docs/database-schema.md](docs/database-schema.md) dan [docs/data-flows-and-logic.md](docs/data-flows-and-logic.md). Standar kerja harian berada di [AGENTS.md](AGENTS.md).

## 1. Batas aplikasi dan kompatibilitas

| Paket aktif | Tanggung jawab |
| --- | --- |
| `config` | Pengaturan proyek (`django-unfold`, `django-cas-ng`, database, keamanan), middleware, backend autentikasi, dan URL root. |
| `core` | Beranda (termasuk pencarian fuzzy langsung, catatan terbaru via template tag `articles`, forum terbaru via template tag `forums`), navigasi, template dasar `core/base.html`, halaman error (`400`/`403`/`404`/`500`), pencarian global (`core/fuzzy.py`), favicon, dan perintah `runserver` yang memicu build frontend. |
| `accounts` | Registrasi & login mandiri, dual-login, profil, ubah kata sandi, model `CASIdentity`, dan `CatetPacilCASBackend`. |
| `articles` | `StudyPost` (artikel Markdown/lama & PDF), `NoteFile`, `ArticleImage`, `EditSuggestion`, katalog `Semester`, `Course`, `Topic`, `Lecturer`, `Tag`, interaksi (`Rating`, `Bookmark`, `Collection`, `CollectionItem`, `Report`, `Notification`), perender Markdown/LaTeX (`markdown.py`), transclusion Obsidian (`embeds.py`), ekstraksi heading & blok kode (`sections.py`), dan API pencarian/embed. |
| `forums` | `Comment` (komentar umum catatan), `Thread` & `Reply` (forum mandiri, bounty, diskusi per bagian artikel, diskusi halaman/bagian PDF, diskusi baris kode), `ThreadVote` & `ReplyVote`, `BountySubmission`, dan `ForumImage`. |

**Aturan batas antar-app:**
- Pertahankan nama paket `articles` dan `forums`, label app, URL, dan urutan migrasi agar relasi database tetap utuh.
- `core` dan `accounts` tidak mengimpor model `articles` atau `forums` di tingkat modul (integrasi beranda memakai template tag dan fungsi pencarian di `articles/search.py` serta `forums/search.py`).
- Semua relasi pengguna memakai `settings.AUTH_USER_MODEL`; view/form memakai `get_user_model()`.
- Semua URL publik memakai `public_id` (UUID unik), sedangkan relasi internal memakai integer PK.

## 2. Skema & migrasi database

Skema lengkap (23 model aplikasi + `User`, ERD, constraint, indeks) dirinci di [docs/database-schema.md](docs/database-schema.md). Ringkasan status migrasi:
- `accounts`: `0001_initial` → `0002_alter_casidentity_options`.
- `articles`: `0001_squashed_0004` (menggantikan `0001`–`0004`) → `0005` (`Notification.target_url`) → `0006` (`EditSuggestion`) → `0007` (constraints, indeks, `Course.semester` opsional, `verbose_name`) → `0008` (`Topic`, `Lecturer`, FK pada `StudyPost`).
- `forums`: `0001_squashed_0004` (menggantikan `0001`–`0004`) → `0005` (`Comment.updated_at`) → `0006` (anchor heading pada `Thread`) → `0007` (`ThreadVote`, `ReplyVote`) → `0008_thread_pdf_anchors` & `0008_thread_code_line_anchors` → `0009_merge_20261210_1003` → `0010` (`CheckConstraint` rentang PDF/baris kode, indeks, `verbose_name`).

Selama masa transisi instalasi lama, pertahankan migrasi asli `0001`–`0004` berdampingan dengan migrasi *squashed*.

## 3. Autentikasi, identitas, dan moderasi

- **Akun mandiri:** Registrasi (`/akun/daftar/`) dan login (`/akun/masuk/`) berjalan penuh lewat `ModelBackend` meski layanan CAS tidak dapat dijangkau.
- **Akun SSO UI (`CatetPacilCASBackend`):** Memvalidasi tiket CAS v2 (`https://sso.ui.ac.id/cas2/`) lalu mencari `CASIdentity(subject=username)`. Jika belum ada dan `CAS_CREATE_USER = True`, sistem otomatis membuat akun Django khusus SSO dengan kata sandi unusable (`set_unusable_password()`) serta mengalokasikan username unik (`-sso`, `-sso-2`, dst.) bila username lokal sudah terpakai. Username atau email yang sama **tidak pernah** menggabungkan akun mandiri dan akun SSO.
- **Sesi & logout:** Logout pada `/akun/keluar/` wajib `POST` + CSRF. Jika sesi berasal dari backend CAS (`is_cas_session`), logout juga meneruskan pengalihan ke `cas_ng_logout`.
- **Moderasi (`django-unfold`):** `/admin/` menggunakan `unfold.admin.ModelAdmin` di seluruh model (`CAS_ADMIN_REDIRECT = False`). Hak staff tidak pernah diberikan otomatis dari atribut CAS.

## 4. Authoring, rendering Markdown, & penyematan catatan

- **Editor visual bersama (`core/templates/core/editor_surface.html`):** Milkdown Crepe dipakai pada form artikel, saran edit, dan forum. Perubahan disinkronkan ke `<textarea data-editor-source>` untuk autosave dan pengiriman formulir sehingga mode tanpa JS tetap berfungsi.
- **Cakupan sintaks:**

| Kategori | Fitur yang didukung |
| --- | --- |
| Struktur | Heading `H1`–`H6` (otomatis mengisi Daftar isi), paragraf, kutipan, daftar bertingkat, tautan. |
| Sintaks GFM & akademik | Tabel, daftar tugas (`- [ ]`), catatan kaki (`[^1]`). |
| Materi teknis | Blok kode berpagar dengan Pygments (`.tok-*`) & font `FiraCode Nerd Font Mono` (ligatures aktif), LaTeX sebaris & blok (`$...$`, `$$...$$` → MathML via `latex2mathml`), diagram Mermaid via Pele + DOMPurify di browser. |
| Media & transclusion | Gambar JPEG/PNG/WebP statis maks. 5 MB (di-reencode ke WebP via Pillow) dan penyematan catatan/heading ala Obsidian `![[note:<uuid>#<anchor>\|Label]]` atau `![[Judul#Heading]]`. |

- **Sanitasi ketat:** Parser server (`markdown-it-py`, `html=False`) + `nh3` (`SANITIZER` & `INLINE_MATH_SANITIZER`) membuang seluruh HTML mentah berbahaya sebelum template menampilkan hasil dengan `mark_safe`. Teks biasa/komentar tetap melalui autoescape Django.
- **Penyematan catatan & pratinjau inline:**
  - `articles/embeds.py` meresolusi `![[...]]` dengan `can_read_note`, batas kedalaman `MAX_EMBED_DEPTH = 2`, batas per dokumen `MAX_EMBEDS_PER_DOC = 10`, proteksi siklus, dan potongan *subtree* heading (`heading_embed_source` mencakup sub-heading sampai heading berikutnya yang setara/lebih tinggi).
  - Di editor Milkdown, dialog picker menampilkan pratinjau isi catatan/heading sebelum disisipkan, dan plugin ProseMirror `$prose` (`frontend/editor/inline-embed-plugin.ts`) merender pratinjau langsung di dalam editor (*cursor-aware* dengan tombol **Edit** dan **Hapus**).
- **Katalog dinamis (auto-create):** Kolom **Mata kuliah**, **Topik mata kuliah**, **Dosen pengampu**, dan **Tag** pada form unggah/edit menggunakan combobox pencarian (`frontend/upload/combo.ts` & `tags.ts`) yang menampilkan saran dari API dan otomatis membuat baris baru di `Course`, `Topic`, `Lecturer`, atau `Tag` jika belum ada saat catatan disimpan.

## 5. Arsitektur frontend

Pipeline `npm run build` (`scripts/build-frontend.mjs`) menjalankan `tsc --noEmit`, PostCSS (Tailwind v4 + `postcss-nesting`), dan `esbuild` (`splitting: true`, ESM, minify, Brotli `.br` & gzip `.gz`) ke `articles/static/articles/assets/`. Layout memadukan utilitas Bootstrap 5.3.9 (CDN) dan Tailwind dengan token warna datar (*flat*) di `frontend/styles/theme.pcss` untuk 4 mode: **Sistem**, **Terang**, **Gelap monokrom**, dan **Catppuccin Mocha**.

| Entry / Direktori | Tanggung jawab |
| --- | --- |
| `frontend/theme.ts` | Penerapan tema sinkron di `<head>` (anti-FOUC) + kontrol popover tema minimal di navbar. |
| `frontend/site.ts` | Font lokal (`Inter Variable`, `FiraCode Nerd Font Mono`), navigasi responsif, dialog pencarian global, live fuzzy search beranda, pratinjau LaTeX sebaris, upvote/downvote AJAX, serta combobox & multi-tag pada `/jelajahi/`. |
| `frontend/article.ts` | Pencatatan kunjungan (`POST`), rating bintang, balasan komentar, salin tautan, dan lazy-load `pdf-workspace.ts`. |
| `frontend/reader.ts` | Lazy-load Mermaid (`diagram.ts`), pemasangan diskusi heading, konstruksi blok kode bernomor baris (`Shift+klik` rentang baris) + tombol Salin, serta pembukaan anchor diskusi `#topik-...` / `#kode-...`. |
| `frontend/pdf-workspace.ts` | Ruang baca berdampingan untuk PDF & Artikel, pemilih berkas PDF, lompat halaman (`replacePdfIframe`), filter halaman diskusi PDF, dan panel penyematan catatan berdampingan. |
| `frontend/upload/` | Wizard 3 langkah (`wizard.ts`), combobox auto-create (`combo.ts`), multi-tag (`tags.ts`), urutan & validasi PDF (`files.ts`), alat bantu textarea (`writing.ts`), dan autosave draf (`autosave.ts`). |
| `frontend/editor/` | Milkdown Crepe (`index.ts`), perintah sisipkan (`commands.ts`), daftar isi (`contents.ts`), unggah gambar (`images.ts`), pratinjau Mermaid (`preview.ts`), dialog picker sematkan catatan (`transclusion.ts`), plugin pratinjau inline (`inline-embed-plugin.ts`), dan isolasi CSS (`editor.pcss`). |
| `frontend/styles/` | Token tema (`theme.pcss`), gaya halaman baca/diskusi/embed (`article.pcss`), pencarian & chip (`search.pcss`), wizard unggah (`upload.pcss`), dan kompatibilitas artikel lama (`legacy.pcss`). |

## 6. Publikasi, diskusi, dan hak akses

- **Visibilitas catatan:** Pengunjung dapat membaca catatan `PUBLISHED`; pemilik dan staff juga dapat mengakses `DRAFT` dan `HIDDEN`. Izin yang sama (`can_read_note`) ditegakkan pada API embed, gambar inline, pratinjau/unduh PDF, saran edit, dan diskusi tertaut.
- **Diskusi terpadu (`Thread` & `Reply`):**
  - **Forum mandiri & bounty:** Topik umum di `/forum/`, bounty di `/forum/bounty/` (pengguna mengirim catatan publik miliknya, pembuat bounty/staff memberi keputusan diterima/ditolak beserta komentar). Topik dan balasan mendukung upvote/downvote (`ThreadVote`/`ReplyVote`).
  - **Diskusi per bagian artikel:** Tertaut ke heading via `heading_anchor`, `heading_title`, dan `heading_fingerprint`. Diskusi yang heading asalnya hilang tetap muncul di **Bagian sebelumnya**.
  - **Diskusi baris kode:** Tertaut ke blok kode 1-based (`code_block_index`, `code_line_start..code_line_end`, `code_block_fingerprint`, `code_excerpt`). Beberapa diskusi pada baris yang sama tampil sebagai kartu terpisah (`.discussion-card`) dalam kontainer diskusi baris.
  - **Diskusi PDF:** Tertaut ke `note_file`, `pdf_page`, dan `pdf_part` pada ruang baca berdampingan.
- **Saran edit (`EditSuggestion`):** Merekam isi asli, pengganti, alasan, dan keputusan peninjau. Penerimaan memvalidasi ulang isi bagian, memastikan struktur judul tidak berubah, lalu memperbarui artikel dan status saran dalam satu transaksi atomik.
- **Halaman error kustom:** `core/templates/400.html`, `403.html`, `404.html` (mewarisi `core/base.html`) dan `500.html` (mandiri + sadar tema tanpa ketergantungan DB/URL) aktif otomatis saat `DEBUG=False`.

## 7. Alur MVT ringkas

1. **Baca catatan:** Browser mengirim `GET /catatan/<uuid>/` → `articles.views.post_detail` memeriksa `can_read_note`, memuat `StudyPost` + relasi (`select_related`/`prefetch_related`), merender Markdown + transclusion (`render_markdown_with_embeds`), mengelompokkan diskusi bagian/kode/PDF via `forums.discussions`, lalu merender `articles/detail.html`.
2. **Simpan/terbitkan catatan:** Browser mengirim `POST /upload/` atau `/catatan/<uuid>/edit/` + CSRF → `StudyPostForm` memvalidasi input & berkas PDF → `save_note` (dalam `@transaction.atomic`) memeriksa konflik revisi, membuat/mencocokkan `Course`, `Topic`, `Lecturer`, `Tag`, menyinkronkan `ArticleImage` & `NoteFile`, lalu redirect ke halaman detail/edit.

## 8. Kriteria penerimaan & verifikasi

1. **Autentikasi:** Uji akun lokal, registrasi, logout `POST`, login SSO via `CatetPacilCASBackend`, isolasi tabrakan username (`-sso`), dan penolakan tiket tidak valid.
2. **Catatan & editor:** Uji artikel Markdown, PDF hingga 50 MB, autosave konflik `409`, combobox auto-create (mata kuliah, topik, dosen, tag) tanpa kebocoran draf, penyematan catatan/heading + proteksi siklus + pratinjau inline, serta sanitasi XSS.
3. **Diskusi & moderasi:** Uji diskusi bagian, diskusi baris kode, diskusi PDF, tampilan berdampingan, saran edit (terima/tolak/tarik/konflik), forum + bounty + voting, pencarian global/fuzzy, halaman error `400`/`403`/`404`/`500`, dan panel admin `django-unfold`.

```sh
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
npm run build
```
