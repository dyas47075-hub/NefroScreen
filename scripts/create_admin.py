"""Membuat akun admin interaktif.   python -m scripts.create_admin"""
import getpass

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password, strong_password

Base.metadata.create_all(engine)
un = input("Username admin: ").strip().lower()
nama = input("Nama lengkap: ").strip() or "Administrator"
email = input("Email: ").strip().lower()
pw = getpass.getpass("Password (min. 8, huruf dan angka): ")
if not strong_password(pw):
    raise SystemExit("Password tidak memenuhi syarat.")
with SessionLocal() as db:
    if db.scalar(select(User).where(User.username == un)):
        raise SystemExit("Username sudah ada.")
    db.add(User(username=un, nama=nama, email=email, role="admin", status="aktif", profesi="Admin", faskes="Pusat", str_no="-", password_hash=hash_password(pw)))
    db.commit()
print("Admin dibuat.")
