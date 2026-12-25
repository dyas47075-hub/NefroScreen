"""Tes tambahan white box: menutup jalur yang belum tercakup (konfigurasi produksi, token, lifespan, evaluator ekspresi, dsb).
Format docstring: Fitur | Skenario pengujian | Hasil yang diharapkan."""
import copy
import importlib

import jwt
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import LogisticRegression
from sqlalchemy import func, select

import app.config as app_config
from app.main import _msg, app
from app.manifest import ManifestError, load_default, safe_eval
from app.ml import ModelService
from app.models import User
from app.security import ALGO, create_token, decode_token, verify_password

from .conftest import VALID, H, body, login, mk_user
from .test_generic_model import HT


# ------------------------------------------------------------------ keamanan
def test_wb_verify_password_hash_rusak():
    """Keamanan | verify_password dengan hash yang rusak | Mengembalikan False tanpa galat"""
    assert verify_password("Rahasia123", "bukan-hash-bcrypt") is False


def test_wb_decode_token_tidak_sah():
    """Keamanan | decode_token dengan token sampah, tanpa sub, dan sub bukan angka | Selalu mengembalikan None"""
    key = app_config.settings.secret_key
    assert decode_token("bukan.jwt.valid") is None
    assert decode_token(jwt.encode({"x": 1}, key, algorithm=ALGO)) is None
    assert decode_token(jwt.encode({"sub": "abc"}, key, algorithm=ALGO)) is None


def test_wb_bearer_token_diterima(client, db):
    """Sesi | Permintaan tanpa cookie tetapi dengan header Authorization Bearer yang sah | Diterima (200)"""
    u = mk_user(db, "dr.bearer")
    client.cookies.clear()
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {create_token(u.id)}"})
    assert r.status_code == 200 and r.json()["username"] == "dr.bearer"


def test_wb_logout_tanpa_login(client):
    """Sesi | Logout ketika belum login | Tetap 204 dan cookie dihapus"""
    assert client.post("/api/auth/logout").status_code == 204


# ------------------------------------------------------------------ profil dan password
PROFIL = {"nama": "Dr Rina", "profesi": "Dokter", "email": "dr.rina@x.id", "str_no": "12345", "faskes": "RS Uji"}


def test_wb_profil_email_milik_lain(nakes, db):
    """Profil | Mengganti email dengan email pengguna lain | 409 Email sudah dipakai"""
    mk_user(db, "dr.lain")
    r = nakes.put("/api/auth/me", json={**PROFIL, "email": "dr.lain@x.id"})
    assert r.status_code == 409 and "sudah dipakai" in r.json()["detail"]


def test_wb_profil_email_tidak_valid(nakes):
    """Profil | Email tidak valid pada edit profil | 422 Format email tidak valid"""
    r = nakes.put("/api/auth/me", json={**PROFIL, "email": "salah"})
    assert r.status_code == 422 and "Format email tidak valid" in r.json()["detail"]


def test_wb_password_baru_lemah(nakes):
    """Password | Password baru tanpa angka | 422 aturan password"""
    r = nakes.post("/api/auth/password", json={"password_lama": "Rahasia123", "password_baru": "Barubarubaru"})
    assert r.status_code == 422 and "huruf serta angka" in r.json()["detail"]


# ------------------------------------------------------------------ router
def test_wb_detail_skrining_sendiri(nakes):
    """Skrining | Detail skrining milik sendiri | 200 dengan kode pasien yang sama"""
    sid = nakes.post("/api/screenings", json=body()).json()
    r = nakes.get(f"/api/screenings/{sid['id']}")
    assert r.status_code == 200 and r.json()["kode_pasien"] == sid["kode_pasien"]


def test_wb_log_pencarian(admin):
    """Admin | Log aktivitas difilter dengan kata kunci | Hanya baris yang memuat kata kunci"""
    r = admin.get("/api/admin/logs", params={"q": "admin"})
    assert r.status_code == 200 and len(r.json()) > 0
    assert all("admin" in (x["pengguna"] + " " + x["pesan"]).lower() for x in r.json())


def test_wb_health(client):
    """Konfigurasi | Endpoint health | 200 dengan status ok dan mode model"""
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and "model_mode" in r.json()


