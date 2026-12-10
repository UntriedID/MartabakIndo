# Alur Data, Logika Bisnis, & Referensi Endpoint CatetPacil

Dokumen ini menjelaskan secara granular bagaimana data bergerak dari browser → URL router → view → validasi/ORM/perender → template/JSON response → modul frontend TypeScript.

---

## 1. Inventaris Lengkap Rute & Endpoint HTTP

### 1.1 `config/urls.py` & `core/urls.py`

| Path | Nama URL | Metode | Akses | Fungsi |
| --- | --- | --- | --- | --- |
| `/admin/` | `admin:index` | GET/POST | Staff | Django Admin dengan tema **django-unfold** (`CAS_ADMIN_REDIRECT = False`). |
| `/accounts/login` | `cas_ng_login` | GET | Publik | Callback login CAS v2 (`django_cas_ng.views.LoginView`). |
| `/accounts/logout` | `cas_ng_logout` | GET | Login | Callback logout CAS v2 (`django_cas_ng.views.LogoutView`). |
| `/` | `core:home` (`articles:home`) | GET | Publik | Beranda: search bar fuzzy langsung, catatan terbaru, dan forum terbaru. |
| `/favicon.ico` | `core:favicon` | GET | Publik | Redirect `302` ke `articles/images/favicon.png`. |
| `/cari/` | `core:search` | GET | Publik | Halaman hasil pencarian global (`?q=...&scope=all|notes|forum&page=...`). |
| `/cari/api/` | `core:search_preview` | GET | Publik | JSON pratinjau cepat pencarian (exact + fuzzy) untuk beranda & dialog global. |

### 1.2 `accounts/urls.py` (prefix `/akun/`)

| Path | Nama URL | Metode | Akses | Fungsi |
| --- | --- | --- | --- | --- |
| `/akun/masuk/` | `account_login` | GET/POST | Publik | Dual login (akun Django mandiri + tombol SSO UI). |
| `/akun/daftar/` | `account_signup` | GET/POST | Publik | Registrasi akun CatetPacil mandiri. |
| `/akun/keluar/` | `account_logout` | POST | Login | Logout CSRF-protected; sesi CAS diteruskan ke `cas_ng_logout`. |
| `/akun/profil/` | `account_profile` | GET/POST | Login | Kelola profil pengguna. |
| `/akun/kata-sandi/` | `account_password_change` | GET/POST | Akun mandiri | Ubah kata sandi (ditolak untuk akun SSO yang memakai password unusable). |

### 1.3 `articles/urls.py`

