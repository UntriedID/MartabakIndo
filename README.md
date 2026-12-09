# CatetPacil

CatetPacil adalah ruang untuk mahasiswa Fasilkom UI berbagi dan mencari catatan kuliah untuk persiapan kuis, UTS, dan UAS. Aplikasi memakai Django, SQLite untuk pengembangan lokal, dan CAS SSO UI.

## Fitur utama

- Beranda sederhana dengan pencarian dan catatan terbaru.
- Masuk memakai SSO UI atau akun CatetPacil dengan nama pengguna dan kata sandi.
- Jelajah catatan dengan pencarian dan filter semester, jenis catatan, tahun ajaran, serta rating.
- Tulis artikel dengan editor visual, catatan kaki, rumus, diagram Mermaid, dan draf otomatis, atau unggah PDF (maksimal 50 MB per file).
- Beri komentar pada catatan atau buat topik dan balasan di forum mandiri.
- Dashboard untuk mengelola catatan sendiri dan melihat catatan tersimpan.
- Halaman catatan dengan pratinjau, unduh berkas, rating, dan komentar yang dikelola aplikasi `forums`.
- Moderasi laporan melalui Django Admin.
- Tampilan Tailwind dengan pilihan tema sistem, terang, gelap monokrom, dan Catppuccin Mocha di navigasi. Pilihan disimpan di browser.

Pembagian aplikasi, alur penerbitan Markdown, dan pipeline TypeScript serta PostCSS dijelaskan di [Arsitektur CatetPacil](project_rules_architecture.md). Rancangan layar ada di [Wireframe CatetPacil](docs/catetpacil-wireframes.md).

## Instalasi dan penggunaan lokal

