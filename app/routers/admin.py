from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, require_admin
from ..models import AuditLog, Screening, User
from ..schemas import RejectIn, UserOut

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin)])


# ---------- pengguna ----------
@router.get("/users", response_model=list[UserOut])
def users(db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Screening.owner_id, func.count()).group_by(Screening.owner_id)).all())
    rows = db.scalars(select(User).where(User.role == "nakes").order_by(User.created_at.desc())).all()
    out = []
    for u in rows:
        o = UserOut.model_validate(u)
        o.jumlah_skrining = counts.get(u.id, 0)
        out.append(o)
    return out


def _target(db: Session, uid: int) -> User:
    u = db.get(User, uid)
    if not u or u.role != "nakes":
        raise HTTPException(404, "Pengguna tidak ditemukan.")
    return u


@router.post("/users/{uid}/approve", response_model=UserOut)
def approve(uid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _target(db, uid)
    u.status, u.alasan_penolakan = "aktif", None
    audit(db, "Persetujuan", f"Admin menyetujui akun {u.nama}", admin)
    db.commit()
    return u


@router.post("/users/{uid}/reject", response_model=UserOut)
def reject(uid: int, data: RejectIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _target(db, uid)
    u.status, u.alasan_penolakan = "nonaktif", (data.alasan.strip() or None)
    audit(db, "Persetujuan", f"Admin menolak akun {u.nama}" + (f" ({u.alasan_penolakan})" if u.alasan_penolakan else ""), admin)
    db.commit()
    return u


@router.post("/users/{uid}/deactivate", response_model=UserOut)
def deactivate(uid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _target(db, uid)
    u.status = "nonaktif"
    audit(db, "Persetujuan", f"Akun {u.nama} dinonaktifkan", admin)
    db.commit()
    return u


@router.post("/users/{uid}/activate", response_model=UserOut)
def activate(uid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _target(db, uid)
    u.status, u.alasan_penolakan = "aktif", None
    audit(db, "Persetujuan", f"Akun {u.nama} diaktifkan", admin)
    db.commit()
    return u


# ---------- ringkasan (tanpa data klinis pasien) ----------
@router.get("/screening-summary")
def screening_summary(db: Session = Depends(get_db)):
    rows = db.execute(select(Screening.created_at, Screening.category)).all()
    return [{"tanggal": r[0], "kategori": r[1]} for r in rows]


@router.get("/logs")
def logs(tipe: str | None = None, q: str | None = None, limit: int = Query(300, ge=1, le=1000), db: Session = Depends(get_db)):
    st = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if tipe:
        st = st.where(AuditLog.tipe == tipe)
    if q:
        st = st.where((AuditLog.pesan.ilike(f"%{q}%")) | (AuditLog.user_name.ilike(f"%{q}%")))
    return [{"id": r.id, "waktu": r.created_at, "pengguna": r.user_name, "tipe": r.tipe, "pesan": r.pesan} for r in db.scalars(st.limit(limit)).all()]