| Path | Nama URL | Metode | Akses | Fungsi |
| --- | --- | --- | --- | --- |
| `/jelajahi/` | `articles:list` | GET | Publik | Eksplorasi & filter multi-tag, mata kuliah, topik, semester, dosen, jenis, tahun, rating, urutkan. |
| `/jelajahi/tag/` | `articles:public_tag_search` | GET | Publik | JSON saran tag dari catatan publik. |
| `/jelajahi/mata-kuliah/` | `articles:public_course_search` | GET | Publik | JSON saran mata kuliah dari catatan publik. |
| `/jelajahi/topik/` | `articles:public_topic_search` | GET | Publik | JSON saran topik dari catatan publik. |
| `/jelajahi/dosen/` | `articles:public_lecturer_search` | GET | Publik | JSON saran dosen dari catatan publik. |
| `/dashboard/` | `articles:dashboard` | GET | Login | Manajemen draf, catatan terbit, simpanan, koleksi, notifikasi, statistik. |
| `/upload/` | `articles:create` | GET/POST | Login | Wizard 3 langkah unggah PDF atau tulis artikel Markdown. |
| `/upload/tag/` | `articles:tag_search` | GET | Login | JSON saran tag (catatan publik). |
| `/upload/mata-kuliah/` | `articles:course_search` | GET | Login | JSON saran mata kuliah (catatan publik + katalog admin, tanpa draf). |
| `/upload/topik/` | `articles:topic_search` | GET | Login | JSON saran topik (catatan publik + katalog admin, tanpa draf). |
| `/upload/dosen/` | `articles:lecturer_search` | GET | Login | JSON saran dosen (catatan publik + katalog admin, tanpa draf). |
| `/upload/pratinjau/` | `articles:preview_article` | POST | Login | Render HTML ter-sanitasi untuk pratinjau Markdown + transclusion. |
| `/upload/pratinjau-latex/` | `articles:preview_inline_latex` | POST | Login | Render JSON `{html, has_math}` untuk pratinjau LaTeX sebaris `$...$`. |
| `/upload/gambar/` | `articles:upload_image` | POST | Login | Validasi Pillow, konversi WebP, simpan `ArticleImage`, kembalikan URL aman. |
| `/gambar/<uuid:image_id>/` | `articles:image` | GET | Sesuai izin catatan | Menyajikan berkas `ArticleImage` setelah cek `can_read_note`. |
| `/catatan/api/sematkan/` | `articles:embed_note_search` | GET | Publik | JSON pencarian catatan publik untuk picker embed & panel berdampingan. |
| `/catatan/api/sematkan/pratinjau/` | `articles:embed_note_preview` | POST | Login | JSON `{count, html, items}` pratinjau transclusion `![[...]]` untuk editor Milkdown. |
| `/catatan/api/sematkan/<uuid:public_id>/` | `articles:embed_note_content` | GET | Sesuai `can_read_note` | JSON isi catatan / potongan heading (`?bagian=<anchor>`) + daftar heading + berkas PDF. |
| `/catatan/api/sematkan/<uuid:public_id>/bagian/` | `articles:embed_note_sections` | GET | Sesuai `can_read_note` | JSON daftar heading (`anchor`, `title`, `level: int`) catatan target. |
| `/catatan/<uuid:public_id>/` | `articles:detail` | GET/POST | Sesuai `can_read_note` | Halaman baca catatan (artikel/PDF), tampilan berdampingan (`?side=1&embed=...&bagian=...&embed_page=...`), rating, bookmark, koleksi, laporan. |
| `/catatan/<uuid:public_id>/edit/` | `articles:edit` | GET/POST | Pemilik / staff | Edit catatan dengan proteksi revisi `edit_revision`. |
| `/catatan/<uuid:public_id>/hapus/` | `articles:delete` | POST | Pemilik / staff | Hapus catatan. |
| `/catatan/<uuid:public_id>/autosave/` | `articles:autosave` | POST | Pemilik / staff (draf) | Simpan draf otomatis dengan cek revisi (`409` jika bentrok). |
| `/catatan/<uuid:public_id>/dilihat/` | `articles:record_view` | POST | Publik (catatan terbit) | Inkremen `view_count` (1x non-blocking via `fetch`). |
| `/catatan/<uuid:public_id>/pratinjau/<uuid:file_id>/` | `articles:preview` | GET | Sesuai `can_read_note` | Stream PDF inline (`X-Frame-Options: SAMEORIGIN`). |
| `/catatan/<uuid:public_id>/unduh/<uuid:file_id>/` | `articles:download` | POST | Sesuai `can_read_note` | Inkremen `download_count` + unduh berkas PDF. |
| `/catatan/<uuid:public_id>/saran/` | `articles:suggestion_list` | GET | Sesuai hak baca | Daftar saran edit untuk artikel Markdown. |
| `/catatan/<uuid:public_id>/bagian/<heading_anchor>/saran/buat/` | `articles:suggestion_create` | GET/POST | Login (catatan terbit) | Buat saran edit untuk satu bagian heading. |
| `/catatan/<uuid:public_id>/saran/<uuid:suggestion_id>/` | `articles:suggestion_detail` | GET/POST | Pengusul / pemilik / staff | Tinjau diff, terima (apply atomik), tolak, atau tarik saran. |
| `/dashboard/collections/...` | `articles:collection_*` | POST/GET | Pemilik | Buat, lihat, ubah nama, hapus koleksi, dan keluarkan catatan dari folder. |
| `/dashboard/notifikasi/...` | `articles:notification_read*` | POST | Pemilik | Tandai satu atau semua notifikasi sudah dibaca (+ redirect aman opsional). |

