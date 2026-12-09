# Arsitektur CatetPacil

CatetPacil membantu mahasiswa Fasilkom UI menerbitkan dan menemukan catatan kuliah. Pengguna bisa masuk lewat akun mandiri atau SSO UI, menerbitkan artikel Markdown, berdiskusi pada catatan, dan membuka topik di forum mandiri. Standar implementasi ada di [AGENTS.md](AGENTS.md).

## Batas aplikasi dan kompatibilitas

| Paket aktif | Tanggung jawab |
| --- | --- |
| `config` | Konfigurasi Django, middleware, backend autentikasi, database, dan rute tingkat proyek. |
| `core` | Rute beranda, navigasi, dan template dasar bersama. Beranda menampilkan daftar catatan terbaru melalui tag template milik `articles`. |
| `accounts` | Registrasi mandiri, halaman dual-login, integrasi CAS, sesi, dan data profil yang telah disetujui. |
| `articles` | `StudyPost` untuk artikel dan PDF, penerbitan dan draf, perender Markdown, filter nomor semester, rating, koleksi, dan laporan catatan. |
| `forums` | Komentar dan balasan pada catatan, serta topik dan balasan mandiri, dengan moderasi melalui izin staff. |

Ikuti blueprint untuk penempatan tanggung jawab, alur HTTP, dan hak akses. Gunakan nama paket aktif `articles` dan `forums`, model `StudyPost`, dan URL yang sudah dipakai selama kebutuhan fitur dapat terpenuhi. Perubahan nama paket atau label app membutuhkan rencana migrasi tersendiri agar relasi dan riwayat migrasi tetap utuh. Blueprint menargetkan Django 5.x. Batas minimum di `pyproject.toml` saat ini adalah Django 6.1.3 dan Python 3.12.7. Tangani penyelarasan versi terpisah dari pekerjaan fitur.

`core` dan `accounts` tidak mengimpor model artikel atau forum di tingkat modul. Kedua app konten mereferensikan pengguna melalui `settings.AUTH_USER_MODEL`. Forum dapat memiliki relasi opsional ke catatan. Pakai SQLite untuk pengembangan lokal dan konfigurasi berbasis variabel lingkungan saat PostgreSQL diperlukan.

URL catatan, topik, lampiran PDF, koleksi, komentar, balasan, dan kiriman bounty memakai UUID yang disimpan di model dan diberi batasan unik. Kunci primer basis data dipakai untuk relasi internal. Django memeriksa izin sebelum menyajikan catatan privat atau mengubah data.

## Migrasi database

`uv run python manage.py migrate` memakai `0001_squashed_0004` di `articles` dan `forums` untuk membangun skema akhir pada database baru. Selama masa transisi, simpan migrasi asli `0001` sampai `0004` bersama migrasi gabungan agar database yang sudah menerapkan sebagian urutan lama tetap bisa menyelesaikan pengisian UUID dan mempertahankan format teks biasa untuk tulisan forum lama.

Setelah semua instalasi mencatat kedua migrasi gabungan dengan `migrate`, hapus migrasi asli, arahkan dependensi yang masih merujuk ke migrasi asli ke migrasi gabungan, lalu hapus atribut `replaces`.

## Autentikasi dan identitas

- **Akun mandiri.** Pengguna mendaftar dan masuk dengan kredensial Django. Registrasi dan login tetap berfungsi saat CAS tidak dapat diakses.
- **Akun SSO UI.** SSO selalu aktif. Backend bawaan `django-cas-ng` memvalidasi tiket CAS v2 dengan verifikasi TLS aktif. Pengguna SSO memerlukan akun yang dipetakan sebelum login pertama. Akun SSO menggunakan kata sandi Django yang tidak dapat dipakai untuk login mandiri.
- **Akun terpisah.** `CASIdentity` memetakan username UI yang terverifikasi ke ID pengguna SSO. Username atau email yang sama tidak memicu pengaitan akun. Kepemilikan konten melekat pada ID pengguna yang membuatnya.
- **Profil dan izin.** Simpan atribut seperti `nama`, `npm`, `kd_org`, atau `peran_user` hanya jika diperlukan dan sudah disetujui. Hak staff berasal dari otorisasi aplikasi. Kedua jenis akun memperoleh hak menerbitkan artikel dan berpartisipasi dalam diskusi yang sama.
- **Rute dan sesi.** `/akun/masuk/` menampilkan dua metode login. Rute `/accounts/login` dan `/accounts/logout` memakai view bawaan `django-cas-ng`. Login SSO mengarahkan pengguna ke beranda. Mode lokal menyertakan `next=%2F` pada alamat layanan. `CAS_STORE_NEXT=True` mengirim callback tanpa parameter tersebut. Tombol keluar mengirim `POST` dan menutup sesi lokal sebelum pengalihan logout ke CAS.

## Authoring dan rendering Markdown

