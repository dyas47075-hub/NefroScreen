import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .security import strong_password

PROFESI = ("Dokter", "Perawat", "Bidan", "Ahli gizi", "Tenaga kesehatan lain")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class RegisterIn(BaseModel):
    nama: str = Field(min_length=3, max_length=120)
    username: str = Field(min_length=4, max_length=20, pattern=r"^[a-z0-9._]+$")
    profesi: Literal[PROFESI]
    email: str = Field(max_length=150)
    str_no: str = Field(min_length=5, max_length=30, pattern=r"^[0-9A-Za-z.\-/]+$")
    faskes: str = Field(min_length=3, max_length=150)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("Format email tidak valid.")
        return v

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        if not strong_password(v):
            raise ValueError("Password minimal 8 karakter dan memuat huruf serta angka.")
        return v


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=1, max_length=72)


class ProfileIn(BaseModel):
    nama: str = Field(min_length=3, max_length=120)
    profesi: Literal[PROFESI]
    email: str = Field(max_length=150)
    str_no: str = Field(min_length=5, max_length=30, pattern=r"^[0-9A-Za-z.\-/]+$")
    faskes: str = Field(min_length=3, max_length=150)

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("Format email tidak valid.")
        return v


class PasswordIn(BaseModel):
    password_lama: str = Field(min_length=1, max_length=72)
    password_baru: str = Field(min_length=8, max_length=72)

    @field_validator("password_baru")
    @classmethod
    def _pw(cls, v):
        if not strong_password(v):
            raise ValueError("Password baru minimal 8 karakter dan memuat huruf serta angka.")
        return v


class RejectIn(BaseModel):
    alasan: str = Field(default="", max_length=255)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    nama: str
    email: str
    role: str
    status: str
    profesi: str
    faskes: str
    str_no: str
    created_at: datetime
    alasan_penolakan: str | None = None
    jumlah_skrining: int | None = None


class RegisterOut(UserOut):
    status_token: str


class StatusIn(BaseModel):
    token: str = Field(max_length=500)


class ScreeningIn(BaseModel):
    kode_pasien: str | None = Field(default=None, pattern=r"^PSN-\d{4,}$")
    inputs: dict[str, Any]


class Kontribusi(BaseModel):
    label: str
    nilai: str
    shap: float


class Pasangan(BaseModel):
    label: str
    nilai: str


class ScreeningOut(BaseModel):
    id: int
    kode_pasien: str
    owner_id: int
    tanggal: datetime
    inputs: dict[str, Any]
    tampilan: list[Pasangan]
    ringkasan: list[Pasangan]
    probabilitas: float
    kategori: str
    ambang: float
    versi_model: str
    mode_model: str
    kontribusi: list[Kontribusi]
    peringatan: list[str]


def screening_out(s) -> ScreeningOut:
    return ScreeningOut(id=s.id, kode_pasien=s.patient_code, owner_id=s.owner_id, tanggal=s.created_at, inputs=s.inputs or {},
                        tampilan=s.display or [], ringkasan=s.summary or [], probabilitas=s.probability, kategori=s.category,
                        ambang=s.threshold, versi_model=s.model_version, mode_model=s.model_mode,
                        kontribusi=s.contributions or [], peringatan=s.warnings or [])