### 1.4 `forums/urls.py`

| Path | Nama URL | Metode | Akses | Fungsi |
| --- | --- | --- | --- | --- |
| `/forum/` | `forums:list` | GET | Publik | Daftar topik forum (search + sort: `latest`, `top`, `active`). |
| `/forum/bounty/` | `forums:bounties` | GET | Publik | Papan bounty permintaan catatan. |
| `/forum/buat/` | `forums:create` | GET/POST | Login | Buat topik forum atau bounty (`?bounty=1`) dengan pemilih catatan terkait. |
| `/forum/api/catatan-terkait/` | `forums:related_note_search` | GET | Login | JSON pencarian catatan publik untuk kolom **Catatan terkait**. |
| `/forum/<uuid:public_id>/` | `forums:detail` | GET | Sesuai `can_read_thread` | Detail topik forum, balasan, vote, diskusi per bagian, kiriman bounty. |
| `/forum/<uuid:public_id>/edit/` & `/hapus/` | `forums:edit`, `forums:delete` | GET/POST / POST | Pemilik / staff | Edit & hapus topik. |
| `/forum/<uuid:public_id>/vote/` | `forums:vote` | POST | Login | Toggle upvote (`+1`) / downvote (`-1`) topik; mendukung JSON (AJAX) & redirect. |
| `/forum/<uuid:public_id>/balas/` | `forums:reply` | GET/POST | Login | Buat balasan (mendukung `article_inline_reply=1` dari halaman catatan). |
| `/forum/balasan/<uuid:public_id>/vote/` | `forums:reply_vote` | POST | Login | Toggle upvote / downvote balasan. |
| `/forum/balasan/<uuid:public_id>/edit/` & `/hapus/` | `forums:reply_edit`, `forums:reply_delete` | GET/POST / POST | Pemilik / staff | Edit & hapus balasan. |
| `/forum/<uuid:public_id>/bounty/kirim/` & `/<uuid:submission_id>/` | `forums:bounty_submit`, `forums:bounty_review` | POST | Login / pembuat bounty & staff | Kirim catatan publik milik sendiri ke bounty & tinjau (`accepted`/`declined`). |
| `/catatan/<uuid:public_id>/komentar/...` | `forums:add_comment`, `comment_edit`, `comment_delete` | POST / GET+POST | Login / pemilik & staff | Komentar umum catatan (bersarang 1 level). |
| `/catatan/<uuid:public_id>/bagian/<heading_anchor>/topik/buat/` | `forums:section_create` | GET/POST | Login (catatan terbit) | Buat topik diskusi tertaut pada heading artikel. |
| `/catatan/<uuid:public_id>/pdf/topik/buat/` | `forums:pdf_thread_create` | POST | Login (catatan terbit) | Buat topik diskusi tertaut pada halaman/bagian PDF. |
| `/catatan/<uuid:public_id>/kode/topik/buat/` | `forums:code_line_create` | POST | Login (catatan terbit) | Buat topik diskusi tertaut pada blok kode & rentang baris (`code_line_start..code_line_end`). |
| `/forum/unggah/gambar/` & `/forum/gambar/<uuid:image_id>/` | `forums:upload_image`, `forums:image` | POST / GET | Login / sesuai izin | Unggah & sajikan `ForumImage` WebP. |

---

## 2. Pipeline Pemrosesan Data Inti

### 2.1 Pipeline Rendering Markdown, LaTeX, Kode, & Sanitasi (`articles/markdown.py`)

