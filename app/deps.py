from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuditLog, User
from .security import COOKIE, decode_token


def csrf_guard(request: Request):
    """Perlindungan CSRF: permintaan yang mengubah data wajib membawa header khusus."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("x-requested-with") != "nefroscreen":
        raise HTTPException(403, "Permintaan ditolak (header keamanan tidak ada).")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE)
    auth = request.headers.get("authorization", "")
    if not token and auth.lower().startswith("bearer "):
        token = auth[7:]
    uid = decode_token(token) if token else None
    user = db.get(User, uid) if uid else None
    if not user or user.status != "aktif":
        raise HTTPException(401, "Sesi tidak valid. Silakan masuk kembali.")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Hanya admin yang dapat mengakses fitur ini.")
    return user


def require_nakes(user: User = Depends(current_user)) -> User:
    if user.role != "nakes":
        raise HTTPException(403, "Fitur ini khusus tenaga kesehatan.")
    return user


def audit(db: Session, tipe: str, pesan: str, user: User | None = None):
    db.add(AuditLog(user_id=user.id if user else None, user_name=user.nama if user else "-", tipe=tipe, pesan=pesan[:500]))