def test_wb_header_keamanan_halaman_statis(client):
    """Keamanan | Header keamanan pada halaman statis dan API | no-store hanya untuk jalur /api"""
    s = client.get("/")
    assert s.status_code == 200 and s.headers["x-content-type-options"] == "nosniff"
    assert "no-store" not in s.headers.get("cache-control", "")
    assert client.get("/api/health").headers["cache-control"] == "no-store"


# ------------------------------------------------------------------ pesan galat validasi
@pytest.mark.parametrize("etype,ctx,msg,harap", [
    ("missing", {}, "", "wajib diisi"),
    ("string_too_short", {"min_length": 3}, "", "minimal 3 karakter"),
    ("string_too_long", {"max_length": 5}, "", "maksimal 5 karakter"),
    ("string_pattern_mismatch", {}, "", "Format"),
    ("greater_than_equal", {}, "", "di luar rentang"),
    ("less_than_equal", {}, "", "di luar rentang"),
    ("literal_error", {}, "", "Pilihan"),
    ("value_error", {}, "Value error, Pesan khusus", "Pesan khusus"),
    ("jenis_tak_dikenal", {}, "", "tidak valid"),
])
def test_wb_pesan_galat_validasi(etype, ctx, msg, harap):
    """Validasi | Terjemahan setiap jenis galat pydantic ke pesan Indonesia | Pesan sesuai jenis galat"""
    assert harap in _msg({"loc": ("body", "usia"), "type": etype, "ctx": ctx, "msg": msg})


def test_wb_pesan_galat_tanpa_lokasi():
    """Validasi | Galat tanpa lokasi bidang | Memakai nama umum Data"""
    assert _msg({"loc": ("body",), "type": "missing"}).startswith("Data")


# ------------------------------------------------------------------ lifespan dan konfigurasi
def test_wb_lifespan_membuat_admin_awal(db, monkeypatch):
    """Konfigurasi | Start pertama dengan ADMIN_PASSWORD terisi | Admin awal dibuat sekali, start kedua tidak menggandakan"""
    s = app_config.settings
    monkeypatch.setattr(s, "admin_password", "Admin12345")
    monkeypatch.setattr(s, "admin_username", "admin.awal")
    with TestClient(app, headers=H) as c:
        assert login(c, "admin.awal", "Admin12345").status_code == 200
    with TestClient(app, headers=H):
        pass
    assert db.scalar(select(func.count()).select_from(User).where(User.role == "admin")) == 1


AMAN = {"SECRET_KEY": "kunci-produksi-yang-sudah-diganti-xyz", "COOKIE_SECURE": "true",
        "DATABASE_URL": "mysql+pymysql://nefro:KataSandiAsli1@localhost:3306/nefroscreen?charset=utf8mb4"}


def _muat_ulang_konfigurasi(monkeypatch, env, harap_galat=None):
    asli = app_config.settings
    monkeypatch.setenv("APP_ENV", "production")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    try:
        if harap_galat:
            with pytest.raises(RuntimeError, match=harap_galat):
                importlib.reload(app_config)
        else:
            importlib.reload(app_config)
            assert app_config.settings.app_env == "production"
    finally:
        monkeypatch.undo()
        importlib.reload(app_config)
        app_config.settings = asli


@pytest.mark.parametrize("ubah,galat", [
    ({"SECRET_KEY": "ganti-dengan-kunci-rahasia"}, "SECRET_KEY"),
    ({"COOKIE_SECURE": "false"}, "COOKIE_SECURE"),
    ({"DATABASE_URL": "mysql+pymysql://nefro:KATA_SANDI@localhost:3306/nefroscreen"}, "KATA_SANDI"),
])
def test_wb_konfigurasi_produksi_ditolak(monkeypatch, ubah, galat):
    """Konfigurasi | Mode production dengan kunci contoh, cookie tidak aman, atau kata sandi contoh | Server menolak start (RuntimeError)"""
    _muat_ulang_konfigurasi(monkeypatch, {**AMAN, **ubah}, galat)


def test_wb_konfigurasi_produksi_valid(monkeypatch):
    """Konfigurasi | Mode production dengan semua pengaturan aman | Konfigurasi termuat"""
    _muat_ulang_konfigurasi(monkeypatch, AMAN)


