# Wireframe CatetPacil

Tampilan memakai komponen Bootstrap agar bisa menyesuaikan ukuran layar dan tidak bergantung pada animasi berat.

## Beranda

```text
┌ CatetPacil ───────── Beranda · Jelajahi · Dashboard · Akun ┐
│ Catatan kuliah, lebih mudah ditemukan.                        │
│ Cari rangkuman atau materi teman [________________] [Cari]    │
│                                                     Panda      │
├ Catatan terbaru ──────────────────────────────────────────────┤
│ [Artikel] [PDF] [Catatan teman]                               │
└ Footer                                                         ┘
```

## Jelajah

```text
┌ Cari & filter       ┌ Catatan yang tersedia ─────────────────┐
│ Kata pencarian      │ [kartu] [kartu] [kartu]                 │
│ Semester bebas      │                                         │
│ Jenis catatan       │ [Sebelumnya] Halaman [Berikutnya]       │
│ Tahun ajaran        │                                         │
│ Rating / urutan     │                                         │
│ [Terapkan] [Reset]  │                                         │
└─────────────────────┴─────────────────────────────────────────┘
```

## Detail catatan

```text
┌ Jenis · Topik · Semester bebas · Judul catatan ────────────────┐
│ Pratinjau PDF / artikel                      │ Info catatan    │
│                                             │ Unduh / Simpan  │
│ Rating dan diskusi (komentar dikelola oleh aplikasi forums)    │
├ Catatan terkait ──────────────────────────────────────────────┤
└───────────────────────────────────────────────────────────────┘
```

## Upload dan edit

```text
┌ Langkah 1 Jenis ─── Langkah 2 Konten ─── Langkah 3 Info ─────┐
│ [PDF] [Artikel]                                                │
│ Unggah PDF atau tulis artikel langsung.                        │
│ Judul · Deskripsi · Semester bebas · Tahun ajaran · Tag        │
│                                     [Simpan draf] [Publikasikan]│
└────────────────────────────────────────────────────────────────┘
```

## Dashboard

```text
┌ Catatan kamu                                  [Upload catatan] ┐
│ Catatan saya | Draf | Tersimpan | Folder | Statistik           │
│ Jumlah catatan · Dilihat · Diunduh                             │
│ Daftar catatan dengan tombol edit dan hapus                    │
└────────────────────────────────────────────────────────────────┘
```

## Masuk dan moderasi

- Pengguna dapat masuk dengan akun CatetPacil atau CAS SSO UI.
- Agar login SSO berhasil, pengelola UI harus mengizinkan alamat callback CatetPacil yang tepat.
- Moderator masuk ke `/admin/`, melihat laporan, lalu dapat menyembunyikan catatan atau menandai laporan selesai.

## Batasan versi saat ini

- Editor artikel masih memakai format teks sederhana.
- PDF dibuka memakai penampil bawaan browser.
- Jenis catatan yang didukung adalah artikel dan PDF.
- Semester adalah teks bebas; catatan dapat diberi nilai seperti `Semester 3`, `3-4`, atau penamaan lain.
- Komentar tersimpan di aplikasi Django `forums`; artikel, PDF, rating, koleksi, dan laporan tetap di `articles`.
