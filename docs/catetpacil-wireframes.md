# Wireframe CatetPacil

Semua halaman memakai sidebar di layar besar. Di ponsel, sidebar diganti bar navigasi bawah dan bagian isi disusun satu kolom.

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
│ Konten mengikuti jenis: unggah PDF atau tulis artikel. │
│ Judul · Jurusan · Semester · Tahun ajaran               │
│ Tag · Deskripsi · hak berbagi                           │
│                         [Simpan draf] [Publikasikan]    │
└─────────────────────────────────────────────────────────┘
```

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

- Masuk dan keluar menggunakan CAS SSO UI. Pengelola SSO UI perlu mengizinkan alamat layanan CatetPacil agar login lokal atau produksi berhasil.
- Moderator masuk ke `/admin/`, membuka daftar laporan, lalu bisa menyembunyikan catatan atau menandai laporan selesai.

## Bagian yang masih versi sederhana

- Artikel ditulis di editor teks dengan tombol format sederhana; belum memakai editor Word penuh, sisip gambar, warna, perataan, atau render rumus LaTeX.
- PDF dibuka memakai penampil bawaan browser. Thumbnail halaman pertama belum dibuat otomatis.
- Jenis catatan yang didukung saat ini adalah artikel dan file PDF.
- Catatan baru harus memilih salah satu dari empat jurusan agar bisa ditemukan lewat filter jurusan. Catatan lama perlu diedit untuk menambahkan jurusannya.
- Mata kuliah dan dosen tidak lagi diminta saat mengunggah atau tersedia sebagai filter.
