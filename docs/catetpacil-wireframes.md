# Wireframe & Alur Layar CatetPacil

Dokumen ini memetakan tata letak antarmuka dan interaksi utama CatetPacil pada kondisi aktual. Untuk detail arsitektur, database, dan API, lihat [Arsitektur CatetPacil](../project_rules_architecture.md), [Skema Database](database-schema.md), dan [Alur Data & Logika](data-flows-and-logic.md).

---

## 1. Navigasi, tema, menu akun, & pencarian global

```text
Desktop (lg+):
┌────────────────────────────────────────────────────────────────────────────┐
│ [Panda] CatetPacil  Beranda  Jelajahi catatan  Forum  [Cari]   [☀] [Buat] [A username ▾] │
└────────────────────────────────────────────────────────────────────────────┘
                                                                      ├─ Dashboard
                                                                      ├─ Profil akun
                                                                      ├─ Admin (jika staff)
                                                                      ├─ ──────────
                                                                      └─ Keluar (POST)

Ponsel (<lg):
┌──────────────────────────────────────────────────────────┐
│ [Panda] CatetPacil                                  [☰]  │
└──────────────────────────────────────────────────────────┘
  (Klik ☰ membuka semua tautan, Cari, pengalih Tema, Buat, Dashboard, Profil, Keluar)

Dialog Cari Global (/cari/api/):
┌ Cari di CatetPacil ────────────────────────────── [Tutup] ┐
│ [Cari catatan atau topik forum________________________]   │
│ Artikel  Aljabar linear                                   │
│ Forum    Diskusi aljabar                                  │
│ Bounty   Bounty latihan                                   │
│ ───────────────────────────────────────────────────────── │
│ [Lihat semua hasil]                                       │
└───────────────────────────────────────────────────────────┘
```

- **Pengalih tema minimal (`[☀]`):** Popover ikon ringkas di navbar kanan dengan 4 pilihan: **Sistem**, **Terang**, **Gelap**, dan **Mocha** (Catppuccin Mocha).
- **Menu akun:** Dropdown di sisi kanan pada desktop; pada layar sempit seluruh menu pindah ke menu hamburger.

---

## 2. Beranda (`/`)

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ Catatan kuliah Fasilkom UI                                                 │
│ [Cari catatan atau topik forum...______________________________] [Cari]    │
│   └─ Dropdown live fuzzy search (Artikel, PDF, Forum, Bounty)              │
│                                                                            │
│ Catatan terbaru                                       [Lihat semua →]      │
│ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐        │
│ │ Artikel · S3 │ │ PDF · S2     │ │ Artikel · S4 │ │ Artikel · S1 │        │
│ │ Judul ($...$)│ │ Judul PDF    │ │ Judul ...    │ │ Judul ...    │        │
│ │ Kode · Matkul│ │ Matkul       │ │ Matkul       │ │ Matkul       │        │
│ │ #tag1 #tag2  │ │ #tag3        │ │ #tag4        │ │ #tag5        │        │
│ └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘        │
│                                                                            │
│ Forum terbaru                                         [Lihat forum →]      │
│ ┌────────────────────────────────────────────────────────────────────────┐ │
│ │ Judul topik forum ($...$) · penulis · 4 poin · 2 balasan               │ │
│ └────────────────────────────────────────────────────────────────────────┘ │
├────────────────────────────────────────────────────────────────────────────┤
│ CatetPacil · Jelajahi · Akun          © 2026 CatetPacil · Fasilkom UI      │
└────────────────────────────────────────────────────────────────────────────┘
```

- Kolom pencarian beranda memanggil `/cari/api/` secara langsung (mendukung fuzzy typo ringan) dan menampilkan hasil campuran catatan + forum.
- Semua tag (`#tag`) pada kartu dapat diklik langsung menuju `/jelajahi/?tag=...`.

---

## 3. Jelajahi Catatan (`/jelajahi/`)

```text
┌ Filter (col-lg-3) ───────┐  ┌ Hasil pencarian (col-lg-9) ───────────────────────┐
│ Kata pencarian [_______] │  │ Hasil untuk tag [#UTS ×] [#PBP ×] [Kode · Matkul] │
│ Tag                      │  │                                                   │
│ [[#UTS ×] [ketik tag__]] │  │ ┌──────────────┐ ┌──────────────┐ ┌─────────────┐ │
│ Mata kuliah (search box) │  │ │ Kartu Note 1 │ │ Kartu Note 2 │ │ Kartu Note 3│ │
│ [[Struktur Data ×]]      │  │ └──────────────┘ └──────────────┘ └─────────────┘ │
│ Topik mata kuliah (box)  │  │                                                   │
│ Semester [ 3 ]           │  │           ← Sebelumnya   Hal 1/3   Berikutnya →   │
│ Dosen pengampu (box)     │  └───────────────────────────────────────────────────┘
│ Jenis / Tahun / Rating   │
│ Urutkan                  │
│ [Terapkan] [Hapus filter]│
└──────────────────────────┘
```

