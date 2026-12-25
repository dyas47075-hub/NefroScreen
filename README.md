# NefroScreen — Website Skrining Risiko Berbasis Model (FastAPI + MySQL)

Aplikasi web untuk tenaga kesehatan: mengisi parameter klinis pasien, mendapat **kategori risiko** dari model machine learning (.pkl)
beserta **penjelasan per pasien** (TreeSHAP untuk bundle XGBoost), menyimpan riwayat, dan memantau tren pasien.
Admin menyetujui akun, memantau dashboard, melihat info model, dan membaca log aktivitas.
Arsitektur mengikuti referensi: **FastAPI + MySQL + model .pkl**. Versi bawaan memasang model penelitian CKD (NHANES, XGBoost + Platt, τ = 0,35).

> Hasil adalah **skrining awal**, bukan diagnosis. Model CKD dilatih pada data NHANES (AS) dan belum divalidasi pada populasi Indonesia.

## Struktur
```
app/              FastAPI: main, routers/, models, schemas, security, ml (layanan model), manifest (pembentuk form)
app/manifests/    ckd.json = manifest bawaan model CKD
app/static/       index.html (antarmuka, dibentuk dari skema API)
models/           letakkan .pkl (dan opsional .manifest.json) di sini
examples/         contoh model lain (hipertensi, sintetis) untuk memperlihatkan fleksibilitas
scripts/          create_admin.py, export_bundle_cell.py
tests/            pytest (black box + white box) dan e2e_playwright.py     docs/hasil_pengujian.md (laporan otomatis)
schema.sql        skema MySQL                                               Dockerfile, docker-compose.yml
```

## Menjalankan (pengembangan)
```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # Windows: copy .env.example .env; ganti KATA_SANDI, siapkan MySQL (bagian berikut)
uvicorn app.main:app --reload                            # buka http://127.0.0.1:8000
```
Dokumentasi API interaktif: `http://127.0.0.1:8000/api/docs` (nonaktif di production).

## Database MySQL (bawaan)
Secara bawaan aplikasi memakai MySQL (`DATABASE_URL` di `.env.example`); ganti `KATA_SANDI` dengan kata sandi pengguna `nefro`:
```
DATABASE_URL=mysql+pymysql://nefro:KATA_SANDI@localhost:3306/nefroscreen?charset=utf8mb4
```
Untuk mencoba cepat tanpa MySQL (hanya pengembangan), ganti menjadi `DATABASE_URL=sqlite:///./nefroscreen.db`.
1. Buat basis data dan pengguna: `mysql -u root -p < schema.sql` lalu `CREATE USER 'nefro'@'%' IDENTIFIED BY '...'; GRANT ALL ON nefroscreen.* TO 'nefro'@'%';`
   (atau biarkan aplikasi membuat tabel otomatis saat start pertama).
2. `python -m scripts.create_admin` untuk membuat admin (atau isi `ADMIN_PASSWORD` di `.env` agar admin dibuat otomatis saat start pertama; hapus nilainya sesudahnya).
3. Dengan Docker: isi `DB_PASSWORD`, `DB_ROOT_PASSWORD`, `SECRET_KEY` di `.env`, taruh bundle di `models/`, lalu `docker compose up -d --build`.

Seluruh 80 tes pytest awal dan uji browser end-to-end sudah dijalankan terhadap **MariaDB 10.11** (kompatibel MySQL). 119 tes pytest (termasuk tes white box tambahan) juga lulus terhadap **MySQL 8.0.46**, dan alur lengkap (tabel dibuat otomatis pada database kosong, admin awal, daftar, persetujuan, login, skrining dengan model asli) sudah dicek lewat API. Uji browser end-to-end dan `docker compose` belum dijalankan pada MySQL 8.

## Memasang model sebenarnya (CKD)
1. Salin `xgboost_ckd_APP_FINAL.pkl` hasil notebook ke `models/`.
2. Pasang **versi pustaka yang sama** dengan `bundle["versions"]` (scikit-learn, xgboost, pandas, numpy), karena .pkl peka versi.
3. Mulai ulang server. Halaman **Info Model** (admin) harus menampilkan *Terhubung (bundle model)*.
Tanpa bundle, server memakai **mode placeholder** (skor demo) dan menandainya di halaman Hasil dan Info Model; hanya manifest CKD bawaan yang boleh berjalan seperti itu.
`REQUIRE_MODEL=true` membuat server menolak start tanpa bundle (disarankan di produksi).

## Fleksibel untuk model lain (dataset atau metode berbeda)
Website tidak terikat pada CKD. **Form, validasi, rekode ke fitur model, kolom riwayat, teks hasil, dan nama aplikasi dibentuk dari satu berkas manifest JSON.**
Mengganti model = mengganti **.pkl + manifest**; tanpa mengubah kode.

