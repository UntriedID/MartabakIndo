# Wireframe CatetPacil

Tampilan memakai utilitas Tailwind CSS dan komponen bersama untuk menyesuaikan tata letak dengan ukuran layar.

Lihat [arsitektur CatetPacil](../project_rules_architecture.md) untuk batas aplikasi dan kriteria penerimaan.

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
│ Nomor semester      │                                         │
│ Jenis catatan       │ [Sebelumnya] Halaman [Berikutnya]       │
│ Tahun ajaran        │                                         │
│ Rating / urutan     │                                         │
│ [Terapkan] [Reset]  │                                         │
└─────────────────────┴─────────────────────────────────────────┘
```

## Detail catatan

```text
┌ Jenis · Topik · Semester · Judul catatan ──────────────────────┐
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
│ Judul · Deskripsi · Semester · Tahun ajaran · Tag              │
│                                     [Simpan draf] [Publikasikan]│
└────────────────────────────────────────────────────────────────┘
```

Langkah konten artikel menampilkan editor sumber Markdown dan toolbar. Tombol **Pratinjau** menampilkan hasil render di bawah editor. **Simpan draf** dan **Publikasikan** tersedia di akhir formulir.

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

## Forum mandiri

Daftar forum menampilkan topik dan tombol **Buat topik**. Halaman topik menampilkan pembuka diskusi, daftar balasan, dan tombol **Tulis balasan**. Topik dapat memuat tautan ke catatan publik. Komentar pada halaman catatan tetap tersedia.

## Bagian yang masih versi sederhana

- Artikel lama memakai format teks sederhana. Artikel baru memakai Markdown.
- PDF dibuka memakai penampil bawaan browser.
- Jenis catatan yang didukung adalah artikel dan PDF.
- Isian semester opsional menerima bilangan bulat seperti `3`. Catatan lama tetap menampilkan isian aslinya.
- Komentar tersimpan di aplikasi Django `forums`; artikel, PDF, rating, koleksi, dan laporan tetap di `articles`.
