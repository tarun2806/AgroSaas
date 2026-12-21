"""Phase 4G: integration tests for the ML inference API.

Uses the Flask test client against a temporary SQLite DB. The yield model is
real (joblib bundle); the disease endpoint tests cover validation paths and
one real inference on a frozen-manifest image (not part of any test partition
usage — read-only).
"""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/agro_test_ml_api.sqlite")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-tests-only-32b")

from app import create_app  # noqa: E402
from app.models import db  # noqa: E402
from flask_jwt_extended import create_access_token  # noqa: E402


@pytest.fixture(scope="module")
def client():
    app = create_app()
    with app.app_context():
        db.create_all()
    c = app.test_client()
    with app.app_context():
        token = create_access_token(identity="00000000-0000-0000-0000-000000000001")
    c._token = token  # type: ignore[attr-defined]
    c._app = app  # type: ignore[attr-defined]
    return c


def _h(c):
    return {"Authorization": f"Bearer {c._token}"}


# ---------- auth ----------

def test_yield_predict_requires_auth(client):
    r = client.post("/api/ml/crop-yield/predict", json={})
    assert r.status_code == 401


def test_disease_predict_requires_auth(client):
    r = client.post("/api/ml/plant-disease/predict",
                    data={"image": (io.BytesIO(b"x"), "a.jpg")},
                    content_type="multipart/form-data")
    assert r.status_code == 401


def test_yield_options_requires_auth(client):
    assert client.get("/api/ml/crop-yield/options").status_code == 401


def test_expired_token_rejected(client):
    from datetime import timedelta
    with client._app.app_context():
        expired = create_access_token(
            identity="00000000-0000-0000-0000-000000000001",
            expires_delta=timedelta(seconds=-10))
    r = client.get("/api/ml/crop-yield/options",
                   headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401


def test_tampered_token_rejected(client):
    tok = client._token
    tampered = tok[:-4] + ("AAAA" if not tok.endswith("AAAA") else "BBBB")
    r = client.get("/api/ml/crop-yield/options",
                   headers={"Authorization": f"Bearer {tampered}"})
    assert r.status_code == 401


def test_legacy_fake_endpoints_removed(client):
    """Remediation: heuristic/random prediction endpoints must not exist."""
    assert client.post("/api/yield/predict", json={}).status_code == 404
    assert client.post("/api/pest/detect", data={}).status_code == 404
    assert client.get("/api/pest/recommendation").status_code == 404


def test_health_reports_integrated_ai(client):
    r = client.get("/health")
    assert r.status_code in (200, 503)
    assert r.get_json()["ai"] == "integrated"


def test_weak_secret_rejected(monkeypatch):
    """Config must refuse secrets shorter than 32 chars."""
    import importlib
    import app.config as cfg
    monkeypatch.setenv("JWT_SECRET_KEY", "tooshort")
    try:
        with pytest.raises(RuntimeError):
            importlib.reload(cfg)
    finally:
        monkeypatch.undo()
        importlib.reload(cfg)


# ---------- crop yield ----------

def test_yield_options_shape(client):
    r = client.get("/api/ml/crop-yield/options", headers=_h(client))
    assert r.status_code == 200
    sup = r.get_json()["supported"]
    for k in ("crops", "states", "seasons"):
        assert len(sup[k]) > 0
    assert "Rice" in sup["crops"] and "Kharif" in sup["seasons"]


def test_yield_predict_valid(client):
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "Rice", "state": "Karnataka", "season": "Kharif",
        "crop_year": 2021, "yield_lag1": 2.1})
    assert r.status_code == 200
    d = r.get_json()
    assert isinstance(d["predicted_yield"], float)
    assert d["model_version"] == "v2"
    assert d["prediction_mode"] == "pre_season_forecast"
    assert "crop_yield" in d["model_name"]


def test_yield_predict_no_lags_uses_imputation(client):
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "Wheat", "state": "Punjab", "season": "Rabi", "crop_year": 2020})
    assert r.status_code == 200
    assert isinstance(r.get_json()["predicted_yield"], float)


def test_yield_predict_rejects_unsupported_crop(client):
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "NotACrop", "state": "Punjab", "season": "Rabi", "crop_year": 2020})
    assert r.status_code == 400
    assert "crop" in r.get_json()["details"]


