# Skema Database & Relasi ORM CatetPacil

Dokumen ini merinci seluruh model Django, kolom, relasi antar-tabel, constraint, indeks database, urutan migrasi, dan pola query ORM pada kondisi aktual repositori (`accounts`, `articles`, dan `forums`).

---

## 1. Diagram Entity-Relationship (ERD)

```mermaid
erDiagram
    AUTH_USER ||--o| CASIdentity : "cas_identity"
    AUTH_USER ||--o{ StudyPost : "study_posts"
    AUTH_USER ||--o{ EditSuggestion : "edit_suggestions"
    AUTH_USER ||--o{ EditSuggestion : "reviewed_edit_suggestions"
    AUTH_USER ||--o{ ArticleImage : "uploads"
    AUTH_USER ||--o{ Rating : "note_ratings"
    AUTH_USER ||--o{ Bookmark : "note_bookmarks"
    AUTH_USER ||--o{ Collection : "note_collections"
    AUTH_USER ||--o{ Report : "note_reports"
    AUTH_USER ||--o{ Notification : "notifications"
    AUTH_USER ||--o{ Comment : "note_comments"
    AUTH_USER ||--o{ Thread : "authored"
    AUTH_USER ||--o{ Reply : "authored"
    AUTH_USER ||--o{ ForumImage : "uploads"
    AUTH_USER ||--o{ ThreadVote : "thread_votes"
    AUTH_USER ||--o{ ReplyVote : "reply_votes"

    Semester ||--o{ Course : "courses"
    Course ||--o{ StudyPost : "notes"
    Topic ||--o{ StudyPost : "notes"
    Lecturer ||--o{ StudyPost : "notes"
    StudyPost }o--o{ Tag : "tags / notes"

    StudyPost ||--o{ NoteFile : "files"
    StudyPost ||--o{ ArticleImage : "inline_images"
    StudyPost ||--o{ EditSuggestion : "edit_suggestions"
    StudyPost ||--o{ Rating : "ratings"
    StudyPost ||--o{ Bookmark : "bookmarks"
    StudyPost ||--o{ CollectionItem : "collection_items"
    Collection ||--o{ CollectionItem : "items"
    StudyPost ||--o{ Report : "reports"
    StudyPost ||--o{ Notification : "notifications"
    StudyPost ||--o{ Comment : "comments"
    Comment ||--o{ Comment : "replies"

    StudyPost ||--o{ Thread : "thread_set"
    NoteFile ||--o{ Thread : "threads"
    Thread ||--o{ Reply : "replies"
    Thread ||--o{ BountySubmission : "submissions"
    StudyPost ||--o{ BountySubmission : "bounty_entries"
    Thread ||--o{ ForumImage : "inline_images"
    Reply ||--o{ ForumImage : "inline_images"
    Thread ||--o{ ThreadVote : "votes"
    Reply ||--o{ ReplyVote : "votes"
```

---

## 2. Konvensi Identitas & Relasi

