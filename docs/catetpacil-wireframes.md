# Wireframe CatetPacil

Semua halaman memakai sidebar di layar besar. Di ponsel, sidebar diganti bar navigasi bawah dan bagian isi disusun satu kolom.

Bagian di bawah ini menggambarkan layar saat ini, kecuali bagian yang berlabel rencana. Lihat [arsitektur CatetPacil](../project_rules_architecture.md) untuk urutan implementasi.

## Beranda

```text
┌ CatetPacil ─────────────────────────────── Tema / Akun ┐
│ Catetan lengkap, tanpa drama kejar-kejaran.             │
│ [ Cari bahan kuis, UTS, atau UAS                ] [Cari] │
│ Semester 1  2  3  4  5  6  7  8                        │
│ Persiapan: [Kuis] [UTS] [UAS]                            │
├ Catatan dibagikan ─ Mata kuliah ─ Kontributor ─────────┤
│ Lagi rame minggu ini       Baru diupload                │
│ [kartu catatan] [kartu catatan] [kartu catatan]         │
│ Jelajah per semester: [S1] [S2] [S3] ... [S8]          │
│ Matkul populer             Kontributor bulan ini        │
└ Tentang ─ Aturan ─ Jelajahi dan laporkan catatan ──────┘
```

## Jelajah

```text
┌ Cari judul, isi, atau tag ────────────────── [Cari] ┐
│ [Filter catatan]       Hasil + chip filter aktif      │
│ Semester · Jurusan      [kartu] [kartu] [kartu]         │
│ Jenis · Tahun           [Sebelumnya] Halaman [Berikut] │
│ Rating · Urutkan                                          │
└ Terapkan / reset ───────────────────────────────────────┘
```

Di ponsel, filter dibuka sebagai panel bawah; hasil tetap berupa daftar kartu yang mudah digulir.

## Detail catatan

```text
┌ Jenis · Jurusan · Semester · Judul catatan ──────────────┐
│ Pratinjau PDF / artikel                       │ Info     │
│                                               │ Unduh    │
│                                               │ Simpan   │
│ Rating dan komentar                          │ Bagikan  │
│ Balasan komentar                             │ Laporkan │
├ Catatan terkait ────────────────────────────────────────┤
└─────────────────────────────────────────────────────────┘
```

## Upload dan edit

```text
┌ Langkah 1 Jenis ─── Langkah 2 Konten ─── Langkah 3 Info ┐
│ [PDF] [Artikel]                                        │
│ Unggah PDF atau tulis artikel                          │
│ Judul · Jurusan · Semester · Tahun ajaran               │
│ Tag · Deskripsi · hak berbagi                           │
│                         [Simpan draf] [Publikasikan]    │
└─────────────────────────────────────────────────────────┘
```

Untuk milestone Markdown, langkah konten artikel menampilkan editor sumber, toolbar, dan pratinjau. Di layar lebar, pratinjau dapat tampil di samping editor. Di ponsel, penulis bisa berganti antara **Tulis** dan **Pratinjau**. Simpan draf dan publikasikan tetap tersedia di akhir formulir.

## Dashboard

```text
┌ Catatan kamu                         [Upload catatan] ┐
│ Catatan saya | Draf | Tersimpan | Folder | Statistik   │
│ Total dilihat · Total diunduh · Jumlah catatan         │
│ Daftar catatan dengan tombol edit dan hapus             │
│ Folder koleksi dan kabar/notifikasi                     │
└─────────────────────────────────────────────────────────┘
```

## Masuk dan moderasi

- Halaman masuk menampilkan tombol **Login dengan SSO UI** dan formulir **Login Mandiri**. Keduanya memakai akun terpisah. Pengelola SSO UI perlu mengizinkan alamat callback CatetPacil agar login SSO berhasil.
- Moderator masuk ke `/admin/`, membuka daftar laporan, lalu bisa menyembunyikan catatan atau menandai laporan selesai.

## Rencana forum mandiri

Daftar forum menampilkan topik dan tombol **Buat topik**. Halaman topik menampilkan pembuka diskusi, daftar balasan, dan formulir **Balas** bagi pengguna yang masuk. Topik bisa memuat tautan ke catatan yang dapat dibaca pengguna. Komentar pada halaman catatan tetap tersedia. Forum dikerjakan setelah milestone autentikasi dan Markdown.

## Bagian yang masih versi sederhana

- Artikel saat ini ditulis di editor teks dengan tombol format sederhana. Tabel Markdown, catatan kaki, penyorotan kode, dan perenderan rumus LaTeX masuk milestone Markdown.
- PDF dibuka memakai penampil bawaan browser. Thumbnail halaman pertama belum dibuat otomatis.
- Jenis catatan yang didukung saat ini adalah artikel dan file PDF.
- Catatan baru harus memilih salah satu dari empat jurusan agar bisa ditemukan lewat filter jurusan. Catatan lama perlu diedit untuk menambahkan jurusannya.
- Mata kuliah dan dosen tidak lagi diminta saat mengunggah atau tersedia sebagai filter.