**Cara pasang model baru**
1. Siapkan `models/nama_model.pkl` dan `models/nama_model.manifest.json` (manifest dicari otomatis di samping .pkl; atau set `MANIFEST_PATH`).
2. `MODEL_PATH=models/nama_model.pkl` di `.env`, lalu mulai ulang server. Server memeriksa manifest dan bundle saat start dan menolak bila tidak cocok.

**Contoh nyata:** `examples/hipertensi/` (model scikit-learn dan manifest hipertensi). Jalankan `python examples/make_example_model.py`, lalu
`MODEL_PATH=examples/hipertensi/hipertensi.pkl uvicorn app.main:app`.
Form, hasil, riwayat, dan info model langsung berubah; halaman Edukasi dan Hasil Penelitian CKD disembunyikan.

**Jenis bundle yang dikenali (kontrak bundle)**
| Jenis | Bentuk .pkl | Hasil |
|---|---|---|
| Bundle XGBoost penelitian | dict berisi `pre, selected_cols, xgb, platt_coef, platt_intercept, threshold_screen, all_features, feature_names_out` (opsional `ranges, final_metrics, versions`) | probabilitas Platt + penjelasan TreeSHAP + peringatan di luar rentang |
| Model scikit-learn / Pipeline | objek dengan `predict_proba`, atau dict `{"model", "features", "threshold"[, "explain"]}` | probabilitas; penjelasan hanya bila disediakan fungsi `explain(df) -> {fitur: kontribusi}` |
Format lain ditolak dengan pesan jelas. Fitur pada `all_features`/`features` harus tercakup oleh manifest (`feature` pada tiap isian).

**Isi manifest** (lihat `app/manifests/ckd.json` sebagai contoh lengkap)
| Bagian | Fungsi |
|---|---|
| `app` | nama, tagline, deskripsi, disclaimer, dan tiga sorotan di halaman masuk |
| `target` | nama kondisi (`label`) dan singkatan (`short`) di judul dan teks hasil |
| `fields[]` | tiap isian: `key`, `feature` (nama kolom model), `label`, `group` (kartu form), `type` = `number` / `select` / `yesno` / `derived` |
| | `number`: `min`, `max`, `integer`, `unit`, `decimals`; `select`: `options[{label, model}]`; `yesno`: `model_yes`/`model_no` (bawaan 1,0 / 0,0) |
| | `derived`: `formula` (aritmetika aman, mis. BMI); `show_if` (isian bersyarat) dan `hidden_value` (nilai untuk model bila tersembunyi) |
| `constraints[]` | aturan antarisian, mis. `diastolik < sistolik` beserta pesannya |
| `list_columns[]` | kolom ringkas di tabel riwayat (`template` seperti `{sistolik}/{diastolik}`) |
| `trend` | isian numerik untuk grafik tren per pasien |
| `advice`, `interpretation`, `info` | saran tindak lanjut tinggi/rendah, teks "cara membaca hasil", kartu dan metrik di Info Model |
| `pages` | `edukasi`/`penelitian`: `false` menyembunyikan halaman statis yang khusus CKD |
| `threshold` | opsional; bila kosong memakai ambang dari bundle |

Rumus dan aturan dievaluasi oleh evaluator aman (tanpa `eval`) di server dan peramban; pemanggilan fungsi berbahaya ditolak.

**Batas fleksibilitas (jujur)**
- Hanya klasifikasi biner dengan probabilitas kelas positif. Regresi, multikelas, atau data berupa gambar/teks tidak didukung.
- Penjelasan per pasien otomatis hanya untuk bundle XGBoost; model lain tanpa penjelasan kecuali menyediakan fungsi `explain`.
- Teks halaman **Edukasi** dan **Hasil Penelitian** adalah konten statis CKD di `app/static/index.html`; untuk penyakit lain sembunyikan lewat `pages` atau ganti isinya.
- Skema data skrining disimpan sebagai JSON (`inputs`) beserta teks tampilan saat dibuat, sehingga riwayat lama tetap terbaca setelah model diganti; skrining lama tidak dihitung ulang dan membawa catatan versi model masing-masing.
- File .pkl dapat menjalankan kode saat dimuat: **hanya muat bundle dari sumber tepercaya**.

## Alur aplikasi
Daftar (status *menunggu*) → admin menyetujui di **Kelola Pengguna** → login → **Skrining** → **Hasil** (kategori, posisi terhadap ambang, faktor, saran)
→ **Riwayat** (filter, tren per pasien) → **Edukasi**, **Hasil Penelitian**, **Edit Profil**.
Admin: Dashboard, Kelola Pengguna, Info Model, Log Aktivitas.

## Endpoint utama
| Metode | Jalur | Akses |
|---|---|---|
| GET | /api/config | publik (nama aplikasi, teks login) |
| POST | /api/auth/register, /login, /logout | publik / sesi |
| GET, PUT | /api/auth/me ; POST /api/auth/password | login |
| GET | /api/model/schema | login (skema form dari manifest) |
| POST, GET | /api/screenings ; GET /api/screenings/{id} | tenaga kesehatan (data milik sendiri) |
| GET | /api/admin/users, /screening-summary, /logs ; POST users/{id}/approve\|reject\|deactivate\|activate | admin |
| GET | /api/model/info | admin |
| GET | /api/health | publik |

