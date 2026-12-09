# Wireframe CatetPacil

Rancangan ringkas ini menunjukkan letak kontrol dan alur utama. Untuk batas aplikasi dan izin, lihat [Arsitektur CatetPacil](../project_rules_architecture.md).

## Navigasi dan pencarian

```text
Desktop  CatetPacil   Beranda   Jelajahi   Forum   [Cari]     Tema   Akun
Ponsel   CatetPacil   [Cari]                              Tema   Menu

         ┌ Cari di CatetPacil ──────────────────── Tutup ┐
         │ [Cari catatan atau topik forum____________]  │
         │ Jenis hasil   Judul                          │
         │ Jenis hasil   Judul                          │
         │ Lihat semua hasil                            │
         └──────────────────────────────────────────────┘
```

Beranda menampilkan kolom pencarian dan catatan terbaru. Tombol **Cari** membuka dialog di atas halaman. Ketik minimal dua karakter untuk melihat hasil awal. Pilih hasil atau tekan Enter untuk membuka halaman hasil. Di halaman hasil, pilih **Semua**, **Catatan**, atau **Forum**. **Jelajahi catatan** tetap menyediakan filter catatan yang lebih khusus.

## Detail catatan

```text
┌ Judul · jenis · mata kuliah · semester ────────────────┐
│ Daftar isi                             Info catatan   │
│ Isi artikel                            Simpan         │
│   Judul bagian                         Saran edit     │
│   ▸ Diskusi                                           │
│   Paragraf                                            │
│ Rating & komentar                                     │
│ Catatan terkait                                       │
└────────────────────────────────────────────────────────┘
```

Artikel Markdown publik menampilkan panel diskusi ringkas di bawah judul bagian. Tautan **Diskusi** di daftar isi membuka panel yang sesuai. Klik **Buat topik** atau balas topik yang sudah ada. Klik judul topik untuk melihat diskusi lengkap di forum. Komentar umum berada di akhir halaman. Diskusi yang bagian asalnya hilang muncul di **Bagian sebelumnya**.

Pada catatan PDF, pratinjau muncul di tempat isi artikel. Daftar berkas di bawah pratinjau menyediakan satu tombol **Unduh PDF** untuk setiap berkas.

## Upload dan edit

```text
┌ 1 Jenis ────────── 2 Konten ────────── 3 Info ──────────┐
│ Pilih PDF atau artikel.                                │
│ Unggah PDF atau isi editor Markdown.                   │
│ Isi judul, deskripsi, semester, tahun ajaran, dan tag.  │
│                         Simpan draf     Publikasikan   │
└─────────────────────────────────────────────────────────┘
```

Editor artikel menampilkan hasil pemformatan langsung, toolbar, dan daftar isi. Semester menerima bilangan bulat opsional. Tag menampilkan saran dari catatan publik. Tekan Tab untuk memakai saran yang aktif atau ketik koma untuk menambahkan tag ke kotak tag.

## Saran edit bagian

1. Buka **Diskusi** pada bagian artikel dan pilih **Sarankan edit**.
2. Sunting isi bagian yang terisi otomatis di editor Markdown, tulis alasan, lalu kirim.
3. Lihat status melalui **Saran edit** dari halaman catatan. Pengusul dapat menarik saran yang masih menunggu.
4. Penulis atau staff membuka saran untuk melihat perubahan, menulis catatan keputusan bila diperlukan, lalu menerapkan atau menolak. Jika isi bagian sudah berubah, halaman peninjauan menampilkan konflik.

## Forum, dashboard, dan moderasi

- **Forum** menampilkan daftar topik dan **Buat topik**. Saat membuat topik, kolom **Catatan terkait** dapat mencari catatan publik. Halaman topik memuat tulisan pembuka, balasan, dan tautan ke catatan atau bagian terkait jika tersedia.
- **Papan bounty** mengelompokkan permintaan catatan. Pengguna dapat mengirim catatan publik miliknya. Pembuat bounty atau staff dapat memberi keputusan dan komentar.
- **Dashboard** menampilkan catatan sendiri, draf, catatan tersimpan, koleksi, dan statistik.
- **Masuk** menyediakan akun mandiri dan SSO UI. Penyiapan SSO dijelaskan di [Panduan SSO UI](cas-sso-setup.md).
- **Moderasi** berlangsung di `/admin/`. Staff dengan izin yang sesuai dapat menangani laporan dan menyembunyikan catatan.