```mermaid
flowchart LR
    A["Sumber Markdown mentah"] --> B["markdown-it-py (GFM + footnote + tasklists + texmath)"]
    B --> C["_heading_tokens(): anchor unik, source_start/source_end, subtree_end"]
    B --> D["Pygments: sorot sintaks (.tok-*) kecuali bahasa mermaid"]
    B --> E["latex2mathml: $...$ & $$...$$ menjadi MathML"]
    C --> F["Renderer HTML"]
    D --> F
    E --> F
    F --> G["nh3 SANITIZER (tag/atribut allowlist ketat, HTML mentah dibuang)"]
    G --> H["resolve_note_transclusions(): ekspansi ![[...]]"]
    H --> I["Template Django (mark_safe) → Browser"]
    I --> J["frontend/reader.ts: Mermaid via Pele + DOMPurify, nomor baris kode, pasang diskusi inline"]
```

- **Keamanan HTML:** `PARSER` menonaktifkan HTML mentah (`html=False`), lalu seluruh keluaran disaring oleh `nh3.Cleaner` (`SANITIZER`) dengan daftar putih tag HTML + elemen MathML (`math`, `mrow`, `mi`, `mn`, `mo`, `mfrac`, `msup`, dll.) dan atribut aman saja.
- **Inline LaTeX di luar Markdown (`render_inline_latex`):** Digunakan pada judul catatan, ringkasan, judul topik forum, alasan saran edit, dan komentar. Menggunakan `INLINE_MATH_SANITIZER`, batas `MAX_INLINE_LATEX_LENGTH`, serta mendukung pratinjau langsung via `POST /upload/pratinjau-latex/`.
- **Dua batas slice heading:**
  - `source_start .. source_end`: berhenti sebelum heading berikutnya dari level mana pun — dipakai oleh **Saran edit** (`section_source`) agar menyunting `## Bab 1` tidak menghapus `### Subbagian 1.1`.
  - `source_start .. subtree_end`: berhenti sebelum heading berikutnya dengan level setara atau lebih tinggi (`<= level`) — dipakai oleh **penyematan heading** (`heading_embed_source`) sehingga menyematkan `## Bab 1` ikut menyertakan semua `###` di bawahnya.

---

### 2.2 Pipeline Penyematan Catatan ala Obsidian & Pratinjau Inline Milkdown

- **Sintaks yang didukung:**
  - Berbasis UUID stabil (dihasilkan picker): `![[note:<uuid>]]`, `![[note:<uuid>#<anchor>|Label]]`.
  - Berbasis judul manual: `![[Judul Catatan]]`, `![[Judul Catatan#Nama Heading]]`, atau slug singkat tanpa prefix `bagian-` (`![[Judul Catatan#contoh-coin-change]]`).
  - Bentuk ter-escape oleh serializer Milkdown (`!\[\[...\]\]`) di-unescape otomatis oleh parser CommonMark sebelum pencocokan `TRANSCLUSION_PARAGRAPH`.
- **Aturan keamanan & batas (`articles/embeds.py`):**
  - `MAX_EMBED_DEPTH = 2` dan `MAX_EMBEDS_PER_DOC = 10`.
  - `visited_ids` melacak `host_note_id` dan setiap target yang sudah dirender untuk memutus siklus (`A → B → A` atau *self-embed*).
  - Setiap catatan target diverifikasi dengan `can_read_note(viewer, target)`. Jika privat/tidak ada, dirender kartu fallback generik tanpa membocorkan judul maupun isi.
  - Token `![[...]]` di dalam *fenced code block* tetap ditampilkan sebagai teks kode literal.
- **Pratinjau di dua tempat saat authoring:**
  1. **Dialog picker (`Sisipkan → Sematkan catatan`):** `frontend/editor/transclusion.ts` memanggil `embed_note_search` → `embed_note_sections` → `embed_note_content` (`?bagian=<anchor>`) untuk menampilkan pratinjau konten catatan penuh atau heading spesifik sebelum disisipkan.
  2. **Inline Live Preview di dalam Milkdown:** `frontend/editor/inline-embed-plugin.ts` (plugin ProseMirror `$prose`) memindai paragraf `![[...]]` top-level, memanggil `POST /catatan/api/sematkan/pratinjau/` (mengembalikan `items: [{token, html}]`), lalu merender kartu pratinjau langsung sebagai `Decoration.widget` ber-key stabil dengan cache per token. Saat kursor di luar paragraf, sintaks mentah terlipat (`is-collapsed`); klik **Edit** (atau arahkan kursor panah ke baris tersebut) membuka sintaks mentah (`is-editing`), dan klik **Hapus** menghapus blok dalam satu transaksi undoable. Aturan CSS di `frontend/editor/editor.pcss` mengisolasi widget dari reset `white-space: break-spaces` dan `padding: 0` bawaan Milkdown Crepe.