def test_yield_predict_rejects_unsupported_state(client):
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "Rice", "state": "Atlantis", "season": "Kharif", "crop_year": 2020})
    assert r.status_code == 400


def test_yield_predict_rejects_bad_year(client):
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "Rice", "state": "Punjab", "season": "Kharif", "crop_year": "abc"})
    assert r.status_code == 400


def test_yield_predict_rejects_forbidden_fields(client):
    for field in ("Annual_Rainfall", "Fertilizer", "Production", "yield_calc"):
        r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
            "crop": "Rice", "state": "Punjab", "season": "Kharif",
            "crop_year": 2020, field: 1})
        assert r.status_code == 400, field
        assert "unsupported inputs" in r.get_json()["error"]


def test_yield_predict_rejects_negative_lag(client):
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "Rice", "state": "Punjab", "season": "Kharif",
        "crop_year": 2020, "yield_lag1": -5})
    assert r.status_code == 400


def test_yield_predict_rejects_nonfinite_lag(client):
    """NaN/Infinity lags must be rejected — they are not valid JSON/JSONB."""
    for bad in ("nan", "NaN", "inf", "-inf", "Infinity"):
        r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
            "crop": "Rice", "state": "Punjab", "season": "Kharif",
            "crop_year": 2020, "yield_lag1": bad})
        assert r.status_code == 400, bad


def test_yield_missing_lags_return_valid_json(client):
    """Missing lags must impute cleanly and return valid JSON without history writes."""
    import json
    import math
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "Maize", "state": "Madhya Pradesh", "season": "Kharif",
        "crop_year": 2019})
    assert r.status_code == 200
    body = r.get_json()
    assert math.isfinite(body["predicted_yield"])
    json.dumps(body, allow_nan=False)  # must be strictly valid JSON


# ---------- plant disease ----------

def test_disease_rejects_missing_image(client):
    r = client.post("/api/ml/plant-disease/predict", headers=_h(client), data={})
    assert r.status_code == 400


def test_disease_rejects_bad_extension(client):
    r = client.post("/api/ml/plant-disease/predict", headers=_h(client),
                    data={"image": (io.BytesIO(b"x"), "evil.exe")},
                    content_type="multipart/form-data")
    assert r.status_code == 400


def test_disease_rejects_corrupt_image(client):
    r = client.post("/api/ml/plant-disease/predict", headers=_h(client),
                    data={"image": (io.BytesIO(b"this is not an image"), "bad.jpg")},
                    content_type="multipart/form-data")
    assert r.status_code == 400
    assert "invalid" in r.get_json()["error"].lower() or "corrupt" in r.get_json()["error"].lower()


@pytest.mark.slow
def test_disease_real_inference(client):
    """Full pipeline on a real PlantVillage image (read-only)."""
    img = (REPO / "dataset" / "plantvillage dataset" / "color" /
           "Tomato___Late_blight" /
           "5f21282c-e2ef-4c4a-ace1-b5701fe7effc___GHLB2 Leaf 8999.JPG")
    if not img.exists():
        pytest.skip("dataset image not present")
    r = client.post("/api/ml/plant-disease/predict", headers=_h(client),
                    data={"image": (img.open("rb"), "leaf.jpg")},
                    content_type="multipart/form-data")
    assert r.status_code == 200
    d = r.get_json()
    assert d["predicted_class"] == "Tomato___Late_blight"
    assert d["plant"] == "Tomato"
    assert d["disease"] == "Late blight"
    assert d["status"] == "disease_detected"
    assert 0.0 <= d["confidence"] <= 1.0
    assert d["model_version"] == "v2"


# ---------- model cards ----------

def test_models_endpoint_requires_auth(client):
    assert client.get("/api/ml/models").status_code == 401


def test_models_endpoint_returns_real_metrics(client):
    r = client.get("/api/ml/models", headers=_h(client))
    assert r.status_code == 200
    models = r.get_json()["models"]
    y = models["crop_yield"]
    assert y["available"] is True
    assert y["test_metrics"]["n"] > 0
    assert "mae" in y["test_metrics"] and "r2" in y["test_metrics"]
    d = models["plant_disease"]
    assert d["available"] is True
    assert d["test_metrics"]["accuracy"] > 0
    assert d["num_classes"] == 38
    assert len(d["per_class"]) == 38


