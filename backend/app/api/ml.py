"""ML inference API: real model predictions only — no mocks, no fallbacks.

Endpoints (all JWT-protected):
  GET  /api/ml/crop-yield/options      -> supported crops/states/seasons
  POST /api/ml/crop-yield/predict      -> pre-season yield forecast
  POST /api/ml/plant-disease/predict   -> leaf image disease classification
"""
from __future__ import annotations

import csv
import json
import logging
import math
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required
from prometheus_client import Counter, Histogram

from ..models import db, PredictionHistory
from ..services.ml_service import (ModelUnavailable, get_yield_predictor,
                                   predict_disease_image)

ml_bp = Blueprint("ml", __name__)
logger = logging.getLogger("AgroSaaS-ML-API")

# --- ML observability (exposed via /metrics) ---
PREDICTIONS = Counter(
    "agrosaas_predictions_total",
    "ML predictions served", ["model", "kind", "status"])
INFERENCE_LATENCY = Histogram(
    "agrosaas_inference_seconds",
    "Model inference latency", ["model"])
HISTORY_FAILURES = Counter(
    "agrosaas_history_write_failures_total",
    "Prediction-history persistence failures", ["kind"])

# --- lightweight per-user rate limit (in-memory, sliding window) ---
RATE_LIMIT = 30          # requests
RATE_WINDOW = 60         # seconds
_hits: dict[str, deque] = defaultdict(deque)

ALLOWED_IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB (app-level cap is 16 MB)

# fields that must NEVER be accepted as model features (post-planting totals)
FORBIDDEN_FIELDS = {"Annual_Rainfall", "rainfall", "Fertilizer", "fertilizer",
                    "Pesticide", "pesticide", "Production", "production",
                    "Area", "area", "yield_calc"}

LAG_FIELDS = ["yield_lag1", "rainfall_lag1", "fertilizer_lag1", "pesticide_lag1"]


def _rate_limited(user_key: str) -> bool:
    now = time.time()
    q = _hits[user_key]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        return True
    q.append(now)
    return False


def _err(msg, code=400):
    return jsonify({"error": msg}), code


def _is_demo() -> bool:
    """True when the current request carries the read-only demo claim.

    Demo identities may run inference but must never persist
    PredictionHistory or mutate any other state.
    """
    try:
        return bool((get_jwt() or {}).get("demo"))
    except RuntimeError:
        return False


@ml_bp.route("/crop-yield/options", methods=["GET"])
@jwt_required()
def yield_options():
    try:
        svc = get_yield_predictor()
        return jsonify({"supported": svc["supported"],
                        "model": svc["meta"].get("model_name", "crop_yield_v1")})
    except ModelUnavailable as e:
        logger.error("yield options failed: %s", e)
        return _err("prediction service unavailable", 503)


@ml_bp.route("/models", methods=["GET"])
@jwt_required()
def model_cards():
    """Model cards: real metrics read from packaged artifact metadata.

    Powers the 'Model Performance' UI — every number comes from the
    committed evaluation artifacts, nothing is computed or fabricated
    at request time.
    """
    from ..services import ml_service as svc

    cards = {}

    try:
        ymeta = (json.loads(svc.YIELD_META.read_text())
                 if svc.YIELD_META.exists() else {})
        ytm = svc.ARTIFACTS_DIR / "crop_yield" / "test_metrics.json"
        cards["crop_yield"] = {
            "model_name": ymeta.get("model_name", "crop_yield_gradient_boosting"),
            "task": "regression",
            "target": ymeta.get("target", "crop yield"),
            "units": ymeta.get("units"),
            "features": ymeta.get("input_features", []),
            "test_metrics": (json.loads(ytm.read_text()) if ytm.exists() else None),
            "split": ymeta.get("split"),
            "available": svc.YIELD_BUNDLE.exists(),
            "limitations": [
                "State-level average yield, not a farm-level forecast.",
                "Lagged features are imputed with indicators when absent.",
            ],
        }
    except Exception as e:
        logger.error("yield model card failed: %s", e)
        cards["crop_yield"] = {"available": False, "error": "metadata unreadable"}

    try:
        dtm = svc.ARTIFACTS_DIR / "plant_disease" / "test_metrics.json"
        dmeta = json.loads(dtm.read_text()) if dtm.exists() else {}
        per_class_path = svc.ARTIFACTS_DIR / "plant_disease" / "test_per_class.csv"
        per_class = []
        if per_class_path.exists():
            with open(per_class_path, newline="") as fh:
                per_class = [
                    {k: (float(v) if k != "class" else v)
                     for k, v in row.items()}
                    for row in csv.DictReader(fh)]
        c2i = (json.loads(svc.DISEASE_CLASS_INDEX.read_text())
               if svc.DISEASE_CLASS_INDEX.exists() else {})
        cards["plant_disease"] = {
            "model_name": "plant_disease_mnv3small_logreg",
            "task": "classification",
            "num_classes": len(c2i),
            "backbone": "MobileNetV3Small (ImageNet, packaged offline weights)",
            "image_size": svc.IMAGE_SIZE,
            "test_metrics": dmeta or None,
            "per_class": per_class,
            "available": (svc.DISEASE_HEAD.exists()
                          and svc.BACKBONE_WEIGHTS.exists()),
            "limitations": [
                "Trained on controlled PlantVillage images; real-field "
                "accuracy is expected to be lower.",
            ],
        }
    except Exception as e:
        logger.error("disease model card failed: %s", e)
        cards["plant_disease"] = {"available": False, "error": "metadata unreadable"}

    return jsonify({"models": cards})


