# AGENTS.md — Architectural Blueprint & Engineering Standards

## 1. Project Identity & Core Objective

**CatetPacil** adalah aplikasi Django untuk berbagi catatan kuliah sebagai artikel atau PDF. Diskusi terdiri dari komentar dan balasan pada catatan serta forum mandiri untuk topik yang dapat dibuat tanpa catatan. Aplikasi menyediakan dua jalur autentikasi:

1. **SSO UI (Central Authentication Service / CAS v2)** sebagai metode autentikasi utama bagi civitas akademika (`https://sso.ui.ac.id/cas`).
2. **Autentikasi Mandiri (Django Built-in Auth)** sebagai jalur login alternatif untuk pengguna non-SSO maupun pengembangan saat _offline_.

Kedua jalur memakai akun terpisah. Catatan, komentar, dan hak akses melekat pada akun yang sedang aktif. Aplikasi menyediakan editor artikel Markdown, komentar pada catatan, dan forum mandiri. Rancangan dan kriteria penerimaan ada di [dokumen arsitektur](project_rules_architecture.md).

---

## 2. Technology Stack & Environment

| Layer               | Teknologi / Standar                                          | Catatan Implementasi                                                                                                      |
| :------------------ | :----------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------ |
| **Language**        | Python 3.11+                                                 | Terapkan prinsip OOP, _type hints_ dasar, dan modularitas paket.                                                          |
| **Package Manager** | **`uv`**                                                     | Wajib menggunakan `pyproject.toml` dan `uv.lock`. **Dilarang** menggunakan `pip` atau `requirements.txt`.                 |
| **Web Framework**   | Django 5.x sebagai target blueprint (arsitektur MVT)         | Periksa `pyproject.toml` dan `uv.lock` untuk versi aktif. Perubahan versi memerlukan pekerjaan kompatibilitas tersendiri. |
| **Authentication**  | `django-cas-ng` + `django.contrib.auth`                      | Gunakan CAS versi `2` dan callback yang disetujui UI. Pengembangan lokal menggunakan `http://localhost:8000`.             |
| **Templating**      | Django Template Language (DTL)                               | _Lihat Bagian 7 untuk perbedaan sintaks DTL vs Jinja2._                                                                   |
| **UI & Styling**    | HTML5, Tailwind CSS, PostCSS                                 | Utamakan utilitas Tailwind dan komponen bersama.                                                                          |
| **Interactivity**   | TypeScript strict, dikompilasi menjadi JavaScript ES modules | Minimalis (_progressive enhancement_); dilarang memakai React/Vue/jQuery.                                                 |
| **Database**        | SQLite (Local Dev) / PostgreSQL _(Opsional)_                 | Gunakan Django ORM sepenuhnya; konfigurasi via environment variables.                                                     |
| **OS & CLI**        | Linux                                                        | Gunakan sintaks shell standar dan jalankan perintah Python melalui `uv run`.                                              |
| **Version Control** | Git & GitHub (CLI & VS Code)                                 | Wajib menerapkan _atomic commits_ serta melacak `pyproject.toml` & `uv.lock`.                                             |

---

## 3. Repository Structure & App Boundaries

Gunakan struktur direktori standar berikut sebagai acuan navigasi dan penempatan file baru:

```text
project_root/
├── AGENTS.md                 # Dokumen instruksi utama untuk AI Agent
├── pyproject.toml            # Definisi proyek & dependensi utama (uv)
├── uv.lock                   # Lockfile deterministik dependensi (wajib di-commit)
├── manage.py                 # Entrypoint CLI Django
├── .env                      # Environment variables lokal (DILARANG di-commit)
├── .env.example              # Template variabel lingkungan untuk kolaborator
├── .gitignore                # Mengabaikan .venv/, .env, db.sqlite3, __pycache__/, media/
├── config/                   # Paket konfigurasi utama proyek Django
│   ├── __init__.py
│   ├── settings.py           # Konfigurasi global, database, INSTALLED_APPS, & CAS
│   ├── urls.py               # Root URL dispatcher
│   └── wsgi.py / asgi.py
├── core/                     # App 1: Landing page, navigasi, & template dasar
├── accounts/                 # App 2: Manajemen user, profil, SSO CAS, & login mandiri
├── article/                  # App 3: Publikasi & manajemen artikel
├── forum/                    # App 4: Diskusi thread & komentar
├── frontend/                 # Sumber TypeScript dan PostCSS bersama, formulir, dan editor
└── templates/                # Template global (base.html, includes/)
```

