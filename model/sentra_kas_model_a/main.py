# ============================================================
# Endpoint inferensi Model A: menerima history qty harian per produk,
# fitur dihitung oleh modul yang SAMA dengan pelatihan (sentra_features.py), tanpa akses database.
#   POST /predict/model_a  -> prediksi total 7 hari + rentang 80%
#   POST /insight/model_a  -> prediksi + rekomendasi stok berbahasa Indonesia (GenAI)
# ============================================================
import datetime as dt
import math
import os
from typing import List, Optional

import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

import sentra_features as sf
from genai_insight import generate_insight

app = FastAPI(
    title="Sentra Kas Forecasting API (Model A)",
    description="Prediksi total unit terjual per produk 7 hari ke depan + rentang 80% + rekomendasi stok GenAI",
    version="2.1.0"
)

BUNDLE_PATH = os.environ.get("MODEL_A_BUNDLE", "deployed_models_a/model_a_bundle.pkl")
bundle = None
try:
    bundle = joblib.load(BUNDLE_PATH)      # dimuat sekali saat startup
    print("Model A berhasil dimuat:", bundle["model_tag"])
except Exception as e:
    print(f"Gagal memuat model: {str(e)}")


class SeriesItem(BaseModel):
    product_id: str
    product_name: Optional[str] = None       # opsional; hanya dipakai untuk teks insight
    history: List[Optional[float]]
    first_sale_date: Optional[str] = None
    category: Optional[str] = None
    demand_group: Optional[str] = None


class PredictRequest(BaseModel):
    request_id: str
    as_of_date: str
    horizon_days: int = 7
    series: List[SeriesItem]


class InsightRequest(PredictRequest):
    store_name: Optional[str] = None


@app.get("/")
def index():
    return {"status": "Server berjalan dengan baik! Silakan akses dokumen API di /docs"}


@app.get("/health")
def health():
    if bundle is None:
        return JSONResponse(status_code=503, content={"status": "loading", "model_tag": None})
    return {"status": "ok", "model_tag": bundle["model_tag"]}


def _ok(point, lower, upper):
    v = (point, lower, upper)
    return all(math.isfinite(x) for x in v) and 0 <= lower <= point <= upper


def _forecast(req: PredictRequest):
    """Validasi input, hitung fitur, prediksi. Mengembalikan (results, errors)."""
    if bundle is None:
        raise HTTPException(status_code=503, detail="Model belum termuat")
    try:
        as_of = dt.date.fromisoformat(req.as_of_date)
    except ValueError:
        raise HTTPException(status_code=422, detail="as_of_date harus YYYY-MM-DD")
    if req.horizon_days != sf.H:
        raise HTTPException(status_code=422, detail=f"horizon_days yang didukung saat ini: {sf.H}")
    if len(req.series) == 0 or len(req.series) > 500:
        raise HTTPException(status_code=422, detail="series harus berisi 1-500 produk")

    errors, valid_items, hists, ages, jasa, groups = [], [], [], [], [], []
    for it in req.series:
        h = it.history
        if not (1 <= len(h) <= sf.MAX_HIST) or any(x is None or not math.isfinite(x) or x < 0 for x in h):
            errors.append({"product_id": it.product_id, "error": "history harus 1-90 angka >= 0 (tanpa null/NaN)"})
            continue
        age = float("nan")
        if it.first_sale_date:
            try:
                age = float((as_of - dt.date.fromisoformat(it.first_sale_date)).days)
            except ValueError:
                errors.append({"product_id": it.product_id, "error": "first_sale_date harus YYYY-MM-DD atau null"})
                continue
            if age < 0:
                errors.append({"product_id": it.product_id, "error": "first_sale_date setelah as_of_date"})
                continue
        valid_items.append(it)
        hists.append(h)
        ages.append(age)
        jasa.append(1 if (it.category or "").lower() == "jasa" else 0)
        groups.append(it.demand_group or "sedang")

    results = []
    if valid_items:
        Hm = sf.history_matrix(hists)
        F = sf.compute_features(Hm, np.array(ages), np.array(jasa))
        P = sf.predict_bundle(bundle, F, groups)
        days = [(as_of + dt.timedelta(days=i + 1)).isoformat() for i in range(sf.H)]
        for i, it in enumerate(valid_items):
            point, lower, upper = float(P.point[i]), float(P.lower[i]), float(P.upper[i])
            method, warnings = P.method[i], []
            if not _ok(point, lower, upper):       # respons tidak valid -> MA7 murni
                point = round(float(F.qty_7d[i]), 2)
                lower, upper = round(max(0.0, point - 1), 2), round(point + 1, 2)
                method = "ma7_fallback"
            if len(it.history) < 28 or bool(P.insufficient[i]):
                warnings.append("INSUFFICIENT_HISTORY")
            if bool(P.clipped[i]):
                warnings.append("CLIPPED")
            per = round(point / sf.H, 2)
            daily_pts = [per] * (sf.H - 1) + [round(point - per * (sf.H - 1), 2)]
            daily = [{"date": d, "point": p, "lower": round(lower / sf.H, 2), "upper": round(upper / sf.H, 2)}
                     for d, p in zip(days, daily_pts)]
            results.append({
                "product_id": it.product_id,
                "total": {"point": round(point, 2), "lower": round(lower, 2), "upper": round(upper, 2)},
                "daily": daily,
                "method": method,
                "warnings": warnings,
            })
    return results, errors


def _envelope(req: PredictRequest):
    return {
        "request_id": req.request_id,
        "model_tag": bundle["model_tag"],
        "as_of_date": req.as_of_date,
        "horizon_days": req.horizon_days,
        "interval_level": 0.8,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }


@app.post("/predict")
@app.post("/predict/model_a")
def predict(req: PredictRequest):
    results, errors = _forecast(req)
    return {**_envelope(req), "predictions": results, "errors": errors}


@app.post("/insight/model_a")
def insight(req: InsightRequest):
    """Prediksi + rekomendasi stok berbahasa Indonesia dari model GenAI (fallback ke template bila API gagal)."""
    results, errors = _forecast(req)
    names = {it.product_id: (it.product_name or it.product_id) for it in req.series}
    preds = [{"name": names.get(r["product_id"], r["product_id"]), "point": r["total"]["point"],
              "lower": r["total"]["lower"], "upper": r["total"]["upper"],
              "method": r["method"], "warnings": r["warnings"]} for r in results]
    gen = generate_insight(preds, req.store_name)
    return {**_envelope(req), "insight": gen["insight"], "insight_source": gen["source"],
            "insight_model": gen["model"], "insight_note": gen["note"],
            "predictions": results, "errors": errors}