---

### 2.3 Pipeline Upload, Validasi, Autosave, & Auto-Create Katalog

1. **Validasi formulir (`articles/forms.py` & `articles/validators.py`):**
   - Judul maks. `25` kata (`MAX_TITLE_WORDS`), ringkasan maks. `450` kata (`MAX_SUMMARY_WORDS`), isi Markdown maks. `200.000` karakter (`MAX_MARKDOWN_LENGTH`).
   - PDF: ekstensi `.pdf`, ukuran maks. `50 MB` per berkas (`MAX_NOTE_FILE_SIZE`), dan pemeriksaan *magic bytes* `%PDF-` pada 1024 byte pertama.
   - Gambar inline (`articles/images.py` & `forums/images.py`): JPEG/PNG/WebP statis maks. `5 MB`, divalidasi & di-reencode ke WebP melalui Pillow. Gambar yang tidak terpasang lebih dari 7 hari dibersihkan saat pengunggah mengunggah gambar baru.
   - Semester: `SemesterNumberField` menerima bilangan bulat opsional dan mempertahankan teks semester lama (`legacy_semester`) bila pengguna tidak mengubahnya. Jika pengguna memilih `Course` yang punya `Semester` dan kolom semester dibiarkan kosong, `StudyPostForm.clean()` mengisinya otomatis.
2. **Auto-create katalog (`articles/views.py` `save_note`):**
   - **Mata kuliah (`course_text`):** Memisahkan format opsional `KODE · Nama` → mencocokkan case-insensitive di `Course` → jika belum ada, membuat `Course` baru (dan `Semester` jika nomor semester bulat `1..20`).
   - **Topik (`subject`):** Mencocokkan `Topic.objects.filter(name__iexact=...)` → jika belum ada, membuat `Topic` baru, mengisi `post.topic` dan menyinkronkan `post.subject`.
   - **Dosen (`lecturer`):** Mencocokkan `Lecturer.objects.filter(name__iexact=...)` → jika belum ada, membuat `Lecturer` baru, mengisi `post.lecturer_profile` dan menyinkronkan `post.lecturer`.
   - **Tag (`tags_text`):** Memisahkan berdasarkan koma, membersihkan `#`, mencocokkan/membuat `Tag` dengan slug unik, lalu `post.tags.set(...)`.
   - **Privasi saran:** Endpoint `/jelajahi/...` hanya mengembalikan entri yang terpakai pada catatan `PUBLISHED`; endpoint `/upload/...` mengembalikan entri pada catatan `PUBLISHED` ditambah katalog admin tanpa catatan (`notes__isnull=True`), sehingga data draf privat tidak pernah bocor ke pengguna lain.
3. **Autosave & Revisi:** Draf mengirim `POST /catatan/<uuid>/autosave/` dengan `revision = post.updated_at.isoformat()`. Jika `updated_at` di DB berbeda, server mengembalikan `409 Conflict` agar perubahan terbaru tidak tertimpa.

---

### 2.4 Pipeline Diskusi Inline (Bagian, Baris Kode, & PDF) + Voting

- **Diskusi per bagian artikel (`forums/discussions.py` `article_thread_panels`):**
  - Saat dibuat, server menyimpan `heading_anchor`, `heading_title`, dan `heading_fingerprint` (SHA-256 isi bagian jika ada judul berulang).
  - Saat halaman artikel dimuat, `resolve_heading` menambatkan thread ke heading yang cocok; jika heading sudah dihapus/diubah hingga tak dikenali, thread otomatis muncul di **Bagian sebelumnya** (`previous_section_threads`) sehingga tidak ada diskusi yang hilang.
  - `frontend/reader.ts` memindahkan container `[data-inline-heading]` tepat di bawah elemen heading terkait (melewati heading di dalam `[data-note-transclusion]`).
