from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, require_nakes
from ..ml import service
from ..models import Screening, User
from ..schemas import ScreeningIn, ScreeningOut, screening_out

router = APIRouter(prefix="/screenings", tags=["Skrining"])


def _next_code(db: Session) -> str:
    last = db.scalar(select(Screening.patient_code).order_by(func.length(Screening.patient_code).desc(), Screening.patient_code.desc()).limit(1))
    n = int(last.split("-")[1]) + 1 if last else 1
    return f"PSN-{n:04d}"


@router.post("", response_model=ScreeningOut, status_code=201)
def create(data: ScreeningIn, user: User = Depends(require_nakes), db: Session = Depends(get_db)):
    kode = data.kode_pasien
    if kode:
        if not db.scalar(select(Screening.id).where(Screening.patient_code == kode, Screening.owner_id == user.id).limit(1)):
            raise HTTPException(404, "Kode pasien tidak ditemukan pada pasien Anda. Kosongkan untuk pasien baru.")
    else:
        kode = _next_code(db)
    clean, errors = service.manifest.validate(data.inputs)
    if errors:
        raise HTTPException(422, " ".join(errors))
    res = service.predict(clean)
    s = Screening(patient_code=kode, owner_id=user.id, inputs=clean, display=res["tampilan"], summary=res["ringkasan"],
                  probability=res["probabilitas"], category=res["kategori"], threshold=res["ambang"], model_version=res["versi"],
                  model_mode=res["mode"], contributions=res["kontribusi"], warnings=res["peringatan"])
    db.add(s)
    audit(db, "Skrining", f"Skrining {kode} ({'risiko tinggi' if res['kategori'] == 'Tinggi' else 'risiko rendah'})", user)
    db.commit()
    db.refresh(s)
    return screening_out(s)


@router.get("")
def list_mine(limit: int = Query(1000, ge=1, le=2000), offset: int = Query(0, ge=0),
              user: User = Depends(require_nakes), db: Session = Depends(get_db)):
    q = select(Screening).where(Screening.owner_id == user.id)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(Screening.created_at.desc()).limit(limit).offset(offset)).all()
    return {"total": total, "items": [screening_out(s) for s in rows]}


@router.get("/{sid}", response_model=ScreeningOut)
def detail(sid: int, user: User = Depends(require_nakes), db: Session = Depends(get_db)):
    s = db.get(Screening, sid)
    if not s or s.owner_id != user.id:
        raise HTTPException(404, "Data skrining tidak ditemukan.")
    return screening_out(s)
