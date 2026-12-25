"""Membuat MODEL CONTOH LAIN (risiko hipertensi, data sintetis) untuk memperlihatkan bahwa website bisa dipasangi model berbeda.
BUKAN model penelitian. Menghasilkan examples/hipertensi/hipertensi.pkl (manifest sudah ada di folder yang sama).

    python examples/make_example_model.py
    MODEL_PATH=examples/hipertensi/hipertensi.pkl uvicorn app.main:app
Manifest dicari otomatis di samping .pkl: hipertensi.manifest.json.
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

out = Path(__file__).parent / "hipertensi"
r = np.random.default_rng(3)
n = 800
df = pd.DataFrame({"age": r.integers(17, 90, n).astype(float), "weight": r.normal(70, 12, n), "height": r.normal(165, 8, n),
                   "salt": r.choice(["low", "mid", "high"], n), "exercise_days": r.integers(0, 8, n).astype(float),
                   "family_hx": r.integers(0, 2, n).astype(float)})
df["bmi"] = df.weight / (df.height / 100) ** 2
y = (r.random(n) < 1 / (1 + np.exp(-(0.05 * (df.age - 45) + 0.1 * (df.bmi - 25) + 0.5 * (df.salt == "high"))))).astype(int)
feats = ["age", "weight", "height", "bmi", "salt", "exercise_days", "family_hx"]
pre = ColumnTransformer([("n", StandardScaler(), ["age", "weight", "height", "bmi", "exercise_days", "family_hx"]),
                         ("c", OneHotEncoder(handle_unknown="ignore"), ["salt"])])
pipe = Pipeline([("pre", pre), ("lr", LogisticRegression(max_iter=500))]).fit(df[feats], y)
joblib.dump({"model": pipe, "features": feats, "threshold": 0.5}, out / "hipertensi.pkl")
print("Dibuat:", out / "hipertensi.pkl")
