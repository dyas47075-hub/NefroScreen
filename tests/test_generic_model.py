"""Bukti fleksibilitas: model lain (dataset dan metode berbeda) dipasang HANYA dengan mengganti .pkl + manifest."""
import json

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.manifest import Manifest, ManifestError, safe_eval
from app.ml import ModelService
from .conftest import login, mk_user

HT = {
    "schema_version": 1,
    "app": {"name": "TensiCek", "tagline": "Skrining awal risiko hipertensi", "description": "Contoh model lain.", "disclaimer": "Model contoh.", "highlights": []},
    "target": {"label": "hipertensi", "short": "HT"}, "pages": {"edukasi": False, "penelitian": False}, "threshold": 0.4,
    "fields": [
        {"key": "umur", "feature": "age", "label": "Umur", "group": "Data diri", "type": "number", "unit": "tahun", "min": 17, "max": 90, "integer": True},
        {"key": "bb", "feature": "weight", "label": "Berat", "group": "Data diri", "type": "number", "unit": "kg", "min": 30, "max": 200},
        {"key": "tb", "feature": "height", "label": "Tinggi", "group": "Data diri", "type": "number", "unit": "cm", "min": 120, "max": 210},
        {"key": "imt", "feature": "bmi", "label": "IMT", "group": "Data diri", "type": "derived", "formula": "bb / (tb / 100) ** 2", "decimals": 1},
        {"key": "garam", "feature": "salt", "label": "Konsumsi garam", "group": "Gaya hidup", "type": "select", "options": [{"label": "Rendah", "model": "low"}, {"label": "Sedang", "model": "mid"}, {"label": "Tinggi", "model": "high"}]},
        {"key": "olahraga", "feature": "exercise_days", "label": "Hari olahraga per minggu", "group": "Gaya hidup", "type": "number", "unit": "hari", "min": 0, "max": 7, "integer": True},
        {"key": "riwayat_keluarga", "feature": "family_hx", "label": "Riwayat hipertensi keluarga", "group": "Gaya hidup", "type": "yesno"},
    ],
    "list_columns": [{"label": "Umur", "template": "{umur}"}, {"label": "IMT", "template": "{imt}"}],
    "trend": {"key": "imt", "label": "IMT", "unit": "kg/m²"},
    "advice": {"high": [{"icon": "pulse", "text": "Ukur tekanan darah ulang."}], "low": [{"icon": "check", "text": "Pertahankan pola hidup sehat."}]},
    "interpretation": ["Contoh interpretasi."], "info": {"card": [["Algoritma", "Regresi logistik"]], "metrics": [], "notes": []},
}


@pytest.fixture
def ht_files(tmp_path):
    r = np.random.default_rng(3)
    n = 800
    df = pd.DataFrame({"age": r.integers(17, 90, n).astype(float), "weight": r.normal(70, 12, n), "height": r.normal(165, 8, n),
                       "salt": r.choice(["low", "mid", "high"], n), "exercise_days": r.integers(0, 8, n).astype(float), "family_hx": r.integers(0, 2, n).astype(float)})
    df["bmi"] = df.weight / (df.height / 100) ** 2
    y = (r.random(n) < 1 / (1 + np.exp(-(0.05 * (df.age - 45) + 0.1 * (df.bmi - 25) + 0.5 * (df.salt == "high"))))).astype(int)
    feats = ["age", "weight", "height", "bmi", "salt", "exercise_days", "family_hx"]
    pre = ColumnTransformer([("n", StandardScaler(), ["age", "weight", "height", "bmi", "exercise_days", "family_hx"]), ("c", OneHotEncoder(handle_unknown="ignore"), ["salt"])])
    pipe = Pipeline([("pre", pre), ("lr", LogisticRegression(max_iter=500))]).fit(df[feats], y)
    pkl, man = tmp_path / "ht.pkl", tmp_path / "ht.manifest.json"
    joblib.dump({"model": pipe, "features": feats, "threshold": 0.5}, pkl)
    man.write_text(json.dumps(HT), encoding="utf-8")
    return pkl, man


