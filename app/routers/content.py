from fastapi import APIRouter, Depends

from ..config import settings
from ..deps import current_user, require_admin
from ..ml import service
from ..models import User

router = APIRouter(tags=["Model dan konfigurasi"])


@router.get("/config")
def public_config():
    """Konfigurasi publik (tanpa login): nama aplikasi, teks halaman masuk, halaman yang aktif."""
    m = service.manifest.data
    return {"app": m.get("app", {}), "target": m.get("target", {}), "pages": m.get("pages", {}), "mode": service.mode}


@router.get("/model/schema")
def model_schema(user: User = Depends(current_user)):
    """Skema form dan teks antarmuka dari manifest model yang aktif."""
    return service.manifest.public()


@router.get("/model/info")
def model_info(user: User = Depends(require_admin)):
    info = service.info()
    info["database"] = settings.database_url.split(":")[0].split("+")[0].upper()
    return info


@router.get("/health")
def health():
    return {"status": "ok", "model_mode": service.mode}