### Aturan Ketergantungan Antar-App (Anti-Circular Import)

Nama dalam diagram adalah acuan blueprint. Repo saat ini memakai `articles` dan `forums`. Pertahankan nama paket, label aplikasi Django, migrasi, dan URL yang sudah digunakan apabila fitur dapat dibuat tanpa perubahan tersebut. Periksa konfigurasi aktual sebelum menyalin contoh dari dokumen ini.

- **`core/`**: Mengelola rute beranda, navigasi, dan template induk di `core/templates/core/base.html`. Template beranda menampilkan daftar catatan terbaru melalui tag template milik `articles`. Akses ORM untuk catatan dan forum tetap di app pemiliknya.
- **`accounts/`**: Mengelola model pengguna, autentikasi SSO CAS, login/logout mandiri, dan halaman profil. Menjadi fondasi bagi app lain.
- **`article/`**: Mengelola daur hidup catatan artikel dan PDF, perender Markdown, serta fitur terkait catatan.
- **`forum/`**: Mengelola komentar pada catatan serta topik dan balasan mandiri. Relasi topik ke catatan bersifat opsional. Terapkan hak baca catatan sebelum menampilkan tautan atau metadata terkait.
- **Larangan Keras:** `accounts` dan `core` **tidak boleh** mengimpor `models` dari `article` atau `forum` di tingkat _top-level module_.

---

## 4. Authentication & SSO UI Specification (`accounts/`)

### Konfigurasi Wajib `django_cas_ng` & Host di `settings.py`

```python
ALLOWED_HOSTS = ['localhost', '127.0.0.1']
CSRF_TRUSTED_ORIGINS = ['http://localhost:8000']

INSTALLED_APPS = [
    # ... django contrib apps ...
    'django_cas_ng',
    'core',
    'accounts',
    'article',
    'forum',
]

MIDDLEWARE = [
    # ... middleware standar Django ...
    'django_cas_ng.middleware.CASMiddleware',
]

AUTHENTICATION_BACKENDS = (
    'django.contrib.auth.backends.ModelBackend',      # Autentikasi mandiri
    'django_cas_ng.backends.CASBackend',              # Autentikasi SSO UI
)

CAS_SERVER_URL = 'https://sso.ui.ac.id/cas'
CAS_VERSION = '2'
CAS_CREATE_USER = False  # Gunakan pemetaan identitas SSO yang sudah tersedia.
CAS_LOCAL_NAME_FIELD = 'cas_identity__subject'
CAS_VERIFY_SSL_CERTIFICATE = True
# Gunakan False untuk callback lokal dengan parameter next seperti versi awal.
CAS_STORE_NEXT = config("CAS_STORE_NEXT", default=not DEBUG, cast=bool)
CAS_IGNORE_REFERER = True
CAS_LOGIN_NEXT_PAGE = '/'
```

### Aturan Dual-Authentication & Konsistensi Domain Lokal

