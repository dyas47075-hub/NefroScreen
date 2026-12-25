"""Konfigurasi aplikasi. Nilai dibaca dari variabel lingkungan atau berkas .env."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"            # development | production
    database_url: str = "mysql+pymysql://nefro:KATA_SANDI@localhost:3306/nefroscreen?charset=utf8mb4"
    secret_key: str = "ganti-dengan-kunci-rahasia-yang-panjang-dan-acak"
    access_token_minutes: int = 480
    cookie_secure: bool = False             # True bila dilayani lewat HTTPS
    model_path: str = "models/xgboost_ckd_APP_FINAL.pkl"
    manifest_path: str = ""                 # kosong = cari <model>.manifest.json di samping .pkl, lalu manifest bawaan
    require_model: bool = False             # True: aplikasi menolak start bila bundle tidak ada
    admin_username: str = "admin"
    admin_password: str = ""                # bila diisi, admin dibuat otomatis saat pertama start
    admin_email: str = "admin@nefroscreen.local"
    login_max_attempts: int = 5
    login_window_minutes: int = 15
    bcrypt_rounds: int = 12


settings = Settings()

if settings.app_env == "production":
    if settings.secret_key.startswith("ganti-dengan"):
        raise RuntimeError("SECRET_KEY wajib diganti pada mode production.")
    if not settings.cookie_secure:
        raise RuntimeError("COOKIE_SECURE=true wajib pada mode production (gunakan HTTPS).")
    if "KATA_SANDI" in settings.database_url:
        raise RuntimeError("DATABASE_URL masih memakai kata sandi contoh (KATA_SANDI); ganti pada mode production.")
