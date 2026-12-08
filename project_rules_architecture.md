# Arsitektur CatetPacil

CatetPacil membantu mahasiswa Fasilkom UI menerbitkan dan menemukan catatan kuliah. Pengguna bisa masuk lewat akun mandiri atau SSO UI, menerbitkan artikel Markdown, berdiskusi pada catatan, dan membuka topik di forum mandiri. Standar implementasi ada di [AGENTS.md](AGENTS.md).

## Batas aplikasi dan kompatibilitas

| Paket aktif | Tanggung jawab |
| --- | --- |
| `config` | Konfigurasi Django, middleware, backend autentikasi, database, dan rute tingkat proyek. |
| `core` | Rangka halaman bersama, navigasi, dan halaman informasi. Rute beranda saat ini diteruskan ke `articles`, yang menyiapkan data pencarian dan catatan terbaru. |
| `accounts` | Registrasi mandiri, halaman dual-login, integrasi CAS, sesi, dan data profil yang telah disetujui. |
| `articles` | `StudyPost` untuk artikel dan PDF, penerbitan dan draf, perender Markdown, pencarian berdasarkan semester bebas, rating, koleksi, dan laporan catatan. |
| `forums` | Komentar dan balasan pada catatan, serta topik dan balasan mandiri, dengan moderasi melalui izin staff. |

Ikuti blueprint untuk penempatan tanggung jawab, alur HTTP, dan hak akses. Gunakan nama paket aktif `articles` dan `forums`, model `StudyPost`, dan URL yang sudah dipakai selama kebutuhan fitur dapat terpenuhi. Perubahan nama paket atau label app membutuhkan rencana migrasi tersendiri agar relasi dan riwayat migrasi tetap utuh. Blueprint menargetkan Django 5.x. Batas minimum di `pyproject.toml` saat ini adalah Django 6.1.3 dan Python 3.12.7. Tangani penyelarasan versi terpisah dari pekerjaan fitur.

`core` dan `accounts` tidak mengimpor model artikel atau forum di tingkat modul. Kedua app konten mereferensikan pengguna melalui `settings.AUTH_USER_MODEL`. Forum dapat memiliki relasi opsional ke catatan. Pakai SQLite untuk pengembangan lokal dan konfigurasi berbasis variabel lingkungan saat PostgreSQL diperlukan.

## Autentikasi dan identitas

- **Akun mandiri.** Pengguna mendaftar dan masuk dengan kredensial Django. Registrasi dan login tetap berfungsi saat CAS tidak dapat diakses.
- **Akun SSO UI.** View CAS memvalidasi tiket melalui CAS v2 dengan verifikasi TLS aktif sebelum Django membuat sesi. Identitas CAS dicocokkan lewat pengenal yang telah diverifikasi dari UI dalam ruang identitas tersendiri. Login pertama dapat membuat akun SSO, dan login berikutnya memakai akun SSO yang sama. Akun SSO menggunakan kata sandi Django yang tidak dapat dipakai untuk login mandiri.
- **Akun terpisah.** `CASIdentity` memetakan pengenal UI yang terverifikasi ke ID pengguna SSO. Username atau email yang sama tidak memicu pengaitan akun. Pengguna SSO baru mendapat nama publik yang dibuat aplikasi agar pengenal privat UI tidak muncul di halaman publik. Kepemilikan konten lama tetap melekat pada ID lama. Data akun lama tanpa pemetaan terverifikasi perlu ditinjau manual jika pemulihan kepemilikan diperlukan.
- **Profil dan izin.** Simpan atribut seperti `nama`, `npm`, `kd_org`, atau `peran_user` hanya jika diperlukan dan sudah disetujui. Hak staff berasal dari otorisasi aplikasi. Kedua jenis akun memperoleh hak menerbitkan artikel dan berpartisipasi dalam diskusi yang sama.
- **Rute dan sesi.** `/akun/masuk/` menampilkan dua metode login, sementara `/accounts/login` menangani CAS. Simpan tujuan pengalihan lokal yang sudah divalidasi di sesi browser penginisiasi, sehingga URL callback tetap sama. Pakai `http://localhost:8000` untuk pengembangan lokal. Pengujian langsung SSO memerlukan callback yang diizinkan UI. Tombol keluar mengirim `POST` dan menutup sesi lokal sebelum pengalihan logout ke CAS.

## Authoring dan rendering Markdown

Gunakan editor sumber Markdown pada alur artikel yang sudah ada. Penulis bisa mengetik langsung, memakai toolbar dengan keyboard, membuka pratinjau, menyimpan draf, menyunting, dan menerbitkan. Form HTML mendukung simpan dan terbit tanpa JavaScript. Vanilla JavaScript meningkatkan pengalaman toolbar, pratinjau, dan autosave draf. Tampilkan status autosave dan kegagalan simpan agar penulis tahu apakah perubahan sudah tersimpan.

