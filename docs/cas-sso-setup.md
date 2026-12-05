# Menyiapkan login SSO CAS

CatetPacil memakai CAS SSO UI. Aplikasi hanya dapat menyelesaikan login setelah pengelola CAS mengizinkan alamat layanan (service callback) CatetPacil.

## Untuk menjalankan di komputer sendiri

1. Jalankan Django di port `8000`.
2. Pilih satu alamat dan pakai alamat yang sama saat membuka web dan meminta izin SSO:
   - `http://localhost:8000/accounts/login`
   - atau `http://127.0.0.1:8000/accounts/login`
3. Minta pengelola SSO UI mendaftarkan alamat callback yang dipilih sebagai service aplikasi CatetPacil.
4. Setelah pengelola memberi tahu bahwa izin sudah aktif, buka `http://localhost:8000/akun/masuk/` atau alamat host yang kamu pilih, lalu tekan **Masuk dengan SSO UI**.

`localhost` dan `127.0.0.1` menuju komputer yang sama, tetapi CAS melihatnya sebagai alamat yang berbeda. Jangan berganti di tengah proses login.

## Untuk server yang dihosting

Minta pengelola mendaftarkan alamat HTTPS server, misalnya `https://catetpacil.example.edu/accounts/login`, sesuai nama domain dan jalur callback yang digunakan saat aplikasi dipasang. Jangan meminta pendaftaran alamat contoh di atas; ganti dengan domain CatetPacil yang sebenarnya.

Jika CAS menampilkan **Application Not Authorized to Use CAS**, biasanya service callback belum diizinkan atau alamat yang dipakai tidak sama persis dengan yang didaftarkan. Pesan tersebut berasal dari pengaturan akses di CAS UI, sehingga perubahan kode aplikasi saja tidak bisa memberikan izin itu.

Jangan mengirim kata sandi UI, tiket CAS, atau URL callback yang memuat `ticket=...` ke orang lain. Jika muncul error, kirim tangkapan layar yang tidak memperlihatkan tiket login.