@ml_bp.route("/crop-yield/predict", methods=["POST"])
@jwt_required()
def yield_predict():
    user_id = get_jwt_identity()
    if _rate_limited(f"yield:{user_id}"):
        return _err("rate limit exceeded, try again later", 429)

    data = request.get_json(silent=True) or {}
    bad = FORBIDDEN_FIELDS & set(data.keys())
    if bad:
        return _err(f"unsupported inputs (post-planting/derived fields): "
                    f"{sorted(bad)}", 400)

    try:
        svc = get_yield_predictor()
    except ModelUnavailable as e:
        logger.error("yield model unavailable: %s", e)
        return _err("prediction service unavailable", 503)

    sup = svc["supported"]
    crop = str(data.get("crop", "")).strip()
    state = str(data.get("state", "")).strip()
    season = str(data.get("season", "")).strip()
    raw_year = data.get("crop_year") if "crop_year" in data else data.get("year")
    if isinstance(raw_year, bool):
        return _err("crop_year must be an integer", 400)
    try:
        year = int(raw_year)
    except (TypeError, ValueError):
        return _err("crop_year must be an integer", 400)

    errors = {}
    if crop not in sup["crops"]:
        errors["crop"] = f"unsupported crop; choose from {len(sup['crops'])} supported values"
    if state not in sup["states"]:
        errors["state"] = f"unsupported state; choose from {len(sup['states'])} supported values"
    if season not in sup["seasons"]:
        errors["season"] = f"unsupported season; choose from {sup['seasons']}"
    if not (1990 <= year <= 2030):
        errors["crop_year"] = "must be between 1990 and 2030"
    # lagged features: optional floats; missing -> NaN -> training-time imputation
    lags = {}
    for f in LAG_FIELDS:
        v = data.get(f)
        if v in (None, ""):
            lags[f] = float("nan")
        else:
            try:
                lags[f] = float(v)
                if not math.isfinite(lags[f]) or lags[f] < 0:
                    errors[f] = "must be a finite number >= 0"
            except (TypeError, ValueError):
                errors[f] = "must be a number"
    if errors:
        return jsonify({"error": "validation failed", "details": errors}), 400

    record = {"Crop": crop, "State": state, "Season": season,
              "Crop_Year": year, **lags}
    t0 = time.time()
    try:
        pred = svc["predict"](record)
    except Exception as e:
        PREDICTIONS.labels(model="crop_yield", kind="yield",
                           status="error").inc()
        logger.error("yield inference failed: %s", e, exc_info=True)
        return _err("inference failed", 500)
    INFERENCE_LATENCY.labels(model="crop_yield").observe(time.time() - t0)
    PREDICTIONS.labels(model="crop_yield", kind="yield",
                       status="ok").inc()

    meta = svc["meta"]
    resp = {
        "predicted_yield": round(pred, 4),
        "unit": None,
        "unit_note": "Official dataset definition is production per unit area "
                     "(metric tons/hectare; reports 09/16), but an empirical "
                     "audit found possible mixed unit conventions for some "
                     "crops — treat absolute values as relative, not an "
                     "absolute agronomic measure.",
        "crop": crop, "state": state, "season": season, "crop_year": year,
        "model_name": meta.get("model_name", "crop_yield_gradient_boosting"),
        "model_version": "v1",
        "prediction_mode": "pre_season_forecast",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "limitations": [
            "State-level average yield, not a farm-level forecast.",
            "Lagged features absent for first recorded season of a "
            "state-crop-season combination (imputed with indicators).",
        ],
    }

    user_id = get_jwt_identity()
    if user_id and not _is_demo():
        try:
            db.session.add(PredictionHistory(
                user_id=uuid.UUID(str(user_id)), prediction_type="yield",
                inputs={"crop": crop, "state": state, "season": season,
                        "crop_year": year,
                        # NaN is not valid JSON (breaks PostgreSQL JSONB) —
                        # store null for missing lags instead.
                        "lags": {k: (None if isinstance(v, float) and
                                     math.isnan(v) else v)
                                 for k, v in lags.items()}},
                result=str(round(pred, 4))))
            db.session.commit()
        except Exception as e:
            HISTORY_FAILURES.labels(kind="yield").inc()
            logger.warning("history write failed: %s", e)
            db.session.rollback()
    return jsonify(resp), 200


