from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, current_user
from ..models import User
from ..schemas import LoginIn, PasswordIn, ProfileIn, RegisterIn, RegisterOut, StatusIn, UserOut
from ..security import COOKIE, create_status_token, create_token, decode_status_token, hash_password, limiter, verify_password

router = APIRouter(prefix="/auth", tags=["Autentikasi"])
_DUMMY = hash_password("dummy-password-1")


@router.post("/register", response_model=RegisterOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.username == data.username)):
        raise HTTPException(409, "Username sudah dipakai.")
    if db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(409, "Email sudah terdaftar.")
    u = User(username=data.username, nama=data.nama.strip(), email=data.email, profesi=data.profesi,
             faskes=data.faskes.strip(), str_no=data.str_no, role="nakes", status="menunggu",
             password_hash=hash_password(data.password))
    db.add(u)
    db.flush()
    audit(db, "Daftar", f"{u.nama} mendaftar", u)
    db.commit()
    return RegisterOut(**UserOut.model_validate(u).model_dump(), status_token=create_status_token(u.id))


@router.post("/register-status")
def register_status(data: StatusIn, db: Session = Depends(get_db)):
    uid = decode_status_token(data.token)
    u = db.get(User, uid) if uid else None
    if not u:
        raise HTTPException(404, "Data pendaftaran tidak ditemukan.")
    return {"username": u.username, "status": u.status, "alasan": u.alasan_penolakan}


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    key = (request.client.host if request.client else "-", data.username.strip().lower())
    if limiter.blocked(key):
        raise HTTPException(429, f"Terlalu banyak percobaan gagal. Coba lagi dalam {settings.login_window_minutes} menit.")
    u = db.scalar(select(User).where(User.username == key[1]))
    ok = verify_password(data.password, u.password_hash if u else _DUMMY)
    if not u or not ok:
        limiter.fail(key)
        audit(db, "Masuk", f"Percobaan masuk gagal: {key[1]}")
        db.commit()
        raise HTTPException(401, "Username atau password salah.")
    if u.status == "menunggu":
        raise HTTPException(403, "Akun Anda masih menunggu persetujuan admin.")
    if u.status != "aktif":
        raise HTTPException(403, f"Pendaftaran ditolak: {u.alasan_penolakan}" if u.alasan_penolakan else "Akun dinonaktifkan. Hubungi admin.")
    limiter.reset(key)
    u.last_login = datetime.now(timezone.utc).replace(tzinfo=None)
    audit(db, "Masuk", f"{u.nama} masuk", u)
    db.commit()
    response.set_cookie(COOKIE, create_token(u.id), httponly=True, samesite="strict", secure=settings.cookie_secure,
                        max_age=settings.access_token_minutes * 60, path="/")
    return u


@router.post("/logout", status_code=204)
def logout(response: Response, request: Request, db: Session = Depends(get_db)):
    try:
        u = current_user(request, db)
        audit(db, "Masuk", f"{u.nama} keluar", u)
        db.commit()
    except HTTPException:
        pass
    response.delete_cookie(COOKIE, path="/")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.put("/me", response_model=UserOut)
def update_profile(data: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    other = db.scalar(select(User).where(User.email == data.email, User.id != user.id))
    if other:
        raise HTTPException(409, "Email sudah dipakai pengguna lain.")
    user.nama, user.profesi, user.email, user.str_no, user.faskes = data.nama.strip(), data.profesi, data.email, data.str_no, data.faskes.strip()
    audit(db, "Profil", f"{user.nama} memperbarui profil", user)
    db.commit()
    return user


@router.post("/password", status_code=204)
def change_password(data: PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(data.password_lama, user.password_hash):
        raise HTTPException(400, "Password lama salah.")
    user.password_hash = hash_password(data.password_baru)
    audit(db, "Profil", f"{user.nama} mengganti password", user)
    db.commit()
