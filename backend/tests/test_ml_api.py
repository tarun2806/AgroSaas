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
    assert d["model_version"] == "v1"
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


def test_yield_history_lags_are_json_safe(client):
    """Missing lags must persist as null, never NaN (PostgreSQL JSONB rejects NaN)."""
    import json
    r = client.post("/api/ml/crop-yield/predict", headers=_h(client), json={
        "crop": "Maize", "state": "Madhya Pradesh", "season": "Kharif",
        "crop_year": 2019})
    assert r.status_code == 200
    expected_result = str(r.get_json()["predicted_yield"])
    with client._app.app_context():
        # raw SQL: UUID columns on SQLite make ORM filtering brittle here
        row = db.session.execute(db.text(
            "SELECT inputs FROM prediction_history "
            "WHERE prediction_type='yield' AND result=:res "
            "ORDER BY created_at DESC LIMIT 1"),
            {"res": expected_result}).fetchone()
        assert row is not None, "prediction history row missing"
        inputs = json.loads(row[0])
        lags = inputs["lags"]
        # every missing lag must be null; nothing may be NaN/inf
        for v in lags.values():
            assert v is None or (isinstance(v, float) and v == v and abs(v) != float("inf"))
        json.dumps(inputs)  # must not raise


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
    assert d["model_version"] == "v1"
    # history must classify this as "disease", not legacy "pest"
    with client._app.app_context():
        row = db.session.execute(db.text(
            "SELECT prediction_type FROM prediction_history "
            "WHERE result=:res ORDER BY created_at DESC LIMIT 1"),
            {"res": d["predicted_class"]}).fetchone()
        assert row is not None
        assert row[0] == "disease"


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
