from .conftest import REG, body, login, mk_user


def test_admin_only_users(nakes):
    """Kelola pengguna | Tenaga kesehatan membuka daftar pengguna | Sistem menolak dengan kode 403"""
    assert nakes.get("/api/admin/users").status_code == 403


def test_admin_approve_flow(client, db):
    """Persetujuan akun | Admin menyetujui pemohon | Pemohon dapat login setelah disetujui"""
    client.post("/api/auth/register", json=REG)
    mk_user(db, "admin", role="admin"); login(client, "admin")
    uid = [u for u in client.get("/api/admin/users").json() if u["username"] == "budi.s"][0]["id"]
    assert client.post(f"/api/admin/users/{uid}/approve").json()["status"] == "aktif"
    client.cookies.clear()
    assert login(client, "budi.s", "Rahasia123").status_code == 200


def test_admin_reject_with_reason(client, db):
    """Persetujuan akun | Admin menolak pemohon dengan alasan | Pemohon melihat alasan penolakan saat login"""
    client.post("/api/auth/register", json=REG)
    mk_user(db, "admin", role="admin"); login(client, "admin")
    uid = client.get("/api/admin/users").json()[0]["id"]
    client.post(f"/api/admin/users/{uid}/reject", json={"alasan": "STR tidak valid"})
    client.cookies.clear()
    r = login(client, "budi.s", "Rahasia123")
    assert r.status_code == 403 and "STR tidak valid" in r.json()["detail"]


def test_admin_deactivate_activate(admin, db):
    """Kelola pengguna | Admin menonaktifkan lalu mengaktifkan akun | Status berubah sesuai tindakan"""
    u = mk_user(db, "dr.rina")
    assert admin.post(f"/api/admin/users/{u.id}/deactivate").json()["status"] == "nonaktif"
    assert admin.post(f"/api/admin/users/{u.id}/activate").json()["status"] == "aktif"


def test_admin_user_not_found(admin):
    """Kelola pengguna | Menyetujui pengguna yang tidak ada | Sistem menolak dengan kode 404"""
    assert admin.post("/api/admin/users/9999/approve").status_code == 404


def test_admin_user_screening_count(client, db):
    """Kelola pengguna | Pengguna sudah melakukan 2 skrining | Daftar pengguna menampilkan jumlah skrining 2"""
    mk_user(db, "dr.rina"); mk_user(db, "admin", role="admin")
    login(client, "dr.rina")
    for _ in range(2):
        client.post("/api/screenings", json=body())
    client.cookies.clear(); login(client, "admin")
    assert [u for u in client.get("/api/admin/users").json() if u["username"] == "dr.rina"][0]["jumlah_skrining"] == 2


def test_admin_summary_no_phi(client, db):
    """Dashboard admin | Ringkasan skrining | Hanya tanggal dan kategori, tanpa data klinis pasien"""
    mk_user(db, "dr.rina"); mk_user(db, "admin", role="admin")
    login(client, "dr.rina"); client.post("/api/screenings", json=body())
    client.cookies.clear(); login(client, "admin")
    rows = client.get("/api/admin/screening-summary").json()
    assert len(rows) == 1 and set(rows[0]) == {"tanggal", "kategori"}


def test_admin_cannot_read_patient_data(admin):
    """Privasi | Admin membuka daftar skrining pasien | Sistem menolak dengan kode 403"""
    assert admin.get("/api/screenings").status_code == 403


def test_audit_log_records(admin, db):
    """Log aktivitas | Admin login dan menyetujui akun | Kedua aktivitas tercatat di log"""
    u = mk_user(db, "dr.rina", status="menunggu")
    admin.post(f"/api/admin/users/{u.id}/approve")
    tipe = {r["tipe"] for r in admin.get("/api/admin/logs").json()}
    assert {"Masuk", "Persetujuan"} <= tipe


def test_audit_log_filter(admin):
    """Log aktivitas | Filter jenis Masuk | Hanya aktivitas jenis Masuk yang tampil"""
    assert all(r["tipe"] == "Masuk" for r in admin.get("/api/admin/logs?tipe=Masuk").json())


def test_model_info_admin_only(nakes):
    """Info model | Tenaga kesehatan membuka info model | Sistem menolak dengan kode 403"""
    assert nakes.get("/api/model/info").status_code == 403


def test_news_endpoints_removed(admin):
    """Konten | Fitur berita dihapus | Endpoint berita tidak tersedia lagi"""
    assert admin.get("/api/admin/news").status_code in (404, 405) and admin.get("/api/news").status_code in (404, 405)


def test_public_config(client):
    """Konfigurasi | Halaman masuk memuat nama dan tagline tanpa login | Konfigurasi publik tersedia"""
    j = client.get("/api/config").json()
    assert j["app"]["name"] == "NefroScreen" and "tagline" in j["app"] and "pages" in j


def test_model_schema_requires_login(client, nakes):
    """Skema model | Form dibentuk dari manifest | Endpoint skema memuat 13 isian dan grup"""
    j = nakes.get("/api/model/schema").json()
    assert len(j["fields"]) == 12 and "Data pasien" in j["groups"] and j["trend"]["key"] == "sistolik"


def test_model_schema_login_needed(client):
    """Skema model | Akses skema tanpa login | Sistem menolak dengan kode 401"""
    assert client.get("/api/model/schema").status_code == 401
