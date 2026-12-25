"""Layanan model generik: memuat bundle .pkl + manifest, lalu menghitung risiko.

Jenis bundle yang dikenali (lihat README, bagian "Kontrak bundle"):
  1. Bundle XGBoost penelitian (dict: pre, selected_cols, xgb, platt_coef, platt_intercept, threshold_screen, all_features, feature_names_out)
     -> probabilitas Platt + penjelasan TreeSHAP per pasien.
  2. Model scikit-learn / Pipeline apa pun yang punya predict_proba (langsung atau dalam dict {"model", "features", "threshold"})
     -> probabilitas saja (tanpa penjelasan), kecuali bundle menyediakan fungsi "explain".
Tanpa bundle, hanya manifest CKD bawaan yang boleh berjalan dalam mode placeholder (skor demo).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import struct
from pathlib import Path

from .config import settings
from .manifest import Manifest, ManifestError, load_default, load_file

log = logging.getLogger("nefroscreen.ml")
XGB_KEYS = ("pre", "selected_cols", "xgb", "platt_coef", "platt_intercept", "threshold_screen", "all_features", "feature_names_out")


class XgbBundlePredictor:
    kind = "XGBoost + Platt (bundle penelitian)"

    def __init__(self, b: dict):
        self.b = b
        self.features = list(b["all_features"])
        self.threshold = float(b["threshold_screen"])
        self.ranges = b.get("ranges") or {}

    def predict(self, row: dict):
        import numpy as np
        import pandas as pd
        import xgboost as xgb
        b = self.b
        X = np.asarray(b["pre"].transform(pd.DataFrame([row])[self.features]), dtype=float)
        Xs = X[:, list(b["selected_cols"])]
        margin = float(b["xgb"].predict(Xs, output_margin=True)[0])
        coef, icpt = float(np.ravel(b["platt_coef"])[0]), float(np.ravel(b["platt_intercept"])[0])
        p = 1.0 / (1.0 + math.exp(-(coef * margin + icpt)))
        contribs = b["xgb"].get_booster().predict(xgb.DMatrix(Xs), pred_contribs=True)[0][:-1]
        names = [str(b["feature_names_out"][i]) for i in b["selected_cols"]]
        agg: dict[str, float] = {}
        for nm, v in zip(names, contribs):
            f = max((f for f in self.features if nm == f or nm.startswith(f + "_")), key=len, default=nm)
            agg[f] = agg.get(f, 0.0) + float(v)
        return p, list(agg.items())


class SklearnPredictor:
    def __init__(self, model, features, threshold, explain=None):
        self.model, self.features, self.threshold, self.explain = model, list(features), float(threshold), explain
        self.ranges = {}
        self.kind = f"{type(model).__name__} (predict_proba)"

    def predict(self, row: dict):
        import pandas as pd
        df = pd.DataFrame([row])[self.features]
        p = float(self.model.predict_proba(df)[0][1])
        return p, (list(self.explain(df).items()) if self.explain else [])


def _daftar_fitur(*kandidat):
    """Kandidat pertama yang tidak kosong. Aman untuk list, tuple, Index, maupun array numpy (yang tidak boleh dipakai dengan `or`)."""
    for k in kandidat:
        if k is not None and len(k) > 0:
            return list(k)
    return None


def _heuristic(c: dict):
    z = -0.45 + 0.055 * (c["usia"] - 50) + (0.15 if c["jenis_kelamin"] == "Laki-laki" else -0.15) \
        + 0.012 * (c["sistolik"] - 120) + 0.008 * (c["diastolik"] - 80) + 0.02 * (c["bmi"] - 26) \
        + (0.12 if c["diabetes"] else -0.02) + (0.06 if c["pernah_merokok"] else -0.04)
    parts = [("age", 0.055 * (c["usia"] - 50)), ("gender", 0.15 if c["jenis_kelamin"] == "Laki-laki" else -0.15),
             ("bp_systolic", 0.012 * (c["sistolik"] - 120)), ("bp_diastolic", 0.008 * (c["diastolik"] - 80)), ("bmi", 0.02 * (c["bmi"] - 26)),
             ("diabetes_diagnosed", 0.12 if c["diabetes"] else -0.02), ("ever_smoked", 0.06 if c["pernah_merokok"] else -0.04)]
    return 1.0 / (1.0 + math.exp(-z)), parts


_UBJ_NUM = {"i": (">b", 1), "U": (">B", 1), "I": (">h", 2), "l": (">i", 4), "L": (">q", 8), "d": (">f", 4), "D": (">d", 8)}


def _parse_ubj(buf: bytes):
    """Dekoder UBJSON minimal untuk memulihkan Booster lintas-platform (Linux mt19937 -> Windows)."""
    i = 0

    def rd(n: int) -> bytes:
        nonlocal i
        r = buf[i:i + n]
        if len(r) != n:
            raise ValueError("UBJSON terpotong")
        i += n
        return r

    def rnum(t: str):
        fmt, sz = _UBJ_NUM[t]
        return struct.unpack(fmt, rd(sz))[0]

    def rstr() -> str:
        return rd(rnum(chr(rd(1)[0]))).decode("utf-8", "replace")

    def val():
        nonlocal i
        c = chr(rd(1)[0])
        if c in "ZTFN":
            return {"Z": None, "T": True, "F": False, "N": None}[c]
        if c in _UBJ_NUM:
            return rnum(c)
        if c == "C":
            return chr(rd(1)[0])
        if c == "S":
            return rstr()
        if c == "{":
            obj = {}
            if buf[i:i + 1] == b"$":
                rd(2)
            if buf[i:i + 1] == b"#":
                rd(1)
                for _ in range(rnum(chr(rd(1)[0]))):
                    k = rstr()
                    obj[k] = val()
                return obj
            while buf[i:i + 1] != b"}":
                k = rstr()
                obj[k] = val()
            rd(1)
            return obj
        if c == "[":
            arr, tp, cnt = [], None, None
            if buf[i:i + 1] == b"$":
                rd(1)
                tp = chr(rd(1)[0])
            if buf[i:i + 1] == b"#":
                rd(1)
                cnt = rnum(chr(rd(1)[0]))
            if cnt is not None:
                return [rnum(tp) if tp else val() for _ in range(cnt)]
            while buf[i:i + 1] != b"]":
                arr.append(val())
            rd(1)
            return arr
        raise ValueError(f"Penanda UBJSON tidak dikenal: {c!r}")

    return val()


def _load_bundle(path: Path):
    """Muat berkas .pkl; pulihkan Booster bila gagal akibat beda format rng_state std::mt19937 antar OS."""
    import joblib
    try:
        return joblib.load(path)
    except Exception as exc:
        if "input stream corrupted" not in str(exc):
            raise
        import xgboost as xgb
        orig = xgb.Booster.__setstate__

        def compat_setstate(self, state: dict):
            try:
                orig(self, state)
            except xgb.core.XGBoostError:
                raw = state.get("handle")
                if not isinstance(raw, (bytes, bytearray)) or not raw.startswith(b"{"):
                    raise
                ubj = _parse_ubj(bytes(raw))
                bst = xgb.Booster()
                bst.load_model(bytearray(json.dumps(ubj["Model"]), "utf-8"))
                cfg = ubj["Config"]
                cfg["learner"]["generic_param"]["rng_state"] = json.loads(bst.save_config())["learner"]["generic_param"]["rng_state"]
                bst.load_config(json.dumps(cfg))
                state = dict(state)
                state["handle"] = bst.handle
                bst.handle = None
                self.__dict__.update(state)

        xgb.Booster.__setstate__ = compat_setstate
        try:
            log.warning("Memulihkan Booster XGBoost lintas-platform (rng_state) untuk %s", path.name)
            return joblib.load(path)
        finally:
            xgb.Booster.__setstate__ = orig


class ModelService:
    def __init__(self):
        self.reset()

    def reset(self):
        self.manifest: Manifest = load_default()
        self.predictor = None
        self.mode, self.version, self.threshold, self.bundle = "placeholder", "placeholder-v0", float(self.manifest.threshold or 0.35), None

    # ---------- pemuatan ----------
    def load(self, path: str | None = None, manifest_path: str | None = None):
        self.reset()
        p = Path(path or settings.model_path)
        mp = manifest_path or settings.manifest_path
        bundle = None
        if p.exists():
            bundle = _load_bundle(p)
        elif settings.require_model:
            raise RuntimeError(f"Bundle model tidak ditemukan: {p}")
        # manifest: berkas eksplisit > <model>.manifest.json > bundle["manifest"] > bawaan CKD
        side = p.with_suffix(".manifest.json")
        if mp:
            self.manifest = load_file(Path(mp))
        elif side.exists():
            self.manifest = load_file(side)
        elif isinstance(bundle, dict) and isinstance(bundle.get("manifest"), dict):
            self.manifest = Manifest(bundle["manifest"], "tertanam di bundle")
        if bundle is None:
            if not self.manifest.data.get("placeholder"):
                raise RuntimeError("Manifest khusus dipakai tetapi bundle model tidak ditemukan; mode placeholder hanya untuk manifest CKD bawaan.")
            log.warning("Bundle %s tidak ditemukan: mode PLACEHOLDER (skor demo).", p)
            self.threshold = float(self.manifest.threshold or 0.35)
            return
        self.bundle = bundle
        self.predictor = self._make_predictor(bundle)
        missing = [f for f in self.predictor.features if f not in self.manifest.features]
        if missing:
            raise ManifestError(f"Manifest tidak mencakup fitur model: {missing}")
        self.threshold = float(self.manifest.threshold or self.predictor.threshold)
        self.mode = "bundle"
        self.version = f"{p.name}@{hashlib.sha256(p.read_bytes()).hexdigest()[:8]}"
        log.info("Bundle dimuat: %s | %s | manifest: %s | threshold %.2f", self.version, self.predictor.kind, self.manifest.source, self.threshold)

    def _make_predictor(self, b):
        if isinstance(b, dict) and all(k in b for k in XGB_KEYS):
            return XgbBundlePredictor(b)
        if isinstance(b, dict) and hasattr(b.get("model"), "predict_proba"):
            feats = _daftar_fitur(b.get("features"), getattr(b["model"], "feature_names_in_", None), self.manifest.features)
            return SklearnPredictor(b["model"], feats, b.get("threshold", 0.5), b.get("explain"))
        if hasattr(b, "predict_proba"):
            feats = _daftar_fitur(getattr(b, "feature_names_in_", None), self.manifest.features)
            return SklearnPredictor(b, feats, 0.5)
        keys = list(b)[:12] if isinstance(b, dict) else type(b).__name__
        raise RuntimeError(f"Format bundle tidak dikenali ({keys}). Lihat README, bagian 'Kontrak bundle'.")

    # ---------- info ----------
    def info(self) -> dict:
        m = self.manifest
        b = self.bundle if isinstance(self.bundle, dict) else {}
        return {"mode": self.mode, "version": self.version, "threshold": self.threshold,
                "model_type": self.predictor.kind if self.predictor else "Placeholder (heuristik, bukan model penelitian)",
                "manifest": m.source, "info": m.data.get("info", {}), "target": m.data.get("target", {}),
                "fields": [{"label": f["label"], "jenis": {"number": "Numerik", "select": "Pilihan", "yesno": "Ya/Tidak", "derived": "Turunan"}[f["type"]],
                            "nilai": (f"{f['min']}–{f['max']} {f.get('unit', '')}".strip() if f["type"] == "number" else
                                      " / ".join(o["label"] for o in f["options"]) if f["type"] == "select" else
                                      "Dihitung otomatis" if f["type"] == "derived" else "Ya / Tidak") + (f" · {f['hint']}" if f.get("hint") and f["type"] != "number" else ""),
                            "bersyarat": bool(f.get("show_if"))} for f in m.fields],
                "cohort": b.get("cohort"), "n_cohort": b.get("n_cohort"), "versions": b.get("versions"),
                "explanations": bool(self.mode == "placeholder" or (self.predictor and (isinstance(self.predictor, XgbBundlePredictor) or getattr(self.predictor, "explain", None))))}

    # ---------- prediksi ----------
    def predict(self, clean: dict) -> dict:
        m = self.manifest
        row = m.to_row(clean)
        warnings: list[str] = []
        if self.predictor is None:
            p, parts = _heuristic(clean)
        else:
            p, parts = self.predictor.predict(row)
            for c, rng in (getattr(self.predictor, "ranges", None) or {}).items():
                f = m.feature_to_field.get(c)
                if f and c in row and isinstance(row[c], float) and not (rng[0] <= row[c] <= rng[1]):
                    warnings.append(f"{f['label']} berada di luar rentang data pelatihan ({rng[0]:.1f}–{rng[1]:.1f}); hasil kurang andal.")
        contrib = []
        for feat, v in parts:
            f = m.feature_to_field.get(feat)
            if f:
                contrib.append({"label": f["label"], "nilai": m.text(f, clean.get(f["key"])), "shap": float(v)})
        contrib.sort(key=lambda c: abs(c["shap"]), reverse=True)
        tgt = m.data.get("target", {})
        return {"probabilitas": float(p), "kategori": "Tinggi" if p >= self.threshold else "Rendah", "ambang": self.threshold,
                "kontribusi": contrib, "peringatan": warnings, "mode": self.mode, "versi": self.version,
                "tampilan": m.display(clean), "ringkasan": m.summary(clean), "target": tgt.get("short", "")}


service = ModelService()
