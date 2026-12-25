"""Manifest model: deskripsi bidang input, aturan validasi, dan teks antarmuka untuk SATU model.

Manifest membuat website tidak terikat pada penyakit/dataset tertentu: form, validasi, rekode ke fitur model,
tampilan hasil, dan kolom riwayat semuanya dibentuk dari berkas JSON ini. Mengganti model = mengganti .pkl + manifest.
"""
from __future__ import annotations

import ast
import json
import math
import re
from pathlib import Path

DEFAULT_PATH = Path(__file__).parent / "manifests" / "ckd.json"
TYPES = ("number", "select", "yesno", "derived")
_ALLOWED_FUNCS = {"min": min, "max": max, "abs": abs, "round": round, "log": math.log, "sqrt": math.sqrt, "exp": math.exp}
_BIN = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.FloorDiv)


class ManifestError(ValueError):
    pass


def safe_eval(expr: str, ctx: dict):
    """Evaluator ekspresi aman (hanya aritmetika, perbandingan, dan beberapa fungsi matematika)."""
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float, bool)): return n.value
        if isinstance(n, ast.Name):
            if n.id not in ctx: raise ManifestError(f"nama tidak dikenal dalam ekspresi: {n.id}")
            return ctx[n.id]
        if isinstance(n, ast.BinOp) and isinstance(n.op, _BIN):
            a, b = ev(n.left), ev(n.right)
            return {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Div: lambda: a / b,
                    ast.Pow: lambda: a ** b, ast.Mod: lambda: a % b, ast.FloorDiv: lambda: a // b}[type(n.op)]()
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd, ast.Not)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else (+v if isinstance(n.op, ast.UAdd) else (not v))
        if isinstance(n, ast.BoolOp):
            vals = [ev(v) for v in n.values]
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.Compare):
            left = ev(n.left)
            for op, comp in zip(n.ops, n.comparators):
                right = ev(comp)
                ok = {ast.Lt: left < right, ast.LtE: left <= right, ast.Gt: left > right, ast.GtE: left >= right,
                      ast.Eq: left == right, ast.NotEq: left != right}.get(type(op))
                if ok is None: raise ManifestError("operator perbandingan tidak diizinkan")
                if not ok: return False
                left = right
            return True
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _ALLOWED_FUNCS and not n.keywords:
            return _ALLOWED_FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ManifestError("ekspresi tidak diizinkan")
    return ev(ast.parse(expr.strip(), mode="eval"))


def fmt_num(v: float, decimals: int | None = None) -> str:
    if v is None: return "-"
    if decimals is None:
        decimals = 0 if float(v).is_integer() else 1
    return f"{v:.{decimals}f}".replace(".", ",")