- **Diskusi baris & rentang kode (`article_code_thread_panels` + `frontend/reader.ts`):**
  - `markdown_code_blocks` memberi indeks 1-based pada setiap blok kode non-Mermaid beserta daftar baris dan `fingerprint` SHA-256.
  - `frontend/reader.ts` membungkus `<pre><code>` (di luar `[data-note-transclusion]`) menjadi `.code-block-shell` dengan tombol nomor baris (klik untuk 1 baris, `Shift+klik` untuk rentang baris) dan tombol **Salin**.
  - Thread kode dikelompokkan berdasarkan `(block_index, line_end)` dengan resolusi prioritas: cocokkan `code_block_fingerprint` dulu → fallback ke `code_block_index` jika baris masih dalam batas → jika gagal, pindah ke **Bagian sebelumnya** beserta cuplikan `code_excerpt` tersimpan.
  - Semua thread dalam satu grup dirender sebagai kartu `.discussion-card` terpisah di dalam kontainer `.code-line-discussion` / `.article-section-discussion`.
- **Diskusi PDF & Ruang Baca Berdampingan (`pdf_thread_panels` + `frontend/pdf-workspace.ts`):**
  - Catatan PDF selalu terbuka dalam tata letak berdampingan (viewer PDF di kiri, panel **Diskusi PDF** & **Sematkan catatan** di kanan). Artikel Markdown juga mendukung tombol **Tampilan berdampingan** (`?side=1` atau `?embed=<uuid>`).
  - Lompat halaman PDF memakai `replacePdfIframe` (mengganti elemen `<iframe>` baru dengan `#page=N`) agar browser berbasis Chromium selalu berpindah halaman saat hash berubah.
- **Voting Reddit-style (`forums/views.py` `vote_thread`, `vote_reply` + `frontend/votes.ts`):**
  - `POST` dengan `value` (`1` atau `-1`): klik ulang nilai yang sama membatalkan vote (hapus baris `ThreadVote`/`ReplyVote`), klik nilai berlawanan memperbarui vote secara atomik, lalu mengembalikan JSON `{score, user_vote}` untuk pembaruan instan tanpa reload (atau redirect jika tanpa JS).

---

### 2.5 Pipeline Pencarian Global & Fuzzy (`core/views.py`, `core/fuzzy.py`, `articles/search.py`, `forums/search.py`)

1. **Pencarian eksak (SQL):** `articles/search.py` (`note_matches`) mencocokkan `title`, `summary`, `content`, `subject`, `topic__name`, `lecturer`, `lecturer_profile__name`, `course__name`, `course__code`, dan `tags__name`. `forums/search.py` mencocokkan `title`, `body`, `note__title`, dan `replies__body` pada `readable_threads(None)` (hanya data publik).
2. **Pencarian fuzzy judul (`core/fuzzy.py`):**
   - Aktif untuk kueri dengan minimal 4 karakter alfanumerik.
   - Memecah kata kueri menjadi bigram 2 karakter (maks. 12 fragmen unik) dan menghitung kecocokan fragmen (termasuk pasangan huruf terbalik untuk typo transposisi seperti `alajbar` → `aljabar`) langsung di SQL untuk mengambil maks. `FUZZY_CANDIDATES = 80` kandidat teratas.
   - Menghitung skor kesamaan dengan `difflib.SequenceMatcher` (tanpa autojunk) pada jendela frasa judul; kandidat dengan skor `>= MIN_SIMILARITY (0.75)` diurutkan dari skor tertinggi.
3. **Penggabungan hasil (`/cari/api/`):** Hasil eksak (maks. `SEARCH_PREVIEW_LIMIT = 4` per kategori) selalu didahulukan, lalu sisa slot diisi hasil fuzzy yang belum muncul di hasil eksak.

---

### 2.6 Autentikasi, Isolasi SSO UI, & Matriks Visibilitas