- **Multi-tag ber-chip** dan combobox **Mata kuliah**, **Topik mata kuliah**, serta **Dosen pengampu** semuanya memakai saran dari API publik (`/jelajahi/tag/`, `/jelajahi/mata-kuliah/`, `/jelajahi/topik/`, `/jelajahi/dosen/`).

---

## 4. Detail Catatan — Artikel Markdown (`/catatan/<uuid>/`)

```text
← Kembali ke jelajah                                    [Tampilan berdampingan]

┌ Konten Utama (col 1) ──────────────────────────────┐ ┌ Panel Samping (opsional) ┐
│ [Artikel] [CSGE602040 · SDA] [3]                   │ │ (Jika mode berdampingan) │
│ Judul Artikel ($a^2 + b^2 = c^2$)                  │ │ [Sematkan] [Diskusi (2)] │
│ Deskripsi · penulis · tanggal · #tag1 #tag2        │ │ [Cari catatan lain____]  │
│                                                    │ │ Heading: [H2 · Contoh ▾] │
│ ▾ Daftar isi                                       │ │ Pratinjau catatan lain   │
│   ├─ Pendahuluan                        Diskusi    │ └──────────────────────────┘
│   └─ Implementasi                       Diskusi    │
│                                                    │ ┌ Aksi & Info Materi ──────┐
│ ## Pendahuluan                                     │ │ ★ 4.8 (12 rating)        │
│ ┌ ▾ Diskusi [2] ─────────────────────────────────┐ │ │ [♡ Simpan catatan]       │
│ │ [Buat topik] [Sarankan edit]                   │ │ │ [Salin tautan]           │
│ │ ┌─ Kartu Topik 1 ──────────────────── [Buka ↗] │ │ │ [Saran edit]             │
│ │ │ Judul non-biru · cuplikan · 5 poin · 3 balas │ │ │ [Edit catatan]           │
│ │ │ [Balas]                                      │ │ │                          │
│ │ └─────────────────────────────────────────────┘│ │ │ Info materi:             │
│ │ ┌─ Kartu Topik 2 ──────────────────── [Buka ↗] │ │ │ Mata kuliah · Topik      │
│ │ └─────────────────────────────────────────────┘│ │ │ Semester · Tahun ajaran  │
│ └────────────────────────────────────────────────┘ │ │ Dosen · Jenis            │
│                                                    │ └──────────────────────────┘
│ ┌─ Catatan Disematkan (Obsidian Transclusion) ───┐ │
│ │ [Artikel] Catatan Sumber · Subbagian  Buka ↗   │ │
│ │ Isi heading yang disematkan (Markdown/LaTeX)   │ │
│ └────────────────────────────────────────────────┘ │
│                                                    │
│ ┌─ python · Klik nomor baris untuk diskusi [Salin]┐│
│ │  1 │ def solve(n):                              ││
│ │  2+│     return n * (n + 1) // 2    (2 diskusi) ││
│ │  ┌ ▾ [Baris 2] Diskusi (2) ───────────────────┐ ││
│ │  │ [Kartu Topik A]   [Kartu Topik B]          │ ││
│ │  └────────────────────────────────────────────┘ ││
│ └─────────────────────────────────────────────────┘│
│                                                    │
│ [Rating & komentar umum]    [Catatan terkait (4)]  │
└────────────────────────────────────────────────────┘
```

- **Diskusi baris kode:** Klik nomor baris untuk membuka composer inline 1 baris, atau `Shift+klik` baris lain untuk rentang baris (`Baris 2–5`). Beberapa diskusi pada baris yang sama tampil sebagai kartu terpisah (`.discussion-card`) dalam satu kontainer datar tanpa link biru default.

---

## 5. Detail Catatan — PDF Berdampingan (`/catatan/<uuid>/`)

