# CatetPacil

CatetPacil membantu mahasiswa Fasilkom UI menemukan dan berbagi catatan kuliah. Catatan dapat berupa artikel Markdown atau PDF. Pengunjung dapat membaca catatan publik dan forum. Masuk dengan akun CatetPacil atau SSO UI untuk menerbitkan catatan, berdiskusi, dan memberi saran edit.

## Jalankan di komputer sendiri

Pasang [uv](https://docs.astral.sh/uv/getting-started/installation/) dan Node.js 24 beserta npm. `uv` memakai Python 3.12.7 dari `.python-version`. Dari direktori repositori, jalankan langkah berikut.

```sh
uv sync --locked
npm ci
uv run python manage.py migrate
uv run python manage.py runserver localhost:8000
```

Buka [CatetPacil lokal](http://localhost:8000/). `runserver` membangun aset frontend sebelum mulai. Gunakan `npm run build` untuk memperbarui aset saat server berjalan. Jika build gagal, periksa keluaran npm di terminal. Hentikan server dengan `Ctrl+C`.

Untuk checkout yang sudah pernah dijalankan, jalankan kembali `uv run python manage.py migrate` setelah mengambil perubahan skema. SQLite menyimpan data lokal di `db.sqlite3` dan berkas unggahan berada di `media/`. Salin `.env.example` ke `.env` jika perlu mengubah pengaturan. Di Windows Command Prompt, gunakan `npm.cmd ci` jika `npm ci` tidak dapat dijalankan.

## Gunakan CatetPacil

| Tujuan | Langkah |
| --- | --- |
| **Masuk** | Pilih **Masuk**. Daftar akun CatetPacil untuk pengembangan lokal. SSO UI memerlukan akun yang dipetakan dan callback yang disetujui. [Panduan SSO UI](docs/cas-sso-setup.md) |
| **Cari** | Pilih **Cari** di navigasi dan ketik minimal dua karakter untuk melihat hasil awal dari catatan dan forum publik. Pencarian membantu menemukan judul dengan typo ringan. Tekan Enter untuk membuka hasil lengkap. **Jelajahi catatan** menyediakan filter semester, jenis, tahun ajaran, dan rating. |
| **Bagikan catatan** | Pilih **Tambah catatan**, tulis di editor visual atau unggah PDF hingga 50 MB per berkas, lalu simpan draf atau publikasikan. Semester boleh kosong atau diisi bilangan bulat, misalnya `3`. Pilih tag yang sudah dipakai dengan Tab saat saran tersedia, atau ketik koma untuk menambahkan tag ke kotak tag. |
| **Format artikel** | Gunakan judul Markdown untuk mengisi **Daftar isi**. Pilih **Sisipkan** atau ketik `/` di awal baris untuk memilih blok seperti diagram Mermaid dan catatan kaki. JPEG, PNG, dan WebP statis hingga 5 MB dapat ditempel atau diseret ke editor. |
| **Diskusi** | Di artikel Markdown publik, buka **Diskusi** di bawah judul bagian untuk membuat topik atau memberi balasan. Judul topik membuka percakapan yang sama di forum. Komentar bagian lama tetap terbaca dan komentar umum tersedia di akhir catatan. |
| **Sarankan edit** | Buka **Diskusi → Sarankan edit**, ubah isi bagian di editor Markdown, dan isi alasan. Buka **Saran edit** dari halaman catatan untuk melihat status. Penulis atau staff bisa melihat perubahan, menerapkan, atau menolak saran. Pengusul bisa menarik saran yang masih menunggu. |
| **Forum dan bounty** | Buat topik di **Forum**. Cari dan pilih **Catatan terkait** jika diperlukan. Di **Papan bounty**, pengguna dapat meminta catatan dan mengirim catatan publik miliknya sebagai jawaban. |
| **Kelola catatan** | Gunakan **Dashboard** untuk melihat draf, catatan sendiri, catatan tersimpan, koleksi, dan statistik. |

Catatan PDF memakai penampil bawaan browser dan menyediakan satu tombol unduh per berkas. Pilihan tema sistem, terang, gelap monokrom, dan Catppuccin Mocha disimpan di browser.

## Verifikasi

```sh
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test
npm run build
```

Untuk akses moderasi di `/admin/`, buat akun admin lokal dengan `uv run python manage.py createsuperuser`.

## Deployment

Atur `DEBUG=False`, `SECRET_KEY`, `ALLOWED_HOSTS`, dan origin HTTPS di `CSRF_TRUSTED_ORIGINS`. SQLite dipakai secara default. Gunakan variabel `DB_*` di `.env.example` jika deployment memakai PostgreSQL. Sajikan unggahan melalui rute yang menerapkan hak akses Django.

```sh
uv sync --locked
npm ci
npm run build
uv run python manage.py migrate
uv run python manage.py collectstatic --noinput
```

## Dokumentasi

- [Arsitektur CatetPacil](project_rules_architecture.md) menjelaskan batas aplikasi, visibilitas data, dan pipeline frontend.
- [Wireframe dan alur layar](docs/catetpacil-wireframes.md) memetakan pengalaman membaca, mencari, dan berkontribusi.
- [Penyiapan SSO UI](docs/cas-sso-setup.md) menjelaskan callback, pemetaan akun, dan pemeriksaan saat login gagal.
- [Panduan kerja repositori](AGENTS.md) merangkum standar pengembangan dan verifikasi.
