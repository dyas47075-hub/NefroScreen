import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .config import settings
from .database import Base, SessionLocal, engine
from .deps import csrf_guard
from .ml import service
from .models import User
from .routers import admin, auth, content, screenings
from .security import hash_password

logging.basicConfig(level=logging.INFO)
STATIC = Path(__file__).parent / "static"

FIELD = {"nama": "Nama", "username": "Username", "profesi": "Profesi", "email": "Email", "str_no": "Nomor STR",
         "faskes": "Fasilitas kesehatan", "password": "Password", "password_baru": "Password baru", "usia": "Usia",
         "berat_kg": "Berat badan", "tinggi_cm": "Tinggi badan", "sistolik": "Tekanan darah sistolik",
         "diastolik": "Tekanan darah diastolik", "jenis_kelamin": "Jenis kelamin",
         "kode_pasien": "Kode pasien", "judul": "Judul", "sumber": "Media", "url": "Tautan", "tanggal": "Tanggal",
         "kategori": "Kategori", "diabetes": "Diabetes", "pernah_merokok": "Riwayat merokok"}


def _msg(err: dict) -> str:
    loc = [str(p) for p in err["loc"] if p not in ("body", "query", "path")]
    name = FIELD.get(loc[-1], loc[-1]) if loc else "Data"
    t, ctx = err["type"], err.get("ctx", {})
    if t == "missing": return f"{name} wajib diisi."
    if t == "string_too_short": return f"{name} minimal {ctx.get('min_length')} karakter."
    if t == "string_too_long": return f"{name} maksimal {ctx.get('max_length')} karakter."
    if t == "string_pattern_mismatch": return f"Format {name.lower()} tidak valid."
    if t in ("greater_than_equal", "less_than_equal"): return f"{name} di luar rentang yang diizinkan."
    if t == "literal_error": return f"Pilihan {name.lower()} tidak valid."
    if t == "value_error": return str(err.get("msg", "")).replace("Value error, ", "")
    return f"{name} tidak valid."


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    service.load()
    if settings.admin_password:
        with SessionLocal() as db:
            if not db.scalar(select(User).where(User.role == "admin")):
                db.add(User(username=settings.admin_username, nama="Administrator", email=settings.admin_email, role="admin",
                            status="aktif", profesi="Admin", faskes="Pusat", str_no="-",
                            password_hash=hash_password(settings.admin_password)))
                db.commit()
                logging.info("Akun admin awal dibuat: %s", settings.admin_username)
    yield


app = FastAPI(title="NefroScreen API", version="1.0.0", lifespan=lifespan,
              docs_url="/api/docs" if settings.app_env != "production" else None, redoc_url=None,
              openapi_url="/api/openapi.json" if settings.app_env != "production" else None)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": " ".join(dict.fromkeys(_msg(e) for e in exc.errors()))})


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.update({
        "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                                   "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'",
    })
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


for r in (auth.router, screenings.router, admin.router, content.router):
    app.include_router(r, prefix="/api", dependencies=[Depends(csrf_guard)])

app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