def test_swap_model_schema(client, db, ht_files):
    """Fleksibilitas | Model hipertensi dipasang (pkl + manifest) | Skema form, nama aplikasi, dan halaman berubah otomatis"""
    from app.ml import service
    service.load(str(ht_files[0]))
    mk_user(db, "dr.rina"); login(client, "dr.rina")
    j = client.get("/api/model/schema").json()
    assert [f["key"] for f in j["fields"]][:2] == ["umur", "bb"] and j["groups"] == ["Data diri", "Gaya hidup"] and j["pages"]["edukasi"] is False
    assert client.get("/api/config").json()["app"]["name"] == "TensiCek"


def test_swap_model_screening(client, db, ht_files):
    """Fleksibilitas | Skrining memakai model lain | Isian divalidasi menurut manifest baru dan hasil dihitung dari pkl baru"""
    from app.ml import service
    service.load(str(ht_files[0]))
    mk_user(db, "dr.rina"); login(client, "dr.rina")
    r = client.post("/api/screenings", json={"inputs": {"umur": 60, "bb": 85, "tb": 165, "garam": "Tinggi", "olahraga": 1, "riwayat_keluarga": True}})
    j = r.json()
    assert r.status_code == 201 and j["inputs"]["imt"] == 31.2 and j["ambang"] == 0.4 and j["kategori"] in ("Tinggi", "Rendah")
    assert j["ringkasan"][0] == {"label": "Umur", "nilai": "60"} and j["kontribusi"] == []


def test_swap_model_old_fields_rejected(client, db, ht_files):
    """Fleksibilitas | Isian milik model lama dikirim ke model baru | Sistem menolak karena isian wajib model baru kosong"""
    from app.ml import service
    from .conftest import body
    service.load(str(ht_files[0]))
    mk_user(db, "dr.rina"); login(client, "dr.rina")
    assert client.post("/api/screenings", json=body()).status_code == 422


def test_swap_model_info(client, db, ht_files):
    """Fleksibilitas | Info model setelah ganti model | Jenis model dan daftar fitur mengikuti model baru"""
    from app.ml import service
    service.load(str(ht_files[0]))
    mk_user(db, "admin", role="admin"); login(client, "admin")
    j = client.get("/api/model/info").json()
    assert "Pipeline" in j["model_type"] and len(j["fields"]) == 7 and j["explanations"] is False


def test_manifest_missing_feature_rejected(ht_files):
    """Fleksibilitas | Manifest tidak mencakup fitur model | Pemuatan ditolak dengan pesan fitur hilang"""
    d = json.loads(ht_files[1].read_text()); d["fields"] = [f for f in d["fields"] if f["key"] != "garam"]
    ht_files[1].write_text(json.dumps(d))
    with pytest.raises(ManifestError, match="tidak mencakup fitur"):
        ModelService().load(str(ht_files[0]))


def test_custom_manifest_without_bundle(tmp_path):
    """Fleksibilitas | Manifest khusus tanpa bundle | Ditolak, placeholder hanya untuk manifest CKD bawaan"""
    m = tmp_path / "m.json"; m.write_text(json.dumps(HT))
    with pytest.raises(RuntimeError, match="placeholder"):
        ModelService().load(str(tmp_path / "tidak-ada.pkl"), str(m))


def test_manifest_unsafe_formula():
    """Keamanan manifest | Rumus berisi pemanggilan fungsi berbahaya | Ekspresi ditolak"""
    with pytest.raises(ManifestError):
        safe_eval("__import__('os').system('ls')", {})


def test_manifest_bad_type():
    """Validasi manifest | Tipe isian tidak dikenal | Manifest ditolak dengan pesan tipe tidak dikenal"""
    d = json.loads(json.dumps(HT)); d["fields"][0]["type"] = "kalender"
    with pytest.raises(ManifestError, match="tipe tidak dikenal"):
        Manifest(d)


def test_manifest_show_if_unknown_reference():
    """Validasi manifest | show_if merujuk isian yang belum didefinisikan | Manifest ditolak"""
    d = json.loads(json.dumps(HT)); d["fields"][1]["show_if"] = {"garam": True}
    with pytest.raises(ManifestError, match="show_if"):
        Manifest(d)


def test_manifest_duplicate_keys():
    """Validasi manifest | Dua isian dengan key sama | Manifest ditolak"""
    d = json.loads(json.dumps(HT)); d["fields"][1]["key"] = "umur"
    with pytest.raises(ManifestError, match="unik"):
        Manifest(d)
