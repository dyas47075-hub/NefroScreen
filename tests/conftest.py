import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["MODEL_PATH"] = f"{_tmp}/tidak-ada.pkl"
os.environ["SECRET_KEY"] = "kunci-uji-yang-cukup-panjang-untuk-pytest"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.ml import service  # noqa: E402
from app.models import User  # noqa: E402
from app.security import hash_password, limiter  # noqa: E402

H = {"X-Requested-With": "nefroscreen"}
VALID = dict(usia=67, jenis_kelamin="Laki-laki", berat_kg=78, tinggi_cm=169, sistolik=148, diastolik=92,
             diabetes=True, insulin=False, obat_oral=True, pernah_merokok=False)


def body(kode=None, **kw):
    """Badan permintaan skrining: VALID dengan penggantian nilai (nilai None menghapus isian)."""
    d = {**VALID, **kw}
    return {"kode_pasien": kode, "inputs": {k: v for k, v in d.items() if v is not None}}
REG = dict(nama="Budi Santoso", username="budi.s", profesi="Dokter", email="budi@rs.id", str_no="1234567890", faskes="RS Uji", password="Rahasia123")


@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    s = SessionLocal()
    yield s
    s.close()


@pytest.fixture
def client(db):
    service.reset()
    with TestClient(app, headers=H) as c:
        yield c


def mk_user(db, username, status="aktif", role="nakes", pw="Rahasia123", **kw):
    u = User(username=username, nama=kw.get("nama", username.title()), email=f"{username}@x.id", role=role, status=status,
             profesi="Dokter", faskes="RS Uji", str_no="12345", password_hash=hash_password(pw))
    db.add(u); db.commit(); db.refresh(u)
    return u


def login(client, username, pw="Rahasia123"):
    return client.post("/api/auth/login", json={"username": username, "password": pw})


@pytest.fixture
def nakes(client, db):
    mk_user(db, "dr.rina")
    assert login(client, "dr.rina").status_code == 200
    return client


@pytest.fixture
def admin(client, db):
    mk_user(db, "admin", role="admin", nama="Administrator")
    assert login(client, "admin").status_code == 200
    return client


# ---- laporan pengujian (opsional): WRITE_REPORT=1 pytest ----
_rows = []


def pytest_runtest_logreport(report):
    if report.when == "call":
        _rows.append((report.nodeid, report.outcome))


def pytest_sessionfinish(session):
    if os.environ.get("WRITE_REPORT") != "1":
        return
    import importlib
    items = {i.nodeid: i for i in session.items}
    out = ["# Hasil Pengujian Black Box dan White Box", "", "| No | Fitur | Skenario pengujian | Hasil yang diharapkan | Hasil |", "|---|---|---|---|---|"]
    for n, (nid, oc) in enumerate(_rows, 1):
        doc = (items[nid].function.__doc__ or "").strip()
        parts = [p.strip() for p in doc.split("|")]
        if len(parts) == 3:
            out.append(f"| {n} | {parts[0]} | {parts[1]} | {parts[2]} | {'Valid' if oc == 'passed' else 'TIDAK VALID'} |")
    ok = sum(1 for _, o in _rows if o == "passed")
    out += ["", f"Ringkasan: {ok} dari {len(_rows)} skenario valid."]
    os.makedirs("docs", exist_ok=True)
    open("docs/hasil_pengujian.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