def test_yield_rejects_boolean_year_and_no_duplicate_state_key(client):
    r1 = client.post("/api/ml/crop-yield/predict", headers=_h(client),
                     json={"crop": "Rice", "state": "Karnataka",
                           "season": "Kharif", "crop_year": True})
    assert r1.status_code == 400
    r2 = client.post("/api/ml/crop-yield/predict", headers=_h(client),
                     json={"crop": "Rice", "state": "NotAState",
                           "season": "Kharif", "crop_year": 2024})
    assert r2.status_code == 400
    details = r2.get_json()["details"]
    assert "state" in details and "states" not in details


def test_disease_exif_orientation_transposed(monkeypatch):
    """JPEG with EXIF Orientation=6 (rotate 90 CW) must be transposed before
    reaching the model backbone so smartphone photos are oriented properly."""
    import numpy as np
    from PIL import Image
    from app.services import ml_service

    captured = {}

    class _FakeBackbone:
        def __call__(self, tensor, training=False):
            captured["tensor"] = tensor.numpy()
            import tensorflow as tf
            return tf.zeros((1, 1, 1, 576), dtype=tf.float32)

    class _FakeHead:
        def predict_proba(self, x):
            p = np.zeros((1, 2), dtype=np.float32)
            p[0, 0] = 1.0
            return p

    monkeypatch.setattr(ml_service, "_load_disease", lambda: {
        "backbone": _FakeBackbone(),
        "head": _FakeHead(),
        "class_index": {"A___healthy": 0, "B___healthy": 1},
        "index_to_class": {0: "A___healthy", 1: "B___healthy"},
    })

    # Landscape 40x20: left half red, right half blue.
    # With EXIF Orientation=6 (90 deg CW), top half becomes red, bottom half blue.
    arr = np.zeros((20, 40, 3), dtype=np.uint8)
    arr[:, :20, 0] = 255
    arr[:, 20:, 2] = 255
    img = Image.fromarray(arr, mode="RGB")
    exif = img.getexif()
    exif[274] = 6  # Orientation: Rotate 90 CW
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=95, exif=exif)

    res = ml_service.predict_disease_image(buf.getvalue())
    assert res["predicted_class"] == "A___healthy"
    t = captured["tensor"][0]  # shape (160, 160, 3), range [-1, 1]
    top_mean = t[:60].mean(axis=(0, 1))
    bot_mean = t[100:].mean(axis=(0, 1))
    assert top_mean[0] > top_mean[2] + 0.5, f"expected red top, got {top_mean}"
    assert bot_mean[2] > bot_mean[0] + 0.5, f"expected blue bottom, got {bot_mean}"


def test_disease_no_exif_jpeg_preserves_orientation(monkeypatch):
    """Ordinary JPEG without EXIF orientation metadata keeps left/right layout."""
    import numpy as np
    from PIL import Image
    from app.services import ml_service

    captured = {}

    class _FakeBackbone:
        def __call__(self, tensor, training=False):
            captured["tensor"] = tensor.numpy()
            import tensorflow as tf
            return tf.zeros((1, 1, 1, 576), dtype=tf.float32)

    class _FakeHead:
        def predict_proba(self, x):
            p = np.zeros((1, 2), dtype=np.float32)
            p[0, 1] = 1.0
            return p

    monkeypatch.setattr(ml_service, "_load_disease", lambda: {
        "backbone": _FakeBackbone(),
        "head": _FakeHead(),
        "class_index": {"A___healthy": 0, "B___healthy": 1},
        "index_to_class": {0: "A___healthy", 1: "B___healthy"},
    })

    arr = np.zeros((20, 40, 3), dtype=np.uint8)
    arr[:, :20, 0] = 255
    arr[:, 20:, 2] = 255
    buf = io.BytesIO()
    Image.fromarray(arr, mode="RGB").save(buf, format="JPEG", quality=95)

    res = ml_service.predict_disease_image(buf.getvalue())
    assert res["predicted_class"] == "B___healthy"
    t = captured["tensor"][0]
    left_mean = t[:, :60].mean(axis=(0, 1))
    right_mean = t[:, 100:].mean(axis=(0, 1))
    assert left_mean[0] > left_mean[2] + 0.5, f"expected red left, got {left_mean}"
    assert right_mean[2] > right_mean[0] + 0.5, f"expected blue right, got {right_mean}"