class Manifest:
    def __init__(self, data: dict, source: str = "bawaan"):
        self.data, self.source = data, source
        self.fields = data.get("fields") or []
        self.by_key = {f["key"]: f for f in self.fields}
        self.constraints = data.get("constraints", [])
        self._check()

    # ---------- pemeriksaan struktur ----------
    def _check(self):
        if not self.fields: raise ManifestError("manifest: 'fields' kosong")
        keys = [f.get("key") for f in self.fields]
        if len(keys) != len(set(keys)) or not all(re.fullmatch(r"[a-z][a-z0-9_]*", str(k)) for k in keys):
            raise ManifestError("manifest: 'key' harus unik, huruf kecil/angka/garis bawah")
        seen = set()
        for f in self.fields:
            for need in ("label", "type", "group"):
                if need not in f: raise ManifestError(f"manifest: field {f['key']} tanpa '{need}'")
            if f["type"] not in TYPES: raise ManifestError(f"manifest: tipe tidak dikenal pada {f['key']}: {f['type']}")
            if f["type"] == "number" and ("min" not in f or "max" not in f): raise ManifestError(f"manifest: {f['key']} butuh min dan max")
            if f["type"] == "select" and not f.get("options"): raise ManifestError(f"manifest: {f['key']} butuh options")
            if f["type"] == "derived":
                safe_eval(f["formula"], {k: 1.0 for k in seen})  # uji sintaks dan nama
            for k in (f.get("show_if") or {}):
                if k not in seen: raise ManifestError(f"manifest: show_if pada {f['key']} merujuk '{k}' yang belum didefinisikan sebelumnya")
            seen.add(f["key"])
        for c in self.constraints:
            safe_eval(c["expr"], {k: 1.0 for k in seen})

    @property
    def features(self) -> list[str]:
        return [f["feature"] for f in self.fields if f.get("feature")]

    @property
    def feature_to_field(self) -> dict:
        return {f["feature"]: f for f in self.fields if f.get("feature")}

    @property
    def threshold(self):
        return self.data.get("threshold")

    # ---------- validasi dan rekode ----------
    def _visible(self, f: dict, clean: dict) -> bool:
        return all(clean.get(k) == v for k, v in (f.get("show_if") or {}).items())

    def validate(self, raw: dict) -> tuple[dict, list[str]]:
        errors, clean = [], {}
        raw = raw or {}
        for f in self.fields:
            k, t, lab = f["key"], f["type"], f["label"]
            if t == "derived": continue
            if not self._visible(f, clean):
                clean[k] = None
                continue
            v = raw.get(k)
            if v is None or (isinstance(v, str) and not v.strip()):
                if f.get("required", True): errors.append(f"{lab} wajib diisi.")
                clean[k] = None
                continue
            if t == "number":
                try:
                    if isinstance(v, bool): raise ValueError
                    x = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
                    if math.isnan(x) or math.isinf(x): raise ValueError
                except (TypeError, ValueError):
                    errors.append(f"{lab} harus berupa angka."); clean[k] = None; continue
                if x < f["min"] or x > f["max"]:
                    errors.append(f"{lab} harus antara {fmt_num(f['min'])} dan {fmt_num(f['max'])}."); clean[k] = None; continue
                if f.get("integer") and x != round(x):
                    errors.append(f"{lab} harus bilangan bulat."); clean[k] = None; continue
                clean[k] = int(x) if f.get("integer") else x
            elif t == "select":
                if v not in [o["label"] for o in f["options"]]:
                    errors.append(f"Pilihan {lab.lower()} tidak valid."); clean[k] = None; continue
                clean[k] = v
            elif t == "yesno":
                b = {"Ya": True, "Tidak": False}.get(v, v) if isinstance(v, str) else v
                if not isinstance(b, bool):
                    errors.append(f"Pilihan {lab.lower()} tidak valid."); clean[k] = None; continue
                clean[k] = b
        if errors:
            return clean, errors
        for f in self.fields:
            if f["type"] == "derived":
                nums = {k: v for k, v in clean.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
                try:
                    clean[f["key"]] = round(float(safe_eval(f["formula"], nums)), f.get("decimals", 1))
                except Exception:
                    errors.append(f"{f['label']} tidak dapat dihitung dari isian yang ada.")
        ctx = {k: (v if v is not None else 0) for k, v in clean.items()}
        for c in self.constraints:
            try:
                if not safe_eval(c["expr"], ctx): errors.append(c["message"])
            except Exception:
                errors.append(c.get("message", "Isian tidak konsisten."))
        return clean, errors

    def to_row(self, clean: dict) -> dict:
        row = {}
        for f in self.fields:
            if not f.get("feature"): continue
            v, t = clean.get(f["key"]), f["type"]
            if v is None:
                row[f["feature"]] = f.get("hidden_value", 0.0 if t in ("yesno", "number", "derived") else None)
            elif t in ("number", "derived"):
                row[f["feature"]] = float(v)
            elif t == "select":
                row[f["feature"]] = next(o["model"] for o in f["options"] if o["label"] == v)
            else:
                row[f["feature"]] = f.get("model_yes", 1.0) if v else f.get("model_no", 0.0)
        return row

    # ---------- teks tampilan ----------
    def text(self, f: dict, v) -> str:
        if v is None: return "-"
        t = f["type"]
        if t in ("number", "derived"):
            s = fmt_num(v, f.get("decimals") if t == "derived" or "decimals" in f else (0 if f.get("integer") else None))
            return f["format"].replace("{v}", s) if f.get("format") else (f"{s} {f['unit']}" if f.get("unit") else s)
        if t == "yesno": return "Ya" if v else "Tidak"
        return str(v)

    def display(self, clean: dict) -> list[dict]:
        return [{"label": f["label"], "nilai": self.text(f, clean.get(f["key"]))} for f in self.fields]

    def summary(self, clean: dict) -> list[dict]:
        out = []
        for c in self.data.get("list_columns", []):
            def sub(m):
                f = self.by_key.get(m.group(1))
                v = clean.get(m.group(1))
                if f is None or v is None: return "-"
                if f["type"] in ("number", "derived"): return fmt_num(v, f.get("decimals") if "decimals" in f else (0 if f.get("integer") else None))
                return self.text(f, v)
            out.append({"label": c["label"], "nilai": re.sub(r"\{(\w+)\}", sub, c["template"])})
        return out

    # ---------- skema publik untuk antarmuka ----------
    def public(self) -> dict:
        keep = ("key", "label", "group", "type", "unit", "min", "max", "integer", "decimals", "hint", "placeholder", "show_if", "formula", "required")
        fields = []
        for f in self.fields:
            o = {k: f[k] for k in keep if k in f}
            if f["type"] == "select": o["options"] = [x["label"] for x in f["options"]]
            fields.append(o)
        d = self.data
        return {"fields": fields, "groups": list(dict.fromkeys(f["group"] for f in self.fields)), "constraints": self.constraints,
                "list_columns": [c["label"] for c in d.get("list_columns", [])], "trend": d.get("trend"), "advice": d.get("advice", {}),
                "interpretation": d.get("interpretation", []), "target": d.get("target", {}), "info": d.get("info", {}),
                "app": d.get("app", {}), "pages": d.get("pages", {})}


def load_default() -> Manifest:
    return Manifest(json.loads(DEFAULT_PATH.read_text(encoding="utf-8")), "bawaan (CKD)")


def load_file(path: Path) -> Manifest:
    try:
        return Manifest(json.loads(Path(path).read_text(encoding="utf-8")), str(path))
    except json.JSONDecodeError as e:
        raise ManifestError(f"manifest bukan JSON yang valid: {e}") from e