1. **Gunakan `localhost:8000` untuk pengembangan:** Akses server melalui `http://localhost:8000` agar host cookie sesi selaras dengan parameter `service`. Login SSO langsung memerlukan URL callback yang diizinkan oleh UI. Verifikasi sertifikat TLS CAS harus aktif.
2. **Referensi Model User:** Selalu gunakan `settings.AUTH_USER_MODEL` di dalam `models.py` (misal: `ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)`) dan `get_user_model()` di dalam `views.py` atau `forms.py`. Jangan pernah melakukan _hardcode_ `from django.contrib.auth.models import User`.
3. **Pemetaan atribut CAS.** Backend mengirim sinyal `cas_user_authenticated` setelah verifikasi. Tambahkan pemetaan di `accounts/signals.py` jika aplikasi perlu menyimpan atribut yang telah disetujui. `nama`, `npm`, `kd_org`, dan `peran_user` adalah kandidat. Atribut CAS tidak otomatis memberi hak staff.
4. **Antarmuka dual-login.** Sediakan satu halaman dengan tombol **Login dengan SSO UI** dan formulir **Login Mandiri**. Blueprint menargetkan `/accounts/login/`. Repo saat ini memakai `/akun/masuk/` untuk halaman tersebut dan `/accounts/login` untuk CAS. Pertahankan rute aktif sampai ada kebutuhan migrasi. Koordinasikan setiap perubahan callback dengan UI.
5. **Pemisahan identitas.** Cocokkan login CAS menggunakan identitas terverifikasi dari UI dalam ruang identitas tersendiri. Kesamaan username atau email tidak boleh mengaitkan, mengambil alih, atau menggabungkan akun mandiri. Akun SSO tidak mempunyai kata sandi lokal yang dapat digunakan. Verifikasi perilaku backend CAS yang dipakai terhadap aturan ini sebelum mengaktifkan provisi akun.

---

## 5. Access Control Matrix & HTTP Protocol Rules

### Matriks Hak Akses Pengguna

| Fitur / Aksi                                             |     Anonim (Guest)     | Terautentikasi (Mandiri) | Terautentikasi (SSO UI) | Pemilik Konten / Staff |
| :------------------------------------------------------- | :--------------------: | :----------------------: | :---------------------: | :--------------------: |
| Melihat Homepage & Daftar Artikel                        |           Ya           |            Ya            |           Ya            |           Ya           |
| Membaca Detail Artikel & Diskusi Forum                   |           Ya           |            Ya            |           Ya            |           Ya           |
| Membuat / Upload Artikel Baru                            | Tidak (Redirect Login) |            Ya            |   **Ya (Wajib Bisa)**   |           Ya           |
| Mengedit / Menghapus Artikel                             |         Tidak          |       Jika pemilik       |      Jika pemilik       | **Ya (Pemilik/Staff)** |
| Membuat komentar pada catatan, thread forum, dan balasan | Tidak (Redirect Login) |            Ya            |           Ya            |           Ya           |
| Mengedit / Menghapus komentar, thread, dan balasan       |         Tidak          |       Jika pemilik       |      Jika pemilik       | **Ya (Pemilik/Staff)** |

### Disiplin Protokol HTTP & Keamanan Web

- **Idempotensi `GET` vs Mutasi `POST`.** `GET` pada halaman aplikasi membaca data. Penulisan draf, publikasi, edit, hapus, dan logout di `/akun/keluar/` wajib melalui `POST` dengan CSRF. Rute `/accounts/login` dan `/accounts/logout` menerima metode dari view bawaan CAS. Callback login memvalidasi tiket sebelum membuat sesi. Tombol keluar menggunakan `POST` yang menutup sesi lokal sebelum alur logout penyedia dilanjutkan.
- **Pencegahan IDOR (_Insecure Direct Object Reference_):** Pada view _update_ dan _delete_, selalu verifikasi kepemilikan objek (`if obj.author != request.user: raise PermissionDenied` atau gunakan `UserPassesTestMixin`).
- **Proteksi XSS.** Pertahankan autoescape untuk teks pengguna. Hanya keluaran HTML dari perender Markdown yang telah menjalani sanitasi di backend boleh ditampilkan sebagai HTML.

---

## 6. Database & Django ORM Guidelines

