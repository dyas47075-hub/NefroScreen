import math

import pytest

from app.ml import ModelService
from app.manifest import load_default
from .conftest import VALID
from .make_bundle import make

M = load_default()


def clean(**kw):
    c, e = M.validate({**VALID, **kw})
    assert not e, e
    return c


def test_wb_bmi_formula():
    """White box | Rumus BMI = berat / (tinggi/100)^2 | BMI 78 kg dan 169 cm adalah 27,3"""
    assert clean()["bmi"] == 27.3


def test_wb_skip_pattern_recode():
    """White box | Rekode skip-pattern | Tanpa diabetes insulin dan obat 0, tanpa merokok status 'tidak sama sekali'"""
    r = M.to_row(clean(diabetes=False, insulin=True, obat_oral=True, pernah_merokok=False, perokok_saat_ini="Setiap hari"))
    assert r["insulin_use"] == 0.0 and r["diabetes_pills"] == 0.0 and r["current_smoker"] == "tidak sama sekali"


def test_wb_gender_coding():
    """White box | Pengkodean jenis kelamin | Laki-laki menjadi Male dan Perempuan menjadi Female"""
    assert M.to_row(clean())["gender"] == "Male" and M.to_row(clean(jenis_kelamin="Perempuan"))["gender"] == "Female"


def test_wb_binary_coding():
    """White box | Pengkodean biner | Ya menjadi 1,0 dan Tidak menjadi 0,0"""
    r = M.to_row(clean(diabetes=True, insulin=False, obat_oral=True))
    assert r["diabetes_diagnosed"] == 1.0 and r["insulin_use"] == 0.0 and r["diabetes_pills"] == 1.0


def test_wb_placeholder_monotonic_age():
    """White box | Skor placeholder | Probabilitas naik seiring usia"""
    s = ModelService()
    assert s.predict(clean(usia=30))["probabilitas"] < s.predict(clean(usia=70))["probabilitas"]


def test_wb_threshold_category():
    """White box | Kategori memakai ambang | Probabilitas di atas ambang = Tinggi, di bawah = Rendah"""
    s = ModelService()
    hi, lo = s.predict(clean(usia=80, sistolik=190)), s.predict(clean(usia=20, sistolik=100, diastolik=65))
    assert hi["kategori"] == "Tinggi" and lo["kategori"] == "Rendah" and hi["probabilitas"] >= 0.35 > lo["probabilitas"]


def test_wb_probability_bounds():
    """White box | Probabilitas | Selalu di antara 0 dan 1"""
    assert 0 < ModelService().predict(clean())["probabilitas"] < 1


@pytest.fixture(scope="module")
def bundle_service(tmp_path_factory):
    p = tmp_path_factory.mktemp("m") / "bundle.pkl"
    b = make(p)
    s = ModelService(); s.load(str(p))
    return s, b


def test_bundle_loads(bundle_service):
    """Bundle model | Memuat berkas .pkl dengan struktur Bagian 18 | Mode berubah menjadi bundle dan versi memuat hash berkas"""
    s, _ = bundle_service
    assert s.mode == "bundle" and "@" in s.version and s.threshold == 0.35 and "XGBoost" in s.info()["model_type"]


def test_bundle_missing_keys(tmp_path):
    """Bundle model | Berkas dict tidak dikenali | Pemuatan ditolak dengan pesan format tidak dikenali"""
    import joblib
    joblib.dump({"pre": 1}, tmp_path / "x.pkl")
    with pytest.raises(RuntimeError, match="tidak dikenali"):
        ModelService().load(str(tmp_path / "x.pkl"))


def test_bundle_platt_manual(bundle_service):
    """Bundle model | Probabilitas = sigmoid(koef x margin + intersep) | Cocok dengan perhitungan manual"""
    import numpy as np, pandas as pd
    s, b = bundle_service
    c = clean()
    res = s.predict(c)
    Xm = np.asarray(b["pre"].transform(pd.DataFrame([M.to_row(c)])[b["all_features"]]), dtype=float)
    m = float(b["xgb"].predict(Xm[:, b["selected_cols"]], output_margin=True)[0])
    assert math.isclose(res["probabilitas"], 1 / (1 + math.exp(-(b["platt_coef"] * m + b["platt_intercept"]))), abs_tol=1e-9)


def test_bundle_shap_additive(bundle_service):
    """Bundle model | Penjelasan SHAP | Jumlah kontribusi ditambah bias sama dengan margin XGBoost"""
    import numpy as np, pandas as pd, xgboost as xgb
    s, b = bundle_service
    c = clean()
    res = s.predict(c)
    Xm = np.asarray(b["pre"].transform(pd.DataFrame([M.to_row(c)])[b["all_features"]]), dtype=float)[:, b["selected_cols"]]
    full = b["xgb"].get_booster().predict(xgb.DMatrix(Xm), pred_contribs=True)[0]
    assert math.isclose(sum(x["shap"] for x in res["kontribusi"]), full[:-1].sum(), abs_tol=1e-6)
    assert math.isclose(full.sum(), float(b["xgb"].predict(Xm, output_margin=True)[0]), abs_tol=1e-4)


def test_bundle_shap_labels(bundle_service):
    """Bundle model | Kontribusi fitur kategorik digabung | Jenis kelamin dan perokok saat ini muncul sekali dengan label Indonesia"""
    s, _ = bundle_service
    labels = [x["label"] for x in s.predict(clean(pernah_merokok=True, perokok_saat_ini="Setiap hari"))["kontribusi"]]
    assert labels.count("Jenis kelamin") == 1 and "Perokok saat ini?" in labels and len(labels) == len(set(labels))


def test_bundle_out_of_range_warning(bundle_service):
    """Bundle model | Nilai di luar rentang data pelatihan | Peringatan ditampilkan bersama hasil"""
    s, _ = bundle_service
    assert any("luar rentang" in w for w in s.predict(clean(berat_kg=24, tinggi_cm=215))["peringatan"])


def test_bundle_via_api(client, tmp_path):
    """Skrining via API | Bundle model dimuat | Respons menandai mode bundle dan versi model"""
    from app.ml import service
    from app.database import SessionLocal
    from .conftest import body, login, mk_user
    p = tmp_path / "b.pkl"; make(p); service.load(str(p))
    with SessionLocal() as db:
        mk_user(db, "dr.rina")
    login(client, "dr.rina")
    j = client.post("/api/screenings", json=body()).json()
    assert j["mode_model"] == "bundle" and "@" in j["versi_model"]