def test_dashboard_safe_prediction_wording(client):
    """Dashboard must use cautious non-diagnostic labels and show disclaimers."""
    html = client.get("/").data.decode("utf-8")
    assert "Possible Match" in html
    assert "AI model prediction" in html
    assert "Possible disease pattern" in html
    assert "Possible healthy match" in html
    assert "Other possible matches" in html
    assert "These percentages represent the model's output probabilities. They are not guarantees of prediction accuracy." in html
    assert "Confirm important decisions with a qualified agricultural expert." in html
    assert "PlantVillage" in html
    assert "Top Diagnosis" not in html
    assert "'Disease detected'" not in html


def test_disease_api_response_contract_unchanged(client, monkeypatch):
    """Mocked endpoint check (NOT model accuracy evidence): verifies existing
    API fields remain unchanged and no unapproved uncertainty fields are added."""
    from app.api import ml as ml_api
    from PIL import Image

    monkeypatch.setattr(ml_api, "predict_disease_image", lambda _b: {
        "predicted_class": "Tomato___Early_blight",
        "top_k": [
            {"class": "Tomato___Early_blight", "confidence": 0.62},
            {"class": "Tomato___Late_blight", "confidence": 0.21},
            {"class": "Tomato___Septoria_leaf_spot", "confidence": 0.08},
            {"class": "Tomato___Target_Spot", "confidence": 0.05},
            {"class": "Tomato___healthy", "confidence": 0.04},
        ],
        "probabilities": {"Tomato___Early_blight": 0.62},
    })
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (30, 100, 30)).save(buf, format="JPEG")
    r = client.post("/api/ml/plant-disease/predict", headers=_h(client),
                    data={"image": (io.BytesIO(buf.getvalue()), "leaf.jpg")},
                    content_type="multipart/form-data")
    assert r.status_code == 200
    d = r.get_json()
    for k in ("predicted_class", "plant", "disease", "status",
              "confidence", "top_k", "confidence_note", "limitations"):
        assert k in d
    assert len(d["top_k"]) == 5
    for forbidden in ("calibrated_confidence", "top2_margin", "uncertainty_level"):
        assert forbidden not in d


# ---------- human-in-the-loop feedback ----------

def test_feedback_requires_auth(client):
    assert client.post("/api/ml/feedback", json={}).status_code == 401
    assert client.get("/api/ml/feedback/summary").status_code == 401


def test_feedback_submit_and_summary(client):
    # Consent required
    assert client.post("/api/ml/feedback", headers=_h(client),
                       json={"task": "yield", "predicted_value": "1.0", "was_helpful": True}).status_code == 400
    # Invalid task rejected
    assert client.post("/api/ml/feedback", headers=_h(client),
                       json={"consent": True, "task": "other", "predicted_value": "1.0", "was_helpful": True}).status_code == 400
    # Missing unit for yield correction rejected
    assert client.post("/api/ml/feedback", headers=_h(client),
                       json={"consent": True, "task": "yield", "predicted_value": "2.41", "corrected_value": "2.85"}).status_code == 400
    # Valid yield correction queued as pending
    payload = {
        "consent": True,
        "task": "yield",
        "predicted_value": "2.41",
        "corrected_value": "2.85",
        "corrected_unit": "dataset_units",
        "was_helpful": False,
        "inputs": {"crop": "Rice", "state": "Karnataka", "season": "Kharif", "crop_year": 2024, "secret_filename": "dropme"},
    }
    r = client.post("/api/ml/feedback", headers=_h(client), json=payload)
    assert r.status_code == 201
    assert r.get_json()["status"] == "pending"
    # Duplicate pending submission deduplicated
    dr = client.post("/api/ml/feedback", headers=_h(client), json=payload)
    assert dr.status_code == 200
    assert dr.get_json()["status"] == "duplicate"
    # Unrestricted disease correction rejected
    assert client.post("/api/ml/feedback", headers=_h(client),
                       json={"consent": True, "task": "disease", "predicted_value": "Tomato___healthy", "corrected_value": "not-a-real-class"}).status_code == 400
    # Summary reflects queued item
    sr = client.get("/api/ml/feedback/summary", headers=_h(client))
    assert sr.status_code == 200
    sd = sr.get_json()
    assert sd["pending"] >= 1 and sd["total"] >= 1
