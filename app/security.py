import re
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import settings

COOKIE = "nefro_token"
ALGO = "HS256"


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt(rounds=settings.bcrypt_rounds)).decode("ascii")


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


def strong_password(pw: str) -> bool:
    return len(pw) >= 8 and bool(re.search(r"[A-Za-z]", pw)) and bool(re.search(r"\d", pw))


def create_token(user_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode({"sub": str(user_id), "exp": exp}, settings.secret_key, algorithm=ALGO)


def decode_token(token: str) -> int | None:
    try:
        return int(jwt.decode(token, settings.secret_key, algorithms=[ALGO])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


class LoginLimiter:
    """Pembatas percobaan login gagal (per username + IP), disimpan di memori proses."""

    def __init__(self):
        self.fails: dict[tuple[str, str], list[float]] = {}

    def _recent(self, key):
        lim = time.time() - settings.login_window_minutes * 60
        self.fails[key] = [t for t in self.fails.get(key, []) if t > lim]
        return self.fails[key]

    def blocked(self, key) -> bool:
        return len(self._recent(key)) >= settings.login_max_attempts

    def fail(self, key):
        self._recent(key).append(time.time())

    def reset(self, key=None):
        if key is None:
            self.fails.clear()
        else:
            self.fails.pop(key, None)


limiter = LoginLimiter()


def create_status_token(user_id: int) -> str:
    """Token khusus cek status pendaftaran. Kuncinya berbeda dari token sesi, jadi tidak bisa dipakai untuk masuk."""
    exp = datetime.now(timezone.utc) + timedelta(days=7)
    return jwt.encode({"sub": str(user_id), "exp": exp}, settings.secret_key + ":status", algorithm=ALGO)


def decode_status_token(token: str) -> int | None:
    try:
        return int(jwt.decode(token, settings.secret_key + ":status", algorithms=[ALGO])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
