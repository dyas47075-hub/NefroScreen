from .conftest import REG, login, mk_user


def test_register_valid(client):
    """Registrasi | Data valid | Akun dibuat dengan status menunggu persetujuan"""
    r = client.post("/api/auth/register", json=REG)
    assert r.status_code == 201 and r.json()["status"] == "menunggu" and r.json()["role"] == "nakes"


def test_register_empty(client):
    """Registrasi | Semua kolom kosong | Sistem menolak dengan pesan kolom wajib diisi"""
    r = client.post("/api/auth/register", json={})
    assert r.status_code == 422 and "wajib diisi" in r.json()["detail"]


def test_register_username_format(client):
    """Registrasi | Username memuat huruf besar dan spasi | Sistem menolak (format tidak valid)"""
    r = client.post("/api/auth/register", json={**REG, "username": "Budi S"})
    assert r.status_code == 422 and "username" in r.json()["detail"].lower()


def test_register_weak_password(client):
    """Registrasi | Password tanpa angka | Sistem menolak dengan pesan aturan password"""
    r = client.post("/api/auth/register", json={**REG, "password": "hanyahuruf"})
    assert r.status_code == 422 and "huruf serta angka" in r.json()["detail"]


def test_register_bad_email(client):
    """Registrasi | Email tidak valid | Sistem menolak dengan pesan format email"""
    assert client.post("/api/auth/register", json={**REG, "email": "bukan-email"}).status_code == 422


def test_register_duplicate_username(client):
    """Registrasi | Username sudah dipakai | Sistem menolak dengan kode 409"""
    client.post("/api/auth/register", json=REG)
    r = client.post("/api/auth/register", json={**REG, "email": "lain@rs.id"})
    assert r.status_code == 409


def test_register_duplicate_email(client):
    """Registrasi | Email sudah terdaftar | Sistem menolak dengan kode 409"""
    client.post("/api/auth/register", json=REG)
    assert client.post("/api/auth/register", json={**REG, "username": "budi.t"}).status_code == 409


def test_login_pending_rejected(client):
    """Login | Akun berstatus menunggu | Sistem menolak dan menampilkan pesan menunggu persetujuan"""
    client.post("/api/auth/register", json=REG)
    r = login(client, "budi.s")
    assert r.status_code == 403 and "menunggu" in r.json()["detail"]


def test_login_wrong_password(client, db):
    """Login | Password salah | Sistem menolak dengan pesan username atau password salah"""
    mk_user(db, "dr.rina")
    r = login(client, "dr.rina", "salah12345")
    assert r.status_code == 401 and "salah" in r.json()["detail"]


def test_login_unknown_user(client):
    """Login | Username tidak terdaftar | Pesan sama dengan password salah (tidak membocorkan akun)"""
    r = login(client, "tidakada")
    assert r.status_code == 401 and "salah" in r.json()["detail"]


def test_login_success_cookie(client, db):
    """Login | Kredensial benar | Login berhasil dan cookie sesi HttpOnly diset"""
    mk_user(db, "dr.rina")
    r = login(client, "dr.rina")
    assert r.status_code == 200 and "httponly" in r.headers["set-cookie"].lower() and "samesite=strict" in r.headers["set-cookie"].lower()


def test_login_deactivated(client, db):
    """Login | Akun nonaktif dengan alasan penolakan | Sistem menolak dan menampilkan alasan"""
    u = mk_user(db, "dr.rina", status="nonaktif"); u.alasan_penolakan = "STR tidak valid"; db.commit()
    r = login(client, "dr.rina")
    assert r.status_code == 403 and "STR tidak valid" in r.json()["detail"]


def test_login_rate_limit(client, db):
    """Login | Lima kali password salah berturut-turut | Percobaan keenam diblokir sementara (429)"""
    mk_user(db, "dr.rina")
    for _ in range(5):
        login(client, "dr.rina", "salah12345")
    assert login(client, "dr.rina", "Rahasia123").status_code == 429


def test_me_requires_login(client):
    """Sesi | Akses profil tanpa login | Sistem menolak dengan kode 401"""
    assert client.get("/api/auth/me").status_code == 401


def test_logout(nakes):
    """Logout | Pengguna keluar | Sesi dihapus dan akses berikutnya ditolak"""
    assert nakes.post("/api/auth/logout").status_code == 204
    nakes.cookies.clear()
    assert nakes.get("/api/auth/me").status_code == 401


def test_csrf_header_required(client, db):
    """Keamanan | Permintaan POST tanpa header keamanan | Sistem menolak dengan kode 403"""
    mk_user(db, "dr.rina")
    r = client.post("/api/auth/login", json={"username": "dr.rina", "password": "Rahasia123"}, headers={"X-Requested-With": ""})
    assert r.status_code == 403


def test_edit_profile(nakes):
    """Edit profil | Data valid | Profil tersimpan dan data baru ditampilkan"""
    r = nakes.put("/api/auth/me", json={"nama": "Dr. Rina Baru", "profesi": "Perawat", "email": "baru@rs.id", "str_no": "99999", "faskes": "Klinik Baru"})
    assert r.status_code == 200 and r.json()["nama"] == "Dr. Rina Baru" and nakes.get("/api/auth/me").json()["faskes"] == "Klinik Baru"


def test_change_password(nakes, db):
    """Ganti password | Password lama benar dan password baru valid | Password berubah dan login lama gagal"""
    assert nakes.post("/api/auth/password", json={"password_lama": "Rahasia123", "password_baru": "BaruAman456"}).status_code == 204
    nakes.cookies.clear()
    assert login(nakes, "dr.rina", "Rahasia123").status_code == 401 and login(nakes, "dr.rina", "BaruAman456").status_code == 200


def test_change_password_wrong_old(nakes):
    """Ganti password | Password lama salah | Sistem menolak dengan pesan password lama salah"""
    r = nakes.post("/api/auth/password", json={"password_lama": "salah12345", "password_baru": "BaruAman456"})
    assert r.status_code == 400