- **Primary key vs. Public URL ID:** Relasi internal memakai integer PK (`id`) bawaan Django untuk performa `JOIN`, sedangkan URL publik memakai `public_id = UUIDField(default=uuid4, unique=True, editable=False)` pada `StudyPost`, `EditSuggestion`, `NoteFile`, `Collection`, `Comment`, `Thread`, `Reply`, dan `BountySubmission` (serta `id = UUIDField(primary_key=True)` pada `ArticleImage` dan `ForumImage`).
- **Referensi User:** Semua relasi pengguna merujuk `settings.AUTH_USER_MODEL` (bukan impor langsung kelas `User`).
- **Batasan impor antar-app:** `core` dan `accounts` tidak mengimpor model `articles` maupun `forums` di tingkat modul. Relasi dari `forums` ke `articles` memakai string referensi (`"articles.StudyPost"`, `"articles.NoteFile"`).
- **Database engine:** SQLite (`db.sqlite3`) untuk pengembangan lokal, atau PostgreSQL melalui variabel `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, dan `DB_PORT` di `.env`.

---

## 3. Spesifikasi Model per Aplikasi

### 3.1 Aplikasi `accounts` (`accounts/models.py`)

#### `CASIdentity`
Memetakan identitas SSO UI (CAS v2 `subject`) secara eksklusif ke satu akun Django agar tidak pernah bertabrakan dengan akun mandiri yang memiliki username/email sama.

| Kolom | Tipe | Aturan & Relasi | Keterangan |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | PK | — |
| `subject` | `CharField(255)` | `unique=True` | Username/subject CAS UI terverifikasi |
| `user` | `OneToOneField` | `AUTH_USER_MODEL`, `CASCADE`, `related_name="cas_identity"` | Akun Django khusus SSO (`set_unusable_password()`) |
| `created_at` | `DateTimeField` | `auto_now_add=True` | — |
| `updated_at` | `DateTimeField` | `auto_now=True` | — |

---

### 3.2 Aplikasi `articles` (`articles/models.py`)

#### `Semester`
Katalog nomor semester (digunakan oleh `Course` dan dibuat otomatis saat pengguna memasukkan nomor semester bulat `1..20` bersamaan dengan mata kuliah baru).

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | PK | — |
| `number` | `PositiveSmallIntegerField` | `unique=True` | Nomor semester (urut naik) |
| `name` | `CharField(40)` | `blank=True` | Label kustom opsional; `__str__` fallback ke `"Semester {number}"` |

#### `Course`
Katalog mata kuliah (dapat diisi lewat Django Unfold Admin atau dibuat otomatis dari combobox **Mata kuliah** pada formulir upload/edit catatan).

| Kolom | Tipe | Aturan & Relasi | Keterangan |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | PK | — |
| `semester` | `ForeignKey` | `Semester`, `SET_NULL`, `null=True, blank=True`, `related_name="courses"` | Opsional (mendukung mata kuliah pilihan lintas semester) |
| `code` | `CharField(20)` | `blank=True` | Kode mata kuliah opsional, mis. `CSGE602040` |
| `name` | `CharField(120)` | wajib | Nama mata kuliah |

- **Constraints:**
  - `unique_course_per_semester`: unik `(semester, name)` saat `semester__isnull=False`.
  - `unique_course_without_semester`: unik `(name,)` saat `semester__isnull=True`.
- **Properti:** `display_name` mengembalikan `"{code} · {name}"` bila `code` terisi, atau `name` saja.

#### `Topic`
Katalog topik mata kuliah yang terisi otomatis dari combobox **Topik mata kuliah** atau dikelola lewat Unfold Admin.

| Kolom | Tipe | Aturan |
| --- | --- | --- |
| `id` | `BigAutoField` | PK |
| `name` | `CharField(100)` | `unique=True` |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

#### `Lecturer`
Katalog dosen pengampu yang terisi otomatis dari combobox **Dosen pengampu** atau dikelola lewat Unfold Admin.

| Kolom | Tipe | Aturan |
| --- | --- | --- |
| `id` | `BigAutoField` | PK |
| `name` | `CharField(120)` | `unique=True` |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

#### `Tag`
Katalog tag multi-pilih untuk kategorisasi catatan.

| Kolom | Tipe | Aturan |
| --- | --- | --- |
| `id` | `BigAutoField` | PK |
| `name` | `CharField(40)` | `unique=True` |
| `slug` | `SlugField` | `unique=True` |

#### `StudyPost`
Model inti untuk catatan kuliah (artikel Markdown, artikel format lama, dan catatan PDF).

| Kolom | Tipe | Aturan & Relasi | Keterangan |
| --- | --- | --- | --- |
| `id` | `BigAutoField` | PK | — |
| `public_id` | `UUIDField` | `default=uuid4, unique=True, editable=False` | Identitas URL `/catatan/<uuid>/` |
| `author` | `ForeignKey` | `AUTH_USER_MODEL`, `CASCADE`, `related_name="study_posts"` | Pembuat catatan |
| `title` | `TextField` | wajib (validasi form maks. 25 kata) | Mendukung LaTeX sebaris `$...$` |
| `post_type` | `CharField(20)` | choices: `pdf`, `article` (default `article`) | Jenis catatan |
| `course` | `ForeignKey` | `Course`, `SET_NULL`, `null=True, blank=True`, `related_name="notes"` | Relasi ke katalog mata kuliah |
| `topic` | `ForeignKey` | `Topic`, `SET_NULL`, `null=True, blank=True`, `related_name="notes"` | Relasi ke katalog topik |
| `subject` | `CharField(100)` | `blank=True` | Disinkronkan dengan `topic.name` + mempertahankan data lama |
| `semester` | `CharField(80)` | `blank=True` | Menyimpan bilangan bulat string (atau teks semester lama seperti `"Semester 3-4"`) |
| `academic_year` | `CharField(20)` | `blank=True` | Contoh: `"2026/2027"` |
| `lecturer_profile` | `ForeignKey` | `Lecturer`, `SET_NULL`, `null=True, blank=True`, `related_name="notes"` | Relasi ke katalog dosen |
| `lecturer` | `CharField(120)` | `blank=True` | Disinkronkan dengan `lecturer_profile.name` + kompatibilitas data lama |
| `summary` | `TextField` | `blank=True` (validasi form maks. 450 kata) | Ringkasan singkat; mendukung LaTeX sebaris |
| `content` | `TextField` | `blank=True` (maks. 200.000 karakter untuk Markdown) | Sumber Markdown atau teks format lama |
| `content_format` | `CharField(8)` | choices: `legacy`, `markdown` (default `markdown`) | Menentukan editor & perender yang dipakai |
| `tags` | `ManyToManyField` | `Tag`, `blank=True`, `related_name="notes"` | Multi-tag |
| `status` | `CharField(20)` | choices: `draft`, `published`, `hidden` (default `draft`) | Kontrol visibilitas & moderasi |
| `view_count` | `PositiveIntegerField` | `default=0` | Diinkremen atomik via `F("view_count") + 1` |
| `download_count` | `PositiveIntegerField` | `default=0` | Diinkremen atomik saat unduh PDF |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` | `updated_at` juga menjadi token revisi *optimistic concurrency* |

