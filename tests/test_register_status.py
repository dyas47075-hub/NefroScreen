from .conftest import REG, login


def test_status_pendaftaran(client):
    """Notifikasi | Pendaftar memeriksa status dengan token | Status menunggu"""
    t = client.post("/api/auth/register", json=REG).json()["status_token"]
    r = client.post("/api/auth/register-status", json={"token": t})
    assert r.status_code == 200 and r.json()["status"] == "menunggu"
    assert client.post("/api/auth/register-status", json={"token": "palsu"}).status_code == 404


def test_token_status_bukan_sesi(client, db):
    """Keamanan | Token status dipakai sebagai sesi | Ditolak"""
    from app.models import User
    t = client.post("/api/auth/register", json=REG).json()["status_token"]
    db.query(User).update({"status": "aktif"})
    db.commit()
    assert client.post("/api/auth/register-status", json={"token": t}).json()["status"] == "aktif"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401
    assert login(client, REG["username"], REG["password"]).status_code == 200