Gunakan editor visual Milkdown Crepe pada alur artikel yang sudah ada. Penulis bisa mengetik langsung, memakai toolbar dengan keyboard, menyimpan draf, menyunting, dan menerbitkan. Editor menyinkronkan Markdown ke kolom formulir asli untuk autosave dan pengiriman formulir. Form HTML tetap dapat menyimpan dan menerbitkan lewat textarea jika JavaScript tidak tersedia. Tampilkan status autosave dan kegagalan simpan agar penulis tahu apakah perubahan sudah tersimpan.

| Dukungan milestone | Cakupan |
| --- | --- |
| Struktur dokumen | Judul, paragraf, kutipan, daftar bertingkat, dan tautan. |
| Sintaks lanjutan | Tabel, daftar tugas, dan catatan kaki. |
| Materi teknis | Blok kode berpagar dengan penyorotan berdasarkan bahasa, rumus LaTeX sebaris dan blok, serta diagram Mermaid. |

Simpan teks sumber sebagai data utama artikel. Nonaktifkan HTML mentah dan sanitasi keluaran di server sebelum Django menampilkannya. Teks komentar tetap melalui autoescape biasa. Simpan diagram sebagai blok kode `mermaid`. Gunakan Pele di editor dan halaman baca, dengan tautan dan gambar diagram dinonaktifkan serta sanitasi SVG di browser. Saat diagram gagal dirender, halaman baca menampilkan kode sumbernya.

Catatan dengan format lama tetap memakai editor teks dan perender lama. Artikel baru memakai Markdown. Catatan PDF tetap memakai alur PDF. Perender publik menggabungkan markdown-it-py dan mdit-py-plugins untuk sintaks Markdown, Pygments untuk blok kode, latex2mathml untuk MathML, dan nh3 untuk sanitasi HTML.

Pilih bahasa blok kode di CodeMirror atau tulis nama bahasanya setelah pagar pembuka Markdown. Pygments memberi kelas pada token blok kode artikel dan forum, lalu stylesheet pembaca memberi warna sesuai tema aktif. Blok dengan bahasa kosong atau tidak dikenali tetap tampil sebagai kode biasa.

Daftar isi editor membaca judul dari dokumen visual. Di halaman baca, parser Django membentuk daftar isi dan ID judul unik dari token Markdown yang sama. Gambar memakai sintaks gambar Markdown dan dirujuk lewat URL Django. Pillow memvalidasi JPEG, PNG, dan WebP, lalu menyimpan ulang gambar sebagai WebP. Draf dan publikasi memperbarui gambar yang dirujuk bersama isi artikel. Django memeriksa izin catatan saat menyajikan gambar. Jadikan direktori `article-images/` di penyimpanan media privat. Unggahan tanpa catatan yang berumur lebih dari tujuh hari dibersihkan saat pemilik mengunggah gambar lagi.

## Arsitektur frontend

| Sumber | Tanggung jawab |
| --- | --- |
| `frontend/site.ts` | Font lokal, navigasi responsif, dan tombol penutup notifikasi. |
| `frontend/theme.ts` | Pilihan tema di navigasi dan preferensi browser. Tema tersimpan diterapkan sebelum halaman tampil. |
| `frontend/article.ts` | Aksi di halaman detail seperti rating dan balasan komentar. |
| `frontend/reader.ts` | Memuat Mermaid sesuai kebutuhan dan menempatkan diskusi di bawah judul bagian. |
| `frontend/upload/` | Langkah formulir, urutan PDF, alat bantu textarea, dan autosave. |
| `frontend/editor/` | Integrasi Milkdown, perintah sisipkan, daftar isi, dan unggah gambar. |
| `frontend/styles/` | Palet monokrom dan Catppuccin Mocha serta komponen bersama di `theme.pcss`, dengan gaya khusus pembaca dan formulir unggah. |

Django merender HTML dan template memuat bundle halaman melalui tag `static`. Editor dan pembaca memuat perender Mermaid bersama dari `frontend/diagram.ts` saat menemukan blok diagram. Gunakan utilitas Tailwind untuk tata letak. Simpan token warna terang dan gelap serta gaya yang dipakai berulang di stylesheet komponen.

`npm run build` memeriksa tipe TypeScript dalam mode strict, menghasilkan utilitas Tailwind dan memproses nesting melalui PostCSS, lalu memakai esbuild untuk membagi dan meminifikasi modul serta stylesheet. Skrip build menulis JavaScript, CSS, font, dan varian Brotli serta gzip ke `articles/static/articles/assets/`.

Untuk pengembangan, pasang dependensi dengan `npm ci`. Perintah [`runserver`](core/management/commands/runserver.py) mewarisi perintah Django yang menyajikan aset statis. Proses induk menjalankan build sekali sebelum server dimulai. Proses autoreload Django memakai hasil build tersebut. Perubahan TypeScript atau PostCSS saat server aktif memerlukan build manual atau restart server. Kegagalan build menghentikan startup dan mempertahankan keluaran npm di terminal.

Untuk deployment, jalankan `npm ci` dan `npm run build` sebelum `collectstatic`. Proses WSGI dan ASGI memakai aset yang sudah disiapkan tahap build.

## Publikasi, diskusi, dan hak akses