- **Indeks:** `studypost_status_created_idx (status, -created_at)`, `studypost_status_course_idx (status, course)`.
- **Ordering default:** `("-updated_at", "-created_at")`.
- **Properti:** `course_label` (`course.display_name` → fallback `topic_label`), `topic_label` (`topic.name` → fallback `subject`), `lecturer_label` (`lecturer_profile.name` → fallback `lecturer`), `average_rating`.

#### `NoteFile`
Berkas PDF lampiran milik `StudyPost`.

| Kolom | Tipe | Aturan & Relasi |
| --- | --- | --- |
| `public_id` | `UUIDField` | `default=uuid4, unique=True, editable=False` |
| `note` | `ForeignKey` | `StudyPost`, `CASCADE`, `related_name="files"` |
| `file` | `FileField` | `upload_to=notes/<note_id>/<filename>` |
| `original_name` | `CharField(255)` | Nama berkas asli |
| `position` | `PositiveSmallIntegerField` | `default=0`; urutan tampilan (`ordering = ("position", "id")`) |
| `uploaded_at` | `DateTimeField` | `auto_now_add=True` |

#### `ArticleImage`
Gambar inline WebP yang diunggah di editor Milkdown untuk artikel atau saran edit.

| Kolom | Tipe | Aturan & Relasi |
| --- | --- | --- |
| `id` | `UUIDField` | PK (`default=uuid4, editable=False`) |
| `uploader` | `ForeignKey` | `AUTH_USER_MODEL`, `CASCADE` |
| `note` | `ForeignKey` | `StudyPost`, `CASCADE`, `null=True, blank=True`, `related_name="inline_images"` |
| `file` | `FileField` | `upload_to="article-images/"` (disajikan lewat view berizin, bukan URL media langsung) |
| `is_embedded` | `BooleanField` | `default=False`; `True` jika saat ini dirujuk di isi catatan |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

#### `EditSuggestion`
Usulan perbaikan isi per bagian Markdown dengan verifikasi struktur heading dan sidik konten.

| Kolom | Tipe | Aturan & Relasi |
| --- | --- | --- |
| `public_id` | `UUIDField` | `default=uuid4, unique=True, editable=False` |
| `note` | `ForeignKey` | `StudyPost`, `CASCADE`, `related_name="edit_suggestions"` |
| `author` | `ForeignKey` | `AUTH_USER_MODEL`, `CASCADE`, `related_name="edit_suggestions"` |
| `reviewer` | `ForeignKey` | `AUTH_USER_MODEL`, `SET_NULL`, `null=True, blank=True`, `related_name="reviewed_edit_suggestions"` |
| `heading_title` | `TextField` | Judul bagian yang disasar |
| `heading_fingerprint` | `CharField(64)` | `blank=True`; SHA-256 isi bagian untuk membedakan judul berulang |
| `original` / `replacement` | `TextField` | Isi bagian sebelum dan sesudah usulan |
| `reason` / `review_note` | `TextField(2000)` | Alasan pengusul & catatan peninjau |
| `status` | `CharField(10)` | choices: `pending`, `accepted`, `rejected`, `withdrawn` |
| `resolved_at` | `DateTimeField` | `null=True, blank=True` |
| `created_at` / `updated_at` | `DateTimeField` | `auto_now_add` / `auto_now` |

#### `Rating`, `Bookmark`, `Collection`, `CollectionItem`, `Report`, `Notification`