```text
┌ Viewer PDF (col-lg-7) ──────────────────────┐ ┌ Panel Pendamping (col-lg-5) ─────┐
│ [diktat.pdf ▾]  Hal. [ 4 ] [Buka] [Tab baru]│ │ [Diskusi PDF (3)] [Sematkan]     │
│ ┌──────────────────────────────────────────┐│ │ [Semua (3)] [Hal. 2] [Hal. 4]    │
│ │                                          ││ │ ▸ Tulis diskusi untuk bagian PDF │
│ │         Pratinjau PDF (iframe)           ││ │ ┌─ Kartu Diskusi PDF ── [Buka ↗] │
│ │                                          ││ │ │ [Hal. 4 · Teorema 2]           │
│ │                                          ││ │ │ Judul · penulis · poin · balas │
│ │                                          ││ │ └───────────────────────────────┘│
│ └──────────────────────────────────────────┘│ └──────────────────────────────────┘
└─────────────────────────────────────────────┘
[Unduh PDF ↓]   [Rating & komentar umum]   [Catatan terkait]
```

- Klik badge halaman (`[Hal. 4 · Teorema 2]`) atau tombol **Buka** mengganti `<iframe>` secara bersih (`replacePdfIframe`) agar langsung melompat ke halaman target.

---

## 6. Wizard Upload & Edit (`/upload/`, `/catatan/<uuid>/edit/`)

```text
┌ 1 Jenis ────────────── 2 Konten ────────────── 3 Info ──────────────┐
│ Langkah 1: Pilih Artikel Markdown atau PDF                          │
│                                                                     │
│ Langkah 2 (Artikel):                                                │
│   Daftar isi · Toolbar Milkdown (Sisipkan ▾ → Sematkan catatan)     │
│   ┌───────────────────────────────────────────────────────────────┐ │
│   │ Paragraf teks biasa...                                        │ │
│   │ ┌─ [Artikel] Catatan Sumber · Heading  Buka ↗ [Edit] [Hapus] ┐│ │
│   │ │ Pratinjau inline langsung di dalam editor Milkdown         ││ │
│   │ └────────────────────────────────────────────────────────────┘│ │
│   └───────────────────────────────────────────────────────────────┘ │
│   Dialog Picker Sematkan: Cari catatan → Pilih heading H1–H6 →      │
│   Label opsional → Pratinjau live isi heading → [Sisipkan]          │
│                                                                     │
│ Langkah 3 (Info catatan):                                           │
│   Judul ($...$) · Deskripsi singkat ($...$)                         │
│   Mata kuliah  [Search box + "+ Tambah baru"]                       │
│   Topik        [Search box + "+ Tambah baru"]                       │
│   Semester [3] · Tahun ajaran [2026/2027] · Dosen [Search box + +]  │
│   Tag          [[#UTS ×] [Cari atau ketik tag...]]                  │
│   [✓] Saya berhak membagikan catatan ini                            │
│                                     [Simpan draf] [Publikasikan ↗]  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 7. Forum, Bounty, Saran Edit, Dashboard, Error, & Admin

- **Forum (`/forum/` & `/forum/<uuid>/`):** Setiap topik dan balasan memiliki kontrol **Upvote/Downvote (`▲ skor ▼`)** di sisi kiri; tombol **Edit topik** dan **Hapus topik** bergaya tombol penuh; **Catatan terkait** tampil sebagai kartu dengan link ke catatan/halaman/baris kode asal.
- **Papan bounty (`/forum/bounty/`):** Pengguna dapat mengirim catatan publik miliknya sekali per bounty; pembuat bounty atau staff menilai (`Diterima`/`Ditolak`) dengan komentar wajib.
- **Saran edit (`/catatan/<uuid>/saran/`):** Menampilkan daftar usulan, diff per bagian, dan aksi **Terima**, **Tolak**, atau **Tarik**.
- **Dashboard (`/dashboard/`):** Tab Catatan saya, Draf, Tersimpan, Folder koleksi, Notifikasi (baca satu/semua), dan ringkasan statistik dilihat/diunduh.
- **Halaman error (`400`, `403`, `404`, `500`):** Kartu datar ber-badge kode error dengan tombol kembali ke Beranda, Jelajahi catatan, Forum (dan Masuk pada `403`). `500.html` tetap tampil rapi mengikuti tema walau server/DB bermasalah.
- **Admin Unfold (`/admin/`):** Antarmuka moderasi **django-unfold** untuk `StudyPost`, `Course`, `Topic`, `Lecturer`, `Semester`, `Tag`, `EditSuggestion`, `Report`, `Thread`, `Reply`, `ThreadVote`, `ReplyVote`, `BountySubmission`, `User`, dan `CASIdentity`.