- **Konfigurasi Fleksibel (SQLite & PostgreSQL):**
  Gunakan environment variable untuk menentukan mesin database agar proyek berjalan mulus dengan SQLite saat latihan lokal dan siap beralih ke PostgreSQL (`psycopg`) saat _deployment_:
    - Variabel `.env`: `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.
- **Optimasi Query ORM:**
    - Hindari _raw SQL_ (`cursor.execute`).
    - Gunakan `.select_related('author')` untuk relasi `ForeignKey` / `OneToOneField` dan `.prefetch_related('replies')` untuk relasi balik / `ManyToManyField` guna mencegah masalah performa _N+1 queries_.
- **Standar Model:**
    - Setiap model utama wajib memiliki field timestamp `created_at = models.DateTimeField(auto_now_add=True)` dan `updated_at = models.DateTimeField(auto_now=True)`.
    - Setiap class model wajib mengimplementasikan metode OOP `def __str__(self) -> str:` yang informatif untuk memudahkan debugging di Django Admin dan shell.
- **Skema model aktif.** Perbarui bagian ini setiap ada model baru.
    - `accounts` menggunakan User Django dan `CASIdentity` untuk menyimpan relasi antara identitas UI terverifikasi dan akun SSO.
    - `articles` memiliki `StudyPost` untuk artikel dan PDF dengan isian semester opsional berupa bilangan bulat, `NoteFile` untuk PDF, serta `ArticleImage` untuk gambar di artikel. Kolom semester pada `StudyPost` menyimpan teks agar nilai lama tetap dapat dibaca. Fitur terkait memakai `Semester`, `Course`, `Tag`, `Rating`, `Bookmark`, `Collection`, `CollectionItem`, `Report`, dan `Notification`.
    - `forums` memiliki `Comment` untuk diskusi pada catatan serta `Thread` dan `Reply` untuk forum mandiri. `BountySubmission` menautkan catatan publik ke bounty dan menyimpan keputusan beserta komentar. `ForumImage` menyimpan gambar yang dirujuk topik atau balasan.

---

## 7. Frontend, Templates (DTL vs Jinja2), & Tailwind CSS

1. **Peringatan Penting Sintaks Template (DTL vs Jinja2):**
   Meskipun konsep _template inheritance_ (`{% extends %}`, `{% block %}`) dan ekspresi variabel (`{{ variable }}`) serupa dengan Jinja2, proyek ini menggunakan **Django Template Language (DTL)** bawaan Django:
    - **JANGAN** memanggil metode dengan tanda kurung di template: tulis `{{ user.get_full_name }}`, bukan `{{ user.get_full_name() }}`.
    - **JANGAN** menggunakan tag `{% set %}` ala Jinja2; gunakan `{% with %}` jika perlu variabel lokal.
    - **JANGAN** menulis logika bisnis kompleks di dalam HTML; proses data di `views.py` atau metode model.
2. **Hierarki Template:**
    - `core/templates/core/base.html`: Kerangka utama HTML5 dengan navigasi dan notifikasi. App lain mewarisinya dengan `{% extends "core/base.html" %}`.
    - `templates/<app_name>/<action>.html`: Setiap app menyimpan template spesifiknya di dalam subfolder sesuai nama app (contoh: `article/templates/article/article_list.html`).
3. **Tailwind CSS dan TypeScript**
    - Gunakan utilitas Tailwind untuk tata letak dan komponen di `frontend/styles/theme.pcss` untuk tombol, formulir, dan notifikasi. Gunakan token warna bersama untuk tema monokrom dan Catppuccin Mocha.
    - Simpan interaksi DOM di modul TypeScript dalam `frontend/` dan gaya komponen di `frontend/styles/`. Muat bundle halaman melalui tag `static` dan `<script type="module">` di template terkait. Pasang dependensi dengan `npm ci`. `runserver` menjalankan `npm run build` saat dimulai. Saat server berjalan, jalankan build manual setelah mengubah sumber frontend.

4. **Authoring dan perenderan Markdown.** Simpan sumber Markdown sebagai teks untuk artikel baru. Sediakan editor visual yang dapat dipakai dengan keyboard, toolbar, dan aksi simpan draf serta publikasi. Gunakan perender Markdown di server untuk halaman publik. Cakup tabel, daftar tugas, catatan kaki, blok kode dengan penyorotan sintaks, rumus LaTeX sebaris serta blok, dan diagram Mermaid melalui Pele. Nonaktifkan HTML mentah dan sanitasi hasil render. Pertahankan keterbacaan artikel lama melalui kompatibilitas format atau migrasi yang terverifikasi. Daftar dukungan dan kriteria penerimaan ada di [dokumen arsitektur](project_rules_architecture.md#authoring-dan-rendering-markdown).

---

## 8. Perintah standar (shell Linux, `uv`, dan Git)

### Perintah harian (`uv`)

```sh
# 1. Sinkronisasi environment & dependensi dari pyproject.toml / uv.lock
uv sync