| Model | Relasi & Kolom Utama | Constraints & Indeks |
| --- | --- | --- |
| `Rating` | `note` (`CASCADE`), `author` (`CASCADE`), `value` (`1..5`), `created_at` | `UniqueConstraint(note, author)` (`one_rating_per_note`), `CheckConstraint(1 <= value <= 5)` (`valid_rating_value`) |
| `Bookmark` | `note` (`CASCADE`), `user` (`CASCADE`), `created_at` | `UniqueConstraint(note, user)` (`one_bookmark_per_note`) |
| `Collection` | `public_id` (UUID), `user` (`CASCADE`), `name` (80), `notes` (M2M through `CollectionItem`), `created_at` | `UniqueConstraint(user, name)` (`unique_user_collection`) |
| `CollectionItem` | `collection` (`CASCADE`), `note` (`CASCADE`), `added_at` | `UniqueConstraint(collection, note)` (`one_note_per_collection`) |
| `Report` | `note` (`CASCADE`), `reporter` (`CASCADE`), `reason` (`copyright`, `spam`, `inappropriate`, `wrong_course`, `other`), `details` (500), `is_resolved`, `created_at` | Ordering `("is_resolved", "-created_at")` |
| `Notification` | `user` (`CASCADE`), `note` (`CASCADE`, nullable), `message` (240), `target_url` (255), `is_read`, `created_at` | Indeks `notification_user_read_idx (user, is_read, -created_at)` |

---

### 3.3 Aplikasi `forums` (`forums/models.py`)

#### Kelas abstrak `DiscussionEntry`
Diwarisi oleh `Thread` dan `Reply`: `public_id` (UUID), `author` (`AUTH_USER_MODEL`, `CASCADE`), `body` (`TextField(10_000)`), `body_format` (`plain` / `markdown`, default `markdown`), `created_at`, `updated_at`.

#### `Thread` (mewarisi `DiscussionEntry`)
Menampung **empat jenis percakapan** dalam satu tabel terpadu:
1. **Topik forum umum** (`is_bounty=False`, tanpa anchor catatan).
2. **Permintaan bounty** (`is_bounty=True`, tampil di `/forum/bounty/`).
3. **Diskusi per bagian artikel** (`note` terisi + `heading_anchor`, `heading_title`, `heading_fingerprint`).
4. **Diskusi PDF per halaman/bagian** (`note` terisi + `note_file`, `pdf_page`, `pdf_part`) dan **diskusi baris kode** (`note` terisi + `code_block_index`, `code_line_start`, `code_line_end`, `code_excerpt`, `code_block_fingerprint`).

| Kolom Khusus | Tipe | Aturan & Relasi |
| --- | --- | --- |
| `title` | `CharField(200)` | Judul topik (mendukung LaTeX sebaris saat render) |
| `is_bounty` | `BooleanField` | `default=False` |
| `note` | `ForeignKey` | `articles.StudyPost`, `SET_NULL`, `null=True, blank=True` |
| `note_file` | `ForeignKey` | `articles.NoteFile`, `SET_NULL`, `null=True, blank=True`, `related_name="threads"` |
| `pdf_page` / `pdf_part` | `PositiveIntegerField` / `CharField(120)` | Anchor halaman & bagian PDF |
| `heading_anchor` / `heading_title` / `heading_fingerprint` | `TextField` / `TextField` / `CharField(64)` | Anchor bagian Markdown + SHA-256 isi bagian |
| `code_block_index` / `code_line_start` / `code_line_end` | `PositiveIntegerField` (nullable) | Indeks blok kode (1-based) & rentang baris (1-based) |
| `code_excerpt` / `code_block_fingerprint` | `TextField(600)` / `CharField(64)` | Cuplikan baris kode tersimpan + SHA-256 isi blok kode |

- **Constraints & Indeks:**
  - `thread_note_created_idx (note, -created_at)`
  - `valid_thread_pdf_page`: `pdf_page IS NULL OR pdf_page >= 1`
  - `valid_thread_code_line_start`: `code_line_start IS NULL OR code_line_start >= 1`
  - `valid_thread_code_line_range`: `code_line_start IS NULL OR code_line_end IS NULL OR code_line_end >= code_line_start`
- **Properti:**
  - `is_note_discussion`: `bool(heading_anchor or pdf_page is not None or code_line_start is not None)`.
  - `code_line_label`: `"Baris {start}–{end}"` atau `"Baris {start}"`.

#### `Reply`, `Comment`, `BountySubmission`, `ForumImage`, `ThreadVote`, `ReplyVote`