- **Publikasi.** Pengunjung bisa membaca catatan berstatus publik. Pemilik dapat menyimpan dan melanjutkan draf. View melakukan pemeriksaan izin untuk edit, hapus, pratinjau, dan akses file. Staff dapat memoderasi catatan sesuai haknya. Terapkan status catatan juga pada pencarian, daftar, tautan terkait, dan file.
- **Diskusi pada catatan.** `forums.Comment` dan balasannya berelasi dengan `StudyPost`. Pengunjung dapat membaca diskusi pada catatan publik. Kedua jenis akun dapat menulis komentar atau balasan. Pemilik komentar dan staff dapat mengedit atau menghapusnya.
- **Forum mandiri.** `Thread` menampung topik dan `Reply` menampung balasannya. Pengunjung dapat membaca topik publik. Pengguna yang masuk dapat membuat thread dan balasan. Pemilik dan staff dapat mengedit atau menghapus konten. Thread dapat berdiri sendiri atau mengarah ke catatan. Jika catatan menjadi draf atau disembunyikan, forum harus menghormati visibilitasnya.
- **Markdown forum.** Topik dan balasan baru memakai editor Milkdown dan perender Django yang sama dengan artikel. Migrasi menandai tulisan lama sebagai teks biasa. Setiap blok Markdown forum memakai namespace tersendiri untuk judul dan catatan kaki. Unggahan forum memakai validasi gambar yang sama dengan artikel dan menjadi publik ketika gambar dirujuk oleh topik atau balasan tersimpan yang mengklaimnya.
- **Diskusi per bagian.** Artikel Markdown memakai `Thread` dan `Reply` yang sama untuk diskusi di halaman artikel dan di forum. Saat topik dibuat, server menyimpan judul bagian dan sidik isi untuk membedakan judul berulang. Topik bagian mengikuti hak baca artikel dan menerima balasan ketika artikel publik. Komentar bagian yang sudah ada tetap dapat dibaca. Topik yang kehilangan bagian asal ditampilkan di **Bagian sebelumnya**.
- **Saran edit.** `EditSuggestion` merekam isi asli, pengganti, alasan, dan keputusan. Pengusul, penulis artikel, dan staff dapat membaca saran sesuai hak baca artikel. Penerimaan memvalidasi ulang isi bagian, mempertahankan struktur judul, lalu menyimpan isi artikel dan keputusan dalam satu transaksi. Formulir edit artikel memakai revisi untuk menjaga perubahan yang lebih baru.
- **Bounty.** Papan `/forum/bounty/` menampilkan topik bounty. Pengguna dapat mengirim satu kali per catatan publik miliknya ke setiap bounty. Pembuat topik atau staff menilai setiap kiriman dengan keputusan diterima atau ditolak dan komentar wajib. Kiriman mengikuti visibilitas catatan.
- **HTTP.** Gunakan `GET` untuk membaca dan menampilkan formulir. Perubahan data berlangsung melalui `POST` dengan CSRF dan pengecekan izin. Callback login CAS mengikuti alur protokol. Halaman detail mencatat kunjungan publik melalui `POST` terpisah.

## Alur MVT

Saat penulis membuka halaman edit, browser mengirim `GET` ke rute di `urls.py`. View memeriksa sesi dan izin, mengambil `StudyPost` melalui ORM, lalu merender formulir Django. Editor menampilkan pemformatan langsung di browser. Saat penulis menekan **Publikasikan**, `POST` membawa Markdown dan token CSRF. View memeriksa izin, memvalidasi formulir, menyimpan perubahan status melalui ORM, lalu mengirim pengalihan ke detail. Browser mengikuti pengalihan dengan `GET` dan menerima artikel yang sudah dirender.

## Urutan kerja dan kriteria penerimaan

1. **Autentikasi.** Verifikasi daftar akun lokal, login, tujuan pengalihan, sesi, dan logout. Uji identitas CAS yang valid, callback yang gagal, login ulang, serta benturan username atau email yang tidak mengaitkan kedua akun. Jalankan uji integrasi langsung pada callback yang disetujui sebelum menyatakan SSO berfungsi. Pengujian tiket tiruan mencakup perilaku aplikasi saat akses ke UI belum tersedia.
2. **Artikel Markdown.** Pastikan akun lokal dan SSO sama-sama dapat membuat draf, menerbitkan, dan mengedit artikelnya. Verifikasi bahwa sintaks Markdown, catatan kaki, rumus, dan diagram tetap utuh setelah artikel diedit dan dimuat ulang. Uji sanitasi serta status draf dan publik. Uji bahwa pengguna lain tidak bisa menyunting draf atau membuka berkas privat. Periksa tampilan artikel lama dan alur PDF dengan data representatif.
3. **Diskusi.** Verifikasi topik dan balasan Markdown, forum lama, diskusi per bagian pada topik dan artikel, serta edit dan hapus oleh pemilik atau staff. Uji pengiriman catatan sendiri ke bounty, keputusan dengan komentar, dan visibilitas saat catatan disembunyikan.

Jalankan verifikasi Django dari shell Linux menggunakan `uv`.

```sh
uv run python manage.py check
uv run python manage.py test
uv run python manage.py runserver localhost:8000
```