Pasang `uv` dan Node.js 24 LTS beserta npm. `uv` memakai versi Python 3.12.7 dari `.python-version` dan memasang dependensi dari `uv.lock`. [Panduan instalasi uv](https://docs.astral.sh/uv/getting-started/installation/)

Untuk penyiapan pertama, jalankan perintah ini dari direktori repositori di shell Linux. Migrasi menyiapkan database SQLite lokal.

```sh
uv sync --locked
npm ci
uv run python manage.py migrate
```

Untuk sesi pengembangan sehari-hari, jalankan server dari direktori yang sama.

```sh
uv run python manage.py runserver localhost:8000
```

Buka `http://localhost:8000/` di browser. Untuk menghentikan server, tekan `Ctrl+C` di terminal. Setiap kali dimulai, `runserver` menjalankan `npm run build` sebelum Django menerima permintaan. Jika build gagal, periksa keluaran npm di terminal.

Jalankan kembali `npm ci` saat `package-lock.json` berubah dan `uv run python manage.py migrate` saat ada migrasi baru. Jika perlu konfigurasi lokal, salin `.env.example` ke `.env` lalu sesuaikan nilainya.

### Windows

Di Command Prompt, jalankan langkah yang sama dan gunakan `npm.cmd ci` untuk memasang dependensi frontend. Jika Python yang dikelola `uv` diblokir oleh kebijakan Windows, gunakan interpreter Python 3.12.7 atau yang lebih baru yang sudah terpasang dan diizinkan. Jalankan `py -0p` untuk melihat lokasinya, lalu berikan lokasinya ke `uv`.

```cmd
uv sync --locked --python "C:\Path\to\python.exe"
```

## Cara menggunakan

- **Masuk.** Buat akun lokal di `/akun/daftar/`. Di `/akun/masuk/`, pakai akun lokal atau pilih **Masuk dengan SSO UI**. SSO UI memakai callback `/accounts/login`.
- **Cari catatan.** Buka **Jelajahi catatan** untuk mencari judul atau menyaring catatan. Catatan publik bisa dibaca tanpa akun.
- **Bagikan catatan.** Setelah masuk, pilih **Tambah catatan**. Tulis di editor visual atau unggah PDF. Pilih **Sisipkan** di toolbar atau ketik `/` di awal baris untuk menambahkan **Catatan kaki** atau **Diagram Mermaid**. Isi semester dengan bilangan bulat seperti `3` atau biarkan kosong. Pilih **Simpan draf** atau **Publikasikan**. Kelola catatan dari **Dashboard**.
- **Daftar isi dan gambar.** Gunakan format judul di editor untuk mengisi **Daftar isi** secara otomatis di editor dan halaman baca. Ketik `/gambar`, tempel tangkapan layar, atau seret file ke editor. Unggah JPEG, PNG, atau WebP statis hingga 5 MB per gambar. Gambar draf mengikuti hak baca catatan.
- **Berdiskusi.** Topik dan balasan baru di **Forum** memakai editor Markdown yang sama dengan artikel. Tambahkan judul bagian dengan format **Judul** di editor atau sintaks seperti `## Judul bagian`. Di halaman baca, pilih **Tulis komentar bagian ini** atau **Tulis balasan bagian ini** di bawah judul. Tautan **Diskusi** di daftar isi juga mengarah ke bagian itu.
- **Bounty.** Buka **Forum → Papan bounty** untuk meminta catatan tentang suatu topik. Kirim artikel atau PDF publik milikmu sebagai tanggapan. Pembuat bounty atau staff dapat menerima atau menolak setiap kiriman dengan komentar.

Tautan catatan dan topik memakai UUID seperti `/catatan/<uuid>/` dan `/forum/<uuid>/`.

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

Ubah palet monokrom, Catppuccin Mocha, dan komponen bersama di `frontend/styles/theme.pcss`. Gaya pembaca dan formulir unggah ada di `article.pcss` dan `upload.pcss` dalam direktori yang sama. Untuk perilaku halaman, ubah `frontend/article.ts` untuk pembaca, `frontend/upload/` untuk formulir, atau `frontend/editor/` untuk Milkdown.

Jalankan `npm run typecheck` untuk memeriksa tipe saat menyunting. Setelah mengubah sumber frontend saat server berjalan, jalankan `npm run build` dan muat ulang halaman, atau mulai ulang `runserver`. Build memeriksa TypeScript, memproses utilitas Tailwind dan nesting melalui PostCSS, lalu membundel dan meminifikasi aset. Font, editor, dan diagram disajikan sebagai aset lokal. Perender diagram dimuat saat halaman menemukan blok Mermaid.

Isi artikel dan antarmuka memakai Inter Variable. Blok kode memakai FiraCode Nerd Font Mono v3.5.1 dalam format WOFF2 dengan ligatur pemrograman. [Lisensi FiraCode](articles/static/articles/licenses/firacode-nerd-font-mono.txt)

### Deployment

Siapkan aset pada tahap build deployment.

```sh
npm ci
npm run build
uv run python manage.py collectstatic --clear --noinput
```

Opsi `--clear` membersihkan keluaran lama di `STATIC_ROOT` sebelum Django menyalin aset baru. Build menyertakan varian `.br` dan `.gz` jika ukurannya lebih kecil dari aset asli. Server statis dapat mengirim varian Brotli atau gzip sesuai `Accept-Encoding`.

## Penyimpanan lokal

Database pengembangan berada di `db.sqlite3`. Berkas yang diunggah disimpan di folder `media/`. Database, file upload, dan lingkungan Python lokal tidak perlu dikirim ke GitHub.

## Catatan implementasi

- Artikel baru menyimpan sumber Markdown dan dirender di server melalui jalur yang sama untuk pratinjau dan publikasi. Tabel, daftar tugas, catatan kaki, penyorotan kode, dan rumus LaTeX didukung. Artikel lama tetap memakai format sebelumnya.
- Catatan yang dibagikan dapat berupa artikel atau file PDF.
- Pratinjau PDF memakai viewer PDF bawaan browser. Berkas PDF hanya dapat dibaca melalui halaman catatan yang sesuai, supaya draf tidak terbuka lewat URL file langsung.
- Pemeriksaan kata sandi bawaan Django tetap aktif: kemiripan dengan nama pengguna, kata sandi umum, panjang minimum, dan kata sandi numerik penuh akan ditolak.