@ml_bp.route("/plant-disease/predict", methods=["POST"])
@jwt_required()
def disease_predict():
    user_id = get_jwt_identity()
    if _rate_limited(f"disease:{user_id}"):
        return _err("rate limit exceeded, try again later", 429)

    if "image" not in request.files:
        return _err("multipart field 'image' is required", 400)
    f = request.files["image"]
    if not f or not f.filename:
        return _err("empty file upload", 400)
    ext = "." + f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    if ext not in ALLOWED_IMAGE_EXT:
        return _err(f"unsupported file type '{ext}'; allowed: {sorted(ALLOWED_IMAGE_EXT)}", 400)
    data = f.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        return _err("image exceeds 8 MB limit", 413)
    if not data:
        return _err("empty image file", 400)

    t0 = time.time()
    try:
        result = predict_disease_image(data)
    except ValueError as e:
        PREDICTIONS.labels(model="plant_disease", kind="disease",
                           status="invalid_input").inc()
        return _err(str(e), 400)
    except ModelUnavailable as e:
        PREDICTIONS.labels(model="plant_disease", kind="disease",
                           status="unavailable").inc()
        logger.error("disease model unavailable: %s", e)
        return _err("prediction service unavailable", 503)
    except Exception as e:
        PREDICTIONS.labels(model="plant_disease", kind="disease",
                           status="error").inc()
        logger.error("disease inference failed: %s", e, exc_info=True)
        return _err("inference failed", 500)
    INFERENCE_LATENCY.labels(model="plant_disease").observe(time.time() - t0)
    PREDICTIONS.labels(model="plant_disease", kind="disease",
                       status="ok").inc()

    cls = result["predicted_class"]
    plant, _, disease = cls.partition("___")
    is_healthy = disease.strip().lower() == "healthy"
    resp = {
        "predicted_class": cls,
        "plant": plant.replace("_", " ").strip(),
        "disease": None if is_healthy else disease.replace("_", " ").strip(),
        "status": "healthy" if is_healthy else "disease_detected",
        "confidence": result["top_k"][0]["confidence"],
        "top_k": result["top_k"],
        "model_name": "plant_disease_mnv3small_logreg",
        "model_version": "v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "confidence_note": "Model confidence on PlantVillage-domain images; "
                           "not a verified probability of field accuracy.",
        "limitations": [
            "Trained on controlled PlantVillage images; real-field accuracy "
            "is expected to be lower until validated on field photos.",
        ],
    }

    if not _is_demo():
        try:
            db.session.add(PredictionHistory(
                user_id=uuid.UUID(str(user_id)), prediction_type="disease",
                inputs={"filename": f.filename, "size_bytes": len(data)},
                result=cls, confidence=result["top_k"][0]["confidence"]))
            db.session.commit()
        except Exception as e:
            HISTORY_FAILURES.labels(kind="disease").inc()
            logger.warning("history write failed: %s", e)
            db.session.rollback()
    return jsonify(resp), 200