| Model | Relasi & Kolom Utama | Constraints |
| --- | --- | --- |
| `Reply` (mewarisi `DiscussionEntry`) | `thread` (`CASCADE`, `related_name="replies"`), `heading_anchor`, `heading_title` | Ordering `("created_at", "pk")` |
| `Comment` | `public_id` (UUID), `note` (`CASCADE`, `related_name="comments"`), `author` (`CASCADE`), `parent` (`self`, `CASCADE`, nullable, `related_name="replies"`), `body` (2000), `heading_anchor`, `heading_title`, `created_at`, `updated_at` | Ordering `("created_at",)` |
| `BountySubmission` | `public_id` (UUID), `thread` (`CASCADE`, `related_name="submissions"`), `note` (`articles.StudyPost`, `CASCADE`), `status` (`pending`/`accepted`/`declined`), `review_comment` (2000), `created_at`, `updated_at` | `UniqueConstraint(thread, note)` (`unique_bounty_submission`) |
| `ForumImage` | `id` (UUID PK), `uploader` (`CASCADE`), `thread` (`CASCADE`, nullable), `reply` (`CASCADE`, nullable), `file` (`forum-images/`), `created_at`, `updated_at` | `CheckConstraint(thread IS NULL OR reply IS NULL)` (`forum_image_has_at_most_one_entry`) |
| `ThreadVote` | `thread` (`CASCADE`, `related_name="votes"`), `user` (`CASCADE`, `related_name="thread_votes"`), `value` (`+1`/`-1`), `created_at`, `updated_at` | `UniqueConstraint(thread, user)`, `CheckConstraint(value IN (1, -1))` |
| `ReplyVote` | `reply` (`CASCADE`, `related_name="votes"`), `user` (`CASCADE`, `related_name="reply_votes"`), `value` (`+1`/`-1`), `created_at`, `updated_at` | `UniqueConstraint(reply, user)`, `CheckConstraint(value IN (1, -1))` |

---

## 4. Sejarah & Urutan Migrasi Aktif

| App | Migrasi Berurutan | Ringkasan Perubahan |
| --- | --- | --- |
| `accounts` | `0001_initial` → `0002_alter_casidentity_options` | Tabel `CASIdentity` + `verbose_name` Bahasa Indonesia. |
| `articles` | `0001_squashed_0004` (menggantikan `0001`–`0004`) → `0005_notification_target_url` → `0006_editsuggestion` → `0007_alter_articleimage_options_...` → `0008_lecturer_topic_alter_studypost_subject_and_more` | Skema dasar + UUID + `ArticleImage` → `target_url` notifikasi → `EditSuggestion` → `Course.semester` opsional, `UniqueConstraint`/`CheckConstraint`, indeks, `verbose_name` → model `Topic` & `Lecturer` + FK pada `StudyPost`. |
| `forums` | `0001_squashed_0004` (menggantikan `0001`–`0004`) → `0005_comment_updated_at` → `0006_thread_heading_anchor_thread_heading_fingerprint_and_more` → `0007_replyvote_threadvote` → (`0008_thread_pdf_anchors` & `0008_thread_code_line_anchors`) → `0009_merge_20261210_1003` → `0010_alter_bountysubmission_options_and_more` | Skema dasar + Markdown + heading + UUID → `Comment.updated_at` → anchor bagian pada `Thread` → voting forum → anchor PDF & baris kode → merge migrasi paralel → `CheckConstraint` & indeks `Thread` + `verbose_name`. |

---

## 5. Pola Optimasi Query & Konkurensi ORM

- **`select_related` & `prefetch_related`:** Daftar catatan (`explore`, `dashboard`, `collection_detail`) dan detail catatan (`post_detail`) selalu memakai `select_related("author", "course", "topic", "lecturer_profile")` dan `prefetch_related("files", "tags")` untuk mencegah N+1. Semua `ModelAdmin` di `articles/admin.py` dan `forums/admin.py` juga menetapkan `list_select_related`.
- **Skor vote bebas duplikasi `JOIN`:** `forums/discussions.py` menghitung skor vote via berkorelasi `Subquery` (`_thread_score_subquery`) sehingga tidak melipatgandakan hasil `Count("replies", distinct=True)` saat digabung dalam satu query.
- **Konkurensi & transaksi atomik:**
  - `save_note`, `autosave_post`, dan penerimaan `EditSuggestion` menggunakan `@transaction.atomic` + `select_for_update()` dan mencocokkan timestamp `updated_at` (mengembalikan HTTP `409` jika catatan berubah di tab/sesi lain).
  - Pembuatan `Course`, `Topic`, `Lecturer`, `Tag`, dan `CASIdentity` dibungkus `transaction.atomic()` dengan fallback tangkapan `IntegrityError` agar aman terhadap *race condition*.
  - Pembersihan gambar yatim (`ArticleImage` / `ForumImage` > 7 hari tanpa pemilik catatan/topik/saran) memakai `select_for_update()` di dalam transaksi.
