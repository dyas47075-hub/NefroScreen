# Hasil Pengujian Black Box dan White Box

| No | Fitur | Skenario pengujian | Hasil yang diharapkan | Hasil |
|---|---|---|---|---|
| 1 | Kelola pengguna | Tenaga kesehatan membuka daftar pengguna | Sistem menolak dengan kode 403 | Valid |
| 2 | Persetujuan akun | Admin menyetujui pemohon | Pemohon dapat login setelah disetujui | Valid |
| 3 | Persetujuan akun | Admin menolak pemohon dengan alasan | Pemohon melihat alasan penolakan saat login | Valid |
| 4 | Kelola pengguna | Admin menonaktifkan lalu mengaktifkan akun | Status berubah sesuai tindakan | Valid |
| 5 | Kelola pengguna | Menyetujui pengguna yang tidak ada | Sistem menolak dengan kode 404 | Valid |
| 6 | Kelola pengguna | Pengguna sudah melakukan 2 skrining | Daftar pengguna menampilkan jumlah skrining 2 | Valid |
| 7 | Dashboard admin | Ringkasan skrining | Hanya tanggal dan kategori, tanpa data klinis pasien | Valid |
| 8 | Privasi | Admin membuka daftar skrining pasien | Sistem menolak dengan kode 403 | Valid |
| 9 | Log aktivitas | Admin login dan menyetujui akun | Kedua aktivitas tercatat di log | Valid |
| 10 | Log aktivitas | Filter jenis Masuk | Hanya aktivitas jenis Masuk yang tampil | Valid |
| 11 | Info model | Tenaga kesehatan membuka info model | Sistem menolak dengan kode 403 | Valid |
| 12 | Konten | Fitur berita dihapus | Endpoint berita tidak tersedia lagi | Valid |
| 13 | Konfigurasi | Halaman masuk memuat nama dan tagline tanpa login | Konfigurasi publik tersedia | Valid |
| 14 | Skema model | Form dibentuk dari manifest | Endpoint skema memuat 13 isian dan grup | Valid |
| 15 | Skema model | Akses skema tanpa login | Sistem menolak dengan kode 401 | Valid |
| 16 | Registrasi | Data valid | Akun dibuat dengan status menunggu persetujuan | Valid |
| 17 | Registrasi | Semua kolom kosong | Sistem menolak dengan pesan kolom wajib diisi | Valid |
| 18 | Registrasi | Username memuat huruf besar dan spasi | Sistem menolak (format tidak valid) | Valid |
| 19 | Registrasi | Password tanpa angka | Sistem menolak dengan pesan aturan password | Valid |
| 20 | Registrasi | Email tidak valid | Sistem menolak dengan pesan format email | Valid |
| 21 | Registrasi | Username sudah dipakai | Sistem menolak dengan kode 409 | Valid |
| 22 | Registrasi | Email sudah terdaftar | Sistem menolak dengan kode 409 | Valid |
| 23 | Login | Akun berstatus menunggu | Sistem menolak dan menampilkan pesan menunggu persetujuan | Valid |
| 24 | Login | Password salah | Sistem menolak dengan pesan username atau password salah | Valid |
| 25 | Login | Username tidak terdaftar | Pesan sama dengan password salah (tidak membocorkan akun) | Valid |
| 26 | Login | Kredensial benar | Login berhasil dan cookie sesi HttpOnly diset | Valid |
| 27 | Login | Akun nonaktif dengan alasan penolakan | Sistem menolak dan menampilkan alasan | Valid |
| 28 | Login | Lima kali password salah berturut-turut | Percobaan keenam diblokir sementara (429) | Valid |
| 29 | Sesi | Akses profil tanpa login | Sistem menolak dengan kode 401 | Valid |
| 30 | Logout | Pengguna keluar | Sesi dihapus dan akses berikutnya ditolak | Valid |
| 31 | Keamanan | Permintaan POST tanpa header keamanan | Sistem menolak dengan kode 403 | Valid |
| 32 | Edit profil | Data valid | Profil tersimpan dan data baru ditampilkan | Valid |
| 33 | Ganti password | Password lama benar dan password baru valid | Password berubah dan login lama gagal | Valid |
| 34 | Ganti password | Password lama salah | Sistem menolak dengan pesan password lama salah | Valid |
| 35 | Fleksibilitas | Model hipertensi dipasang (pkl + manifest) | Skema form, nama aplikasi, dan halaman berubah otomatis | Valid |
| 36 | Fleksibilitas | Skrining memakai model lain | Isian divalidasi menurut manifest baru dan hasil dihitung dari pkl baru | Valid |
| 37 | Fleksibilitas | Isian milik model lama dikirim ke model baru | Sistem menolak karena isian wajib model baru kosong | Valid |
| 38 | Fleksibilitas | Info model setelah ganti model | Jenis model dan daftar fitur mengikuti model baru | Valid |
| 39 | Fleksibilitas | Manifest tidak mencakup fitur model | Pemuatan ditolak dengan pesan fitur hilang | Valid |
| 40 | Fleksibilitas | Manifest khusus tanpa bundle | Ditolak, placeholder hanya untuk manifest CKD bawaan | Valid |
| 41 | Keamanan manifest | Rumus berisi pemanggilan fungsi berbahaya | Ekspresi ditolak | Valid |
| 42 | Validasi manifest | Tipe isian tidak dikenal | Manifest ditolak dengan pesan tipe tidak dikenal | Valid |
| 43 | Validasi manifest | show_if merujuk isian yang belum didefinisikan | Manifest ditolak | Valid |
| 44 | Validasi manifest | Dua isian dengan key sama | Manifest ditolak | Valid |
| 45 | White box | Rumus BMI = berat / (tinggi/100)^2 | BMI 78 kg dan 169 cm adalah 27,3 | Valid |
| 46 | White box | Rekode skip-pattern | Tanpa diabetes insulin dan obat 0, tanpa merokok status 'tidak sama sekali' | Valid |
| 47 | White box | Pengkodean jenis kelamin | Laki-laki menjadi Male dan Perempuan menjadi Female | Valid |
| 48 | White box | Pengkodean biner | Ya menjadi 1,0 dan Tidak menjadi 0,0 | Valid |
| 49 | White box | Skor placeholder | Probabilitas naik seiring usia | Valid |
| 50 | White box | Kategori memakai ambang | Probabilitas di atas ambang = Tinggi, di bawah = Rendah | Valid |
| 51 | White box | Probabilitas | Selalu di antara 0 dan 1 | Valid |
| 52 | Bundle model | Memuat berkas .pkl dengan struktur Bagian 18 | Mode berubah menjadi bundle dan versi memuat hash berkas | Valid |
| 53 | Bundle model | Berkas dict tidak dikenali | Pemuatan ditolak dengan pesan format tidak dikenali | Valid |
| 54 | Bundle model | Probabilitas = sigmoid(koef x margin + intersep) | Cocok dengan perhitungan manual | Valid |
| 55 | Bundle model | Penjelasan SHAP | Jumlah kontribusi ditambah bias sama dengan margin XGBoost | Valid |
| 56 | Bundle model | Kontribusi fitur kategorik digabung | Jenis kelamin dan perokok saat ini muncul sekali dengan label Indonesia | Valid |
| 57 | Bundle model | Nilai di luar rentang data pelatihan | Peringatan ditampilkan bersama hasil | Valid |
| 58 | Skrining via API | Bundle model dimuat | Respons menandai mode bundle dan versi model | Valid |
| 59 | Form skrining | Semua data valid | Hasil tersimpan dengan kode pasien otomatis dan kategori risiko | Valid |
| 60 | Form skrining | Berat 78 kg dan tinggi 169 cm | BMI dihitung otomatis 27,3 | Valid |
| 61 | Form skrining | Dua pasien baru berturut-turut | Kode pasien bertambah PSN-0001 lalu PSN-0002 | Valid |
| 62 | Form skrining | Skrining ulang dengan kode pasien lama | Data tercatat pada kode yang sama | Valid |
| 63 | Form skrining | Kode pasien yang tidak ada | Sistem menolak dengan kode 404 | Valid |
| 64 | Form skrining | Usia 17 tahun (di bawah batas 18) | Sistem menolak (di luar rentang) | Valid |
| 65 | Form skrining | Usia 81 tahun (di atas batas 80) | Sistem menolak (di luar rentang) | Valid |
| 66 | Form skrining | Usia tepat 18 dan 80 tahun | Sistem menerima kedua nilai batas | Valid |
| 67 | Form skrining | Asam urat berisi teks | Sistem menolak dengan pesan harus berupa angka | Valid |
| 68 | Form skrining | Asam urat ditulis dengan koma (7,8) | Sistem menerima sebagai 7,8 | Valid |
| 69 | Form skrining | Diastolik lebih besar dari sistolik | Sistem menolak dengan pesan perbandingan tekanan darah | Valid |
| 70 | Form skrining | Asam urat tidak diisi | Sistem menolak dengan pesan kolom wajib diisi | Valid |
| 71 | Form skrining | Jenis kelamin di luar pilihan | Sistem menolak dengan pesan pilihan tidak valid | Valid |
| 72 | Form skrining | Diabetes Ya tanpa isian insulin dan obat oral | Sistem menolak (isian bersyarat wajib) | Valid |
| 73 | Form skrining | Diabetes Tidak dengan insulin diisi | Isian bersyarat diabaikan dan disimpan kosong | Valid |
| 74 | Form skrining | Pernah merokok Ya tanpa status saat ini | Sistem menolak (isian bersyarat wajib) | Valid |
| 75 | Form skrining | Pernah merokok Ya dengan status Kadang-kadang | Data tersimpan | Valid |
| 76 | Riwayat | Dua tenaga kesehatan masing-masing skrining | Setiap pengguna hanya melihat data miliknya | Valid |
| 77 | Hasil skrining | Membuka hasil milik pengguna lain | Sistem menolak dengan kode 404 | Valid |
| 78 | Skrining | Kirim data tanpa login | Sistem menolak dengan kode 401 | Valid |
| 79 | Skrining | Admin mencoba membuat skrining | Sistem menolak dengan kode 403 (khusus tenaga kesehatan) | Valid |
| 80 | Riwayat | Kolom ringkas dari manifest | Respons memuat Usia, Jenis kelamin, TD, dan Asam urat | Valid |

Ringkasan: 80 dari 80 skenario valid.