## Keamanan yang diterapkan
- Password di-hash **bcrypt**; sesi **JWT** dalam cookie `HttpOnly` + `SameSite=Strict` (+ `Secure` bila `COOKIE_SECURE=true`).
- Perlindungan CSRF: semua permintaan pengubah data wajib membawa header `X-Requested-With: nefroscreen`.
- Pembatasan percobaan login (5 gagal per 15 menit per username dan IP; di memori proses, gunakan Redis bila banyak worker).
- Kontrol akses per peran; admin **tidak** dapat membaca data klinis pasien (hanya ringkasan tanggal dan kategori).
- Validasi di server menurut manifest, pesan galat login seragam, header keamanan dan CSP tanpa `unsafe-eval`.
- Production: `APP_ENV=production` mewajibkan `SECRET_KEY` unik dan `COOKIE_SECURE=true`; layani lewat **HTTPS** (Nginx/Caddy).
- Data kesehatan tergolong data pribadi sensitif (UU PDP No. 27/2022): batasi data identitas, gunakan kode pasien, cadangkan basis data berkala.

## Pengujian
```bash
pip install -r requirements-dev.txt
pytest -q                          # 80 skenario
WRITE_REPORT=1 pytest -q           # menulis docs/hasil_pengujian.md (tabel black box dan white box untuk skripsi)
DATABASE_URL='mysql+pymysql://...' pytest -q   # menguji terhadap MySQL
```
Tes model memakai **bundle uji sintetis** (`tests/make_bundle.py`) hanya untuk memverifikasi alur kode (Platt, SHAP aditif, pengelompokan fitur);
tidak menguji kualitas model penelitian. `tests/test_generic_model.py` membuktikan penggantian model lewat pkl + manifest.

## Batasan yang perlu diketahui
- Kinerja model CKD pada populasi Indonesia belum diketahui; pada model ini usia sangat dominan (lihat halaman Hasil Penelitian).
- Rentang validasi form (mis. berat 20–250 kg) adalah batas kewajaran di manifest, bukan rentang data pelatihan; nilai di luar rentang pelatihan memunculkan peringatan.
- Fitur berita terkini sudah dihapus sesuai masukan pembimbing.

## Mengakses dan Memperbarui dari GitHub

Repositori: `https://github.com/dyas47075-hub/NefroScreen.git`

### 1. Mengakses & Menjalankan untuk Pengguna Baru (Clone)
File sensitif dan biner lokal (`.env`, `*.db`, `.venv/`, dan `models/*.pkl`) dikecualikan oleh `.gitignore`, sehingga pengguna baru perlu menyiapkan lingkungan lokal setelah clone:

```bash
git clone https://github.com/dyas47075-hub/NefroScreen.git
cd NefroScreen
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Selanjutnya:
1. Buat berkas `.env` (atur `DATABASE_URL`, `SECRET_KEY`, dan `ADMIN_PASSWORD` sementara untuk akun admin pertama).
2. Salin berkas model `.pkl` ke folder `models/` (opsional untuk mode placeholder CKD bawaan).
3. Jalankan server: `uvicorn app.main:app --reload`, lalu buka `http://127.0.0.1:8000`.

### 2. Mengambil Pembaruan Terbaru (Pull)
Untuk memperbarui salinan lokal ketika ada perubahan di repositori GitHub:

```bash
git pull origin main
pip install -r requirements.txt   # jalankan jika ada pembaruan dependensi
```

### 3. Mengirim Pembaruan ke GitHub (Kolaborator & Kontributor)
- **Akses langsung (Kolaborator)**: Pemilik repositori menambahkan akun GitHub kolaborator melalui menu **Settings → Collaborators** di repositori GitHub, atau mengatur visibilitas repositori sesuai kebutuhan.
- **Alur pembaruan yang disarankan**:
  ```bash
  git checkout -b fitur/nama-perubahan
  git add .
  git commit -m "deskripsi singkat perubahan"
  git push -u origin fitur/nama-perubahan
  ```
  Setelah itu buka GitHub dan buat **Pull Request** ke branch `main` (atau jalankan `git push origin main` jika diberi izin push langsung ke `main`).
- **Tanpa akses tulis langsung (Kontributor eksternal)**: Klik **Fork** di halaman GitHub, clone repositori fork Anda, buat branch perubahan, push ke fork, lalu ajukan **Pull Request** ke `dyas47075-hub/NefroScreen`.

> Jangan menghapus aturan pada `.gitignore` sebelum `git push` agar kredensial (`.env`), basis data lokal (`*.db`), dan `.venv/` tidak ikut terunggah.
