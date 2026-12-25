"""Membuat bundle UJI sintetis dengan struktur yang sama seperti xgboost_ckd_APP_FINAL.pkl.
HANYA untuk pengujian otomatis. Ini BUKAN model penelitian."""
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder
from xgboost import XGBClassifier

CONT = ["age", "bmi", "weight_kg", "height_cm", "bp_systolic", "bp_diastolic"]
BIN = ["diabetes_diagnosed", "insulin_use", "diabetes_pills", "ever_smoked"]
CAT = ["gender", "current_smoker"]


def make(path, seed=7):
    r = np.random.default_rng(seed)
    n = 1500
    age = r.integers(18, 81, n).astype(float)
    h = r.normal(168, 9, n); w = r.normal(75, 14, n)
    df = pd.DataFrame({"age": age, "weight_kg": w, "height_cm": h, "bmi": w / (h / 100) ** 2,
                       "bp_systolic": 105 + age * 0.4 + r.normal(0, 12, n), "bp_diastolic": r.normal(78, 9, n),
                       "diabetes_diagnosed": (r.random(n) < 0.15).astype(float),
                       "ever_smoked": (r.random(n) < 0.35).astype(float), "gender": r.choice(["Male", "Female"], n)})
    df["insulin_use"] = df["diabetes_diagnosed"] * (r.random(n) < 0.3)
    df["diabetes_pills"] = df["diabetes_diagnosed"] * (r.random(n) < 0.6)
    df["current_smoker"] = np.where(df["ever_smoked"] == 1, r.choice(["setiap hari", "kadang-kadang", "tidak sama sekali"], n), "tidak sama sekali")
    z = 0.06 * (df["age"] - 50) + 0.02 * (df["bp_systolic"] - 120) + 0.4 * df["diabetes_diagnosed"]
    y = (r.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    feats = CONT + BIN + CAT
    pre = ColumnTransformer([("cont", Pipeline([("imp", SimpleImputer(strategy="median")), ("mm", MinMaxScaler())]), CONT),
                             ("bin", SimpleImputer(strategy="most_frequent"), BIN),
                             ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), CAT)],
                            verbose_feature_names_out=False)
    X = pre.fit_transform(df[feats]).astype(float)
    names = list(pre.get_feature_names_out())
    cols = list(range(X.shape[1]))
    xgb = XGBClassifier(n_estimators=60, max_depth=3, learning_rate=0.1, random_state=seed).fit(X[:, cols], y)
    m = xgb.predict(X[:, cols], output_margin=True).reshape(-1, 1)
    pl = LogisticRegression().fit(m, y)
    bundle = dict(model_type="BUNDLE UJI sintetis (bukan model penelitian)", pre=pre, feature_names_out=names, selected_features=feats,
                  selected_cols=cols, xgb=xgb, platt_coef=float(pl.coef_[0][0]), platt_intercept=float(pl.intercept_[0]),
                  thresholds=dict(skrining=0.35, half=0.5), threshold_screen=0.35, all_features=feats, cont=CONT, binary=BIN, categorical=CAT,
                  categories=dict(gender=["Female", "Male"], current_smoker=["setiap hari", "kadang-kadang", "tidak sama sekali"]),
                  ranges={c: [float(df[c].quantile(0.001)), float(df[c].quantile(0.999))] for c in CONT},
                  cohort="uji", n_cohort=n, final_metrics=dict(auc=0.8), versions={"uji": "1"})
    joblib.dump(bundle, path)
    return bundle