| Dukungan milestone | Cakupan |
| --- | --- |
| Struktur dokumen | Judul, paragraf, kutipan, daftar bertingkat, dan tautan. |
| Sintaks lanjutan | Tabel, daftar tugas, dan catatan kaki. |
| Materi teknis | Blok kode berpagar dengan penyorotan berdasarkan bahasa serta rumus LaTeX sebaris dan blok. |

Simpan teks sumber sebagai data utama artikel. Gunakan parser Markdown yang mendukung sintaks terpilih, penyorot kode, dan perender rumus dalam konfigurasi yang aman. Pakai jalur perenderan yang sama untuk pratinjau penulis dan halaman baca, dengan ekstensi serta aturan sanitasi yang sama. Nonaktifkan HTML mentah. Sanitasi keluaran di server dan batasi skema URL pada tautan. Django hanya boleh memperlakukan hasil yang sudah disanitasi sebagai HTML. Teks komentar tetap melalui autoescape biasa.

Migrasi menandai catatan yang ada dengan format lama sehingga sintaks khusus tetap dirender seperti sebelumnya. Artikel baru memakai Markdown. Catatan PDF tetap memakai alur PDF. Perender menggabungkan markdown-it-py dan mdit-py-plugins untuk sintaks Markdown, Pygments untuk blok kode, latex2mathml untuk MathML, dan nh3 untuk sanitasi HTML.

## Publikasi, diskusi, dan hak akses

- **Publikasi.** Pengunjung bisa membaca catatan berstatus publik. Pemilik dapat menyimpan dan melanjutkan draf. View melakukan pemeriksaan izin untuk edit, hapus, pratinjau, dan akses file. Staff dapat memoderasi catatan sesuai haknya. Terapkan status catatan juga pada pencarian, daftar, tautan terkait, dan file.
- **Diskusi pada catatan.** `forums.Comment` dan balasannya berelasi dengan `StudyPost`. Pengunjung dapat membaca diskusi pada catatan publik. Kedua jenis akun dapat menulis komentar atau balasan. Pemilik komentar dan staff dapat mengedit atau menghapusnya.
- **Forum mandiri.** `Thread` menampung topik dan `Reply` menampung balasannya. Pengunjung dapat membaca topik publik. Pengguna yang masuk dapat membuat thread dan balasan. Pemilik dan staff dapat mengedit atau menghapus konten. Thread dapat berdiri sendiri atau mengarah ke catatan. Jika catatan menjadi draf atau disembunyikan, forum harus menghormati visibilitasnya.
- **HTTP.** Gunakan `GET` untuk membaca dan menampilkan formulir. Perubahan data berlangsung melalui `POST` dengan CSRF dan pengecekan izin. Callback login CAS mengikuti alur protokol. Halaman detail mencatat kunjungan publik melalui `POST` terpisah.

## Alur MVT

Saat penulis membuka halaman edit, browser mengirim `GET` ke `urls.py`. View memeriksa sesi dan izin, mengambil `StudyPost` melalui ORM, lalu merender formulir Django. Pratinjau mengirim sumber Markdown ke view yang memakai perender dan sanitasi yang sama seperti halaman baca. Pratinjau tidak menyimpan draf. Saat penulis menekan **Publikasikan**, `POST` membawa data dan token CSRF. View memeriksa izin, memvalidasi formulir, menyimpan perubahan status melalui ORM, lalu mengirim pengalihan ke detail. Browser mengikuti pengalihan dengan `GET` dan menerima artikel yang sudah dirender.

## Urutan kerja dan kriteria penerimaan

1. **Autentikasi.** Verifikasi daftar akun lokal, login, tujuan pengalihan, sesi, dan logout. Uji identitas CAS yang valid, callback yang gagal, login ulang, serta benturan username atau email yang tidak mengaitkan kedua akun. Jalankan uji integrasi langsung pada callback yang disetujui sebelum menyatakan SSO berfungsi. Pengujian tiket tiruan mencakup perilaku aplikasi saat akses ke UI belum tersedia.
2. **Artikel Markdown.** Pastikan akun lokal dan SSO sama-sama dapat membuat draf, membuka pratinjau, menerbitkan, dan mengedit artikelnya. Verifikasi kesetaraan pratinjau dan tampilan publik, dukungan sintaks, sanitasi, serta status draf dan publik. Uji bahwa pengguna lain tidak bisa menyunting draf atau membuka berkas privat. Periksa tampilan artikel lama dan alur PDF dengan data representatif.
3. **Diskusi.** Verifikasi komentar dan balasan pada catatan, pembuatan topik tanpa catatan terkait, serta edit dan hapus oleh pemilik atau staff. Tautan forum hanya menampilkan catatan publik.

Jalankan verifikasi Django dari shell Linux menggunakan `uv`.

```sh
uv run python manage.py check
uv run python manage.py test
uv run python manage.py runserver localhost:8000
```