# 2. Menambah atau menghapus package (otomatis memperbarui pyproject.toml & uv.lock)
uv add django django-cas-ng
uv add --dev ruff
uv remove nama-package

# 3. Siklus Migrasi Database & Menjalankan Server (Wajib localhost:8000 untuk SSO)
uv run python manage.py makemigrations
uv run python manage.py migrate
uv run python manage.py runserver localhost:8000

# 4. Pengujian & Inspeksi
uv run python manage.py check
uv run python manage.py test
uv run python manage.py shell
```

### Standar Alur Kerja Git & GitHub (CLI & VS Code)

- **Kebersihan Repositori:** Pastikan `.env`, `db.sqlite3`, `.venv/`, dan `__pycache__/` selalu tercantum di `.gitignore`, sementara `pyproject.toml` dan `uv.lock` **wajib** di-commit.
- **Conventional Commits:** Gunakan format pesan commit yang deskriptif agar riwayat belajar dan pengembangan mudah dilacak:
    - `feat(accounts): configure django-cas-ng for sso ui v2`
    - `feat(article): add article creation form with login_required`
    - `fix(forum): prevent unauthorized users from deleting replies`
    - `docs: update AGENTS.md with uv workflow and localhost sso rules`
- **Sinkronisasi VS Code / CLI:** Selalu jalankan `git status` dan `git diff` (atau tinjau panel _Source Control_ di VS Code) sebelum melakukan `git commit` dan `git push origin <branch>`.

---

## 9. Pedagogical & Mentorship Protocol (Aturan Perilaku AI Agent)

Proyek ini juga berfungsi sebagai medium pembelajaran aktif untuk memperdalam **Python OOP, Protokol HTTP, Arsitektur Django, Database, dan Git**. Setiap kali AI agent membantu menulis kode, memperbaiki bug, atau merancang fitur, **wajib** mengikuti protokol berikut:

1. **Jelaskan Alur MVT & Siklus HTTP:**
   Sertakan penjelasan ringkas tentang perjalanan request dari browser -> `urls.py` -> `views.py` (memproses HTTP `GET`/`POST`) -> `models.py` (ORM query) -> `template.html` -> HTTP Response.
2. **Soroti Konsep OOP & Struktur Python:**
   Saat memperkenalkan `class` baru (seperti `models.Model`, `forms.ModelForm`, atau _Class-Based Views_), jelaskan secara singkat peran _inheritance_ (pewarisan atribut/metode dari parent class) dan _method overriding_.
3. **Pengembangan Bertahap (_Incremental Vertical Slices_):**
   Hindari menghasilkan puluhan file sekaligus dalam satu respons. Bangun fitur secara vertikal dari lapisan paling dasar ke permukaan:
   `1. Model & Migration` -> `2. Form & Validasi` -> `3. View & Permission` -> `4. URL Routing` -> `5. Template Django dan Tailwind` -> `6. Verifikasi (manage.py check/test) & Git Commit`.
4. **Sertakan perintah shell Linux dan Git yang eksplisit.**
   Di akhir setiap langkah implementasi, cantumkan perintah `uv run python manage.py ...` yang perlu dijalankan serta saran pesan `git commit` yang relevan.
5. **Verifikasi Konteks Terlebih Dahulu:**
   Sebelum menulis kode yang berinteraksi dengan file lain, periksa terlebih dahulu isi `settings.py`, `models.py`, dan `urls.py` yang sudah ada agar penamaan variabel, `app_name`, dan relasi model tetap konsisten.
6. **Hindari membaca file yang tidak perlu: **
   Jangan membaca file yang masuk ke dalam ".gitignore" serta segala file yang berakhiran lock tanpa perintah eksplisit
