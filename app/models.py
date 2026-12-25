from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    nama: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(150), unique=True)
    role: Mapped[str] = mapped_column(String(10), default="nakes")          # nakes | admin
    status: Mapped[str] = mapped_column(String(12), default="menunggu")      # menunggu | aktif | nonaktif
    profesi: Mapped[str] = mapped_column(String(40))
    faskes: Mapped[str] = mapped_column(String(150))
    str_no: Mapped[str] = mapped_column(String(40), default="")
    password_hash: Mapped[str] = mapped_column(String(100))
    alasan_penolakan: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    screenings: Mapped[list["Screening"]] = relationship(back_populates="owner")


class Screening(Base):
    __tablename__ = "screenings"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_code: Mapped[str] = mapped_column(String(12), index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    inputs: Mapped[dict] = mapped_column(JSON)                               # isian pasien menurut manifest (key -> nilai)
    display: Mapped[list] = mapped_column(JSON)                              # [{label, nilai}] saat skrining dibuat
    summary: Mapped[list] = mapped_column(JSON)                              # kolom ringkas riwayat saat skrining dibuat
    probability: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(10))                        # Tinggi | Rendah
    threshold: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(80))
    model_mode: Mapped[str] = mapped_column(String(12))                      # bundle | placeholder
    contributions: Mapped[list] = mapped_column(JSON)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    owner: Mapped[User] = relationship(back_populates="screenings")


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    user_name: Mapped[str] = mapped_column(String(120), default="-")
    tipe: Mapped[str] = mapped_column(String(20), index=True)              # Masuk | Daftar | Skrining | Persetujuan | Profil
    pesan: Mapped[str] = mapped_column(String(500))