- **Autentikasi ganda (`accounts/backends.py`):**
  - `ModelBackend` menangani login lokal (`/akun/masuk/`).
  - `CatetPacilCASBackend` (mewarisi `django_cas_ng.backends.CASBackend`) memverifikasi tiket CAS v2, mencari `CASIdentity(subject=username)`, dan jika `CAS_CREATE_USER = True` serta belum terdaftar, membuat akun Django baru ber-password unusable dengan `_allocate_sso_username()` (menambahkan akhiran `-sso`, `-sso-2`, dst. bila username lokal sudah dipakai) dalam satu transaksi atomik. Akun lokal dan akun SSO **tidak pernah digabung** berdasarkan username atau email.
- **Visibilitas konten (`articles/permissions.py` & `forums/discussions.py`):**
  - `can_read_note(user, note)`: `True` jika `note.status == PUBLISHED`, atau `user` adalah `note.author` (untuk `DRAFT`/`HIDDEN`), atau `user.is_staff`.
  - `readable_threads(user)`: topik mandiri selalu publik; topik diskusi catatan (heading, PDF, maupun baris kode) hanya terlihat jika `note` memenuhi `readable_notes(user)`.

---

## 3. Arsitektur Build & Modul Frontend (`frontend/`)

Pipeline `npm run build` menjalankan `tsc --noEmit` (TypeScript strict), memproses Tailwind v4 + `postcss-nesting` via plugin PostCSS, lalu mem-bundle dengan `esbuild` (`splitting: true`, `format: "esm"`, `minify: true`) plus varian `.br` (Brotli) dan `.gz` (gzip) ke `articles/static/articles/assets/` (diabaikan Git).

| Entry Point (`scripts/build-frontend.mjs`) | Modul Terkait | Tanggung Jawab |
| --- | --- | --- |
| `frontend/theme.ts` | — | Sinkron dimuat di `<head>` (anti-FOUC) untuk tema `system`, `light`, `dark`, `mocha` via `localStorage("catetpacil-theme")` + popover pengalih tema. |
| `frontend/site.ts` | `styles/site.pcss`, `global-search.ts`, `home-search.ts`, `inline-latex-preview.ts`, `votes.ts`, `upload/tags.ts`, `upload/combo.ts`, `form.ts` | Font Inter Variable & FiraCode Nerd Font Mono (ligatures aktif), navigasi responsif, pencarian global & beranda, pratinjau LaTeX sebaris, vote AJAX, multi-tag & combobox filter di `/jelajahi/`. |
| `frontend/article.ts` | `reader.ts`, `pdf-workspace.ts` (lazy) | Pencatatan view (`POST`), rating bintang, balasan komentar, salin tautan, ruang baca berdampingan, lompat halaman PDF, dan penyematan catatan berdampingan. |
| `frontend/reader.ts` | `diagram.ts` (lazy Pele + DOMPurify) | Render Mermaid, penempatan diskusi heading, konstruksi blok kode bernomor baris + pemilihan rentang `Shift+klik`, dan highlight anchor hash `#topik-...` / `#kode-...`. |
| `frontend/upload/index.ts` | `styles/upload.pcss`, `wizard.ts`, `combo.ts`, `tags.ts`, `files.ts`, `writing.ts`, `autosave.ts` | Wizard 3 langkah, combobox mata kuliah/topik/dosen + multi-tag, unggah & urutkan PDF, toolbar fallback textarea, dan autosave draf. |
| `frontend/editor/index.ts` | `editor.pcss`, `commands.ts`, `contents.ts`, `images.ts`, `preview.ts`, `transclusion.ts`, `inline-embed-plugin.ts` | Milkdown Crepe (toolbar, slash menu `/`, tabel, daftar tugas, catatan kaki, LaTeX, CodeMirror + Mermaid), dialog picker sematkan catatan + pratinjau heading, serta pratinjau embed inline di dalam editor. |
| `frontend/related-note-picker.ts` | `search-suggestions.ts` | Pemilih catatan terkait pada formulir buat/edit topik forum. |