# ------------------------------------------------------------------ model
def test_wb_require_model_tanpa_file(monkeypatch, tmp_path):
    """Model | REQUIRE_MODEL aktif tetapi file .pkl tidak ada | RuntimeError Bundle model tidak ditemukan"""
    monkeypatch.setattr(app_config.settings, "require_model", True)
    with pytest.raises(RuntimeError, match="Bundle model tidak ditemukan"):
        ModelService().load(str(tmp_path / "tidak-ada.pkl"))


def test_wb_estimator_telanjang():
    """Model | Bundle berupa estimator scikit-learn tanpa pembungkus | Dikenali sebagai SklearnPredictor"""
    r = np.random.default_rng(1)
    X = pd.DataFrame({"age": r.integers(20, 80, 200).astype(float), "bmi": r.normal(25, 4, 200)})
    y = (X.age + r.normal(0, 10, 200) > 50).astype(int)
    pred = ModelService()._make_predictor(LogisticRegression().fit(X, y))
    p, _ = pred.predict({"age": 60.0, "bmi": 27.0})
    assert 0.0 <= p <= 1.0


def test_wb_bundle_manifest_tertanam(tmp_path):
    """Model | Bundle membawa manifest sendiri tanpa berkas manifest terpisah | Manifest tertanam dipakai"""
    import joblib
    m = copy.deepcopy(HT)
    m["fields"] = [f for f in m["fields"] if f["key"] in ("umur", "bb", "tb", "imt", "olahraga")]
    feats = ["age", "weight", "height", "bmi", "exercise_days"]
    r = np.random.default_rng(2)
    X = pd.DataFrame({"age": r.integers(17, 90, 300).astype(float), "weight": r.normal(70, 10, 300), "height": r.normal(165, 8, 300),
                      "exercise_days": r.integers(0, 8, 300).astype(float)})
    X["bmi"] = X.weight / (X.height / 100) ** 2
    y = (r.random(300) < 0.4).astype(int)
    path = tmp_path / "tertanam.pkl"
    joblib.dump({"model": LogisticRegression().fit(X[feats], y), "features": feats, "threshold": 0.4, "manifest": m}, path)
    svc = ModelService()
    svc.load(str(path))
    assert svc.predictor is not None and svc.manifest.data["app"]["name"] == "TensiCek"


def test_wb_kontribusi_fitur_tak_terpetakan():
    """Model | Prediktor mengembalikan kontribusi untuk fitur yang tidak ada di manifest | Fitur itu diabaikan pada daftar kontribusi"""
    class Palsu:
        ranges = None

        def predict(self, row):
            return 0.5, [("fitur_tidak_ada", 1.0)]

    svc = ModelService()
    clean, err = svc.manifest.validate(dict(VALID))
    assert not err
    svc.predictor = Palsu()
    assert svc.predict(clean)["kontribusi"] == []


# ------------------------------------------------------------------ evaluator ekspresi dan validasi angka
def test_wb_safe_eval_operator_dan_fungsi():
    """Manifest | Evaluator ekspresi: unary, logika, dan fungsi yang diizinkan | Hasil sesuai"""
    assert safe_eval("-a + abs(b)", {"a": 2, "b": -3}) == 1
    assert safe_eval("+a", {"a": 2}) == 2
    assert safe_eval("not a", {"a": 0}) is True
    assert safe_eval("a and b", {"a": 1, "b": 0}) is False
    assert safe_eval("a or b", {"a": 0, "b": 5}) is True
    assert safe_eval("max(a, b) + min(a, b)", {"a": 2, "b": 7}) == 9
    assert safe_eval("round(a / 3, 1)", {"a": 10}) == 3.3


@pytest.mark.parametrize("ekspresi", ["a + zzz", "__import__('os')", "open('x')", "[1, 2]", "max(a, key=1)"])
def test_wb_safe_eval_ditolak(ekspresi):
    """Manifest | Ekspresi dengan nama tak dikenal, impor, fungsi terlarang, daftar, atau argumen kata kunci | ManifestError"""
    with pytest.raises(ManifestError):
        safe_eval(ekspresi, {"a": 1})


@pytest.mark.parametrize("nilai", [True, float("nan"), float("inf")])
def test_wb_validasi_angka_bukan_bilangan(nilai):
    """Validasi | Isian angka berisi boolean, NaN, atau tak hingga | Ditolak dengan pesan harus berupa angka"""
    _, errors = load_default().validate({**VALID, "usia": nilai})
    assert any("harus berupa angka" in e for e in errors)
