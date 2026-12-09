# CatetPacil

CatetPacil adalah ruang untuk mahasiswa Fasilkom UI berbagi dan mencari catatan kuliah untuk persiapan kuis, UTS, dan UAS. Project dibuat dengan Django dan SQLite untuk pengembangan lokal, serta memakai CAS SSO UI.

## Fitur utama

- Beranda sederhana dengan pencarian dan catatan terbaru.
- Masuk memakai SSO UI atau akun CatetPacil dengan nama pengguna dan kata sandi.
- Jelajah catatan dengan pencarian dan filter semester, jenis catatan, tahun ajaran, serta rating.
- Tulis artikel dengan editor visual, catatan kaki, rumus, diagram Mermaid, dan draf otomatis, atau unggah PDF (maksimal 50 MB per file).
- Beri komentar pada catatan atau buat topik dan balasan di forum mandiri.
- Dashboard untuk mengelola catatan sendiri dan melihat catatan tersimpan.
- Halaman catatan dengan pratinjau, unduh berkas, rating, dan komentar yang dikelola aplikasi `forums`.
- Moderasi laporan melalui Django Admin.
- Tampilan responsif berbasis Bootstrap untuk komputer dan ponsel.

Rencana autentikasi, penerbitan Markdown, dan forum mandiri ada di [Arsitektur CatetPacil](project_rules_architecture.md). Rancangan layar ada di [Wireframe CatetPacil](docs/catetpacil-wireframes.md).

## Instalasi di Linux

Pasang `uv` serta Node.js 24 LTS dengan npm jika belum tersedia. Proyek memakai Python 3.12.7 sesuai `.python-version`. [Panduan instalasi uv](https://docs.astral.sh/uv/getting-started/installation/)

Jalankan perintah berikut dari folder repositori. `uv` menyiapkan lingkungan Python dan memasang dependensi dari `uv.lock`.

```sh
uv sync --locked
npm ci
uv run python manage.py migrate
uv run python manage.py runserver localhost:8000
```

Buka `http://localhost:8000/`. Perintah `runserver` menjalankan `npm run build` sebelum server menerima request. Jalankan kembali `npm ci` ketika `package-lock.json` berubah. Migrasi menyiapkan database SQLite yang siap dipakai. Jika perlu mengubah pengaturan lokal, salin `.env.example` ke `.env` lalu sesuaikan nilainya.

## Instalasi di Windows

Pastikan Python 3.12.7 atau yang lebih baru dan Node.js 24 LTS dengan npm tersedia. Untuk memasang `uv`, jalankan perintah berikut di PowerShell. Setelah selesai, tutup dan buka kembali PowerShell, lalu pastikan `uv --version` menampilkan versinya.

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Buka PowerShell di folder repositori. Siapkan dependensi dan database, lalu jalankan server:

```powershell
uv sync --locked
npm.cmd ci
uv run python manage.py migrate
uv run python manage.py runserver localhost:8000
```

Buka `http://localhost:8000/` di browser. Biarkan jendela PowerShell tetap terbuka selama server digunakan; tekan `Ctrl+C` untuk menghentikannya.

Jika kebijakan keamanan Windows memblokir Python yang dikelola `uv`, jangan mematikan atau melewati kebijakan tersebut. Gunakan Python yang sudah terpasang dan diizinkan: `py -0p` menampilkan lokasi interpreter, lalu berikan lokasi itu ke sinkronisasi, misalnya:

```powershell
uv sync --locked --python "C:\Path\to\python.exe"
```

Interpreter yang dipilih harus memenuhi versi Python minimum proyek (`>=3.12.7`).

## Cara menggunakan

- **Masuk.** Buat akun lokal di `/akun/daftar/` atau masuk melalui `/akun/masuk/`. SSO UI memakai callback `/accounts/login` dan memerlukan pemetaan ke akun CatetPacil khusus SSO. [Panduan penyiapan CAS](docs/cas-sso-setup.md)
- **Cari catatan.** Buka **Jelajahi catatan** untuk mencari judul atau menyaring catatan. Catatan publik bisa dibaca tanpa akun.
- **Bagikan catatan.** Setelah masuk, pilih **Tambah catatan**. Tulis di editor visual atau unggah PDF. Pilih **Sisipkan** di toolbar atau ketik `/` di awal baris untuk menambahkan **Catatan kaki** atau **Diagram Mermaid**. Isian semester menerima teks bebas seperti `Semester 3-4`. Pilih **Simpan draf** atau **Publikasikan**. Kelola catatan dari **Dashboard**.
- **Daftar isi dan gambar.** Gunakan format judul di editor untuk mengisi **Daftar isi** secara otomatis di editor dan halaman baca. Ketik `/gambar`, tempel tangkapan layar, atau seret file ke editor. Unggah JPEG, PNG, atau WebP statis hingga 5 MB per gambar. Gambar draf mengikuti hak baca catatan.
- **Berdiskusi.** Beri komentar di halaman catatan atau buka **Forum** untuk membuat topik dan membalas diskusi.

Jika perlu akses Django Admin, buat akun admin lokal dari terminal lain.

```sh
uv run python manage.py createsuperuser
```

Buka `http://localhost:8000/admin/` dan masuk dengan akun tersebut.

## Verifikasi instalasi

```sh
uv run python manage.py check
uv run python manage.py test
```

## Build aset frontend

Ubah warna merek di `frontend/styles/theme.pcss` dan gaya komponen di `home.pcss`, `article.pcss`, atau `upload.pcss` dalam direktori yang sama. Untuk perilaku halaman, ubah `frontend/article.ts` untuk pembaca, `frontend/upload/` untuk formulir, atau `frontend/editor/` untuk Milkdown.

Jalankan `npm run typecheck` untuk memeriksa tipe saat menyunting. Setelah mengubah sumber frontend saat server berjalan, jalankan `npm run build` dan muat ulang halaman, atau mulai ulang `runserver`. Build memeriksa TypeScript, memproses nesting PostCSS, lalu membundel dan meminifikasi aset. Bootstrap, editor, dan diagram disajikan sebagai aset lokal. Perender diagram dimuat saat halaman menemukan blok Mermaid.

Untuk deployment, jalankan `npm ci`, `npm run build`, lalu `uv run python manage.py collectstatic --noinput`. Build menyertakan berkas `.br` dan `.gz` yang lebih kecil dari aset aslinya. Aktifkan penyajian berkas prakompresi di server statis untuk mengirim varian Brotli atau gzip sesuai `Accept-Encoding`. Server pengembangan Django menyajikan berkas minified.

## Penyimpanan lokal

Database pengembangan berada di `db.sqlite3`. Berkas yang diunggah disimpan di folder `media/`. Database, file upload, dan lingkungan Python lokal tidak perlu dikirim ke GitHub.

## Catatan implementasi

- Artikel baru menyimpan sumber Markdown dan dirender di server melalui jalur yang sama untuk pratinjau dan publikasi. Tabel, daftar tugas, catatan kaki, penyorotan kode, dan rumus LaTeX didukung. Artikel lama tetap memakai format sebelumnya.
- Catatan yang dibagikan dapat berupa artikel atau file PDF.
- Pratinjau PDF memakai viewer PDF bawaan browser. Berkas PDF hanya dapat dibaca melalui halaman catatan yang sesuai, supaya draf tidak terbuka lewat URL file langsung.
- Pemeriksaan kata sandi bawaan Django tetap aktif: kemiripan dengan nama pengguna, kata sandi umum, panjang minimum, dan kata sandi numerik penuh akan ditolak.
