"""Backend audit tests: auth, farms CRUD, ownership/IDOR, sensors, history."""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/agro_test_backend.sqlite")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-tests-only-32b")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-tests-only-32b")

from app import create_app  # noqa: E402
from app.models import db, User, Farm, CropRecord, SensorData, PredictionHistory  # noqa: E402
from flask_jwt_extended import create_access_token  # noqa: E402


@pytest.fixture(scope="module")
def ctx():
    app = create_app()
    with app.app_context():
        db.create_all()
        # two users with one farm each
        u1 = User.query.filter_by(email="u1@test.com").first() or User(
            email="u1@test.com", password_hash="x", full_name="User One")
        u2 = User.query.filter_by(email="u2@test.com").first() or User(
            email="u2@test.com", password_hash="x", full_name="User Two")
        if u1.id is None:
            db.session.add_all([u1, u2]); db.session.commit()
        f1 = Farm.query.filter_by(name="FarmOne").first()
        if f1 is None:
            f1 = Farm(user_id=u1.id, name="FarmOne", location="BLR", total_area=5)
            f2 = Farm(user_id=u2.id, name="FarmTwo")
            db.session.add_all([f1, f2]); db.session.commit()
            f2id = str(f2.id)
        else:
            f2 = Farm.query.filter_by(name="FarmTwo").first()
            f2id = str(f2.id)
        ids = {"u1": str(u1.id), "u2": str(u2.id), "f1": str(f1.id), "f2": f2id}
    c = app.test_client()
    c._app = app
    c._ids = ids
    with app.app_context():
        c._t1 = create_access_token(identity=ids["u1"])
        c._t2 = create_access_token(identity=ids["u2"])
    return c


def H(c, tok=None):
    return {"Authorization": f"Bearer {tok or c._t1}"}


# ---------- auth ----------

def test_register_and_login(ctx):
    email = f"reg{uuid.uuid4().hex[:8]}@test.com"
    r = ctx.post("/api/auth/register", json={
        "email": email, "password": "secret123", "full_name": "Reg User"})
    assert r.status_code == 201
    r = ctx.post("/api/auth/register", json={
        "email": email, "password": "secret123"})
    assert r.status_code == 400  # duplicate
    r = ctx.post("/api/auth/login", json={"email": email, "password": "secret123"})
    assert r.status_code == 200 and "access_token" in r.get_json()
    r = ctx.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert r.status_code == 401


def test_me(ctx):
    r = ctx.get("/api/auth/me", headers=H(ctx))
    assert r.status_code == 200
    assert r.get_json()["email"] == "u1@test.com"
    assert ctx.get("/api/auth/me").status_code == 401


# ---------- farms CRUD + IDOR ----------

def test_farm_crud_own(ctx):
    r = ctx.post("/api/farms/", headers=H(ctx), json={
        "name": "NewFarm", "location": "Hubli", "total_area": 10, "soil_type": "Black"})
    assert r.status_code == 201
    fid = r.get_json()["id"]
    assert ctx.get(f"/api/farms/{fid}", headers=H(ctx)).status_code == 200
    assert ctx.patch(f"/api/farms/{fid}", headers=H(ctx),
                     json={"name": "Renamed"}).status_code == 200
    assert ctx.delete(f"/api/farms/{fid}", headers=H(ctx)).status_code == 200
    assert ctx.get(f"/api/farms/{fid}", headers=H(ctx)).status_code == 404


def test_farm_list_isolated(ctx):
    r1 = ctx.get("/api/farms/", headers=H(ctx, ctx._t1)).get_json()
    r2 = ctx.get("/api/farms/", headers=H(ctx, ctx._t2)).get_json()
    names1 = {f["name"] for f in r1}; names2 = {f["name"] for f in r2}
    assert "FarmOne" in names1 and "FarmTwo" not in names1
    assert "FarmTwo" in names2 and "FarmOne" not in names2


def test_farm_idor_blocked(ctx):
    """User1 must not read/modify/delete user2's farm."""
    f2 = ctx._ids["f2"]
    assert ctx.get(f"/api/farms/{f2}", headers=H(ctx)).status_code == 404
    assert ctx.patch(f"/api/farms/{f2}", headers=H(ctx),
                     json={"name": "hijack"}).status_code == 404
    assert ctx.delete(f"/api/farms/{f2}", headers=H(ctx)).status_code == 404
    assert ctx.get(f"/api/farms/{f2}/crops", headers=H(ctx)).status_code == 404
    assert ctx.post(f"/api/farms/{f2}/crops", headers=H(ctx),
                    json={"crop_name": "Wheat"}).status_code == 404


def test_farm_validation(ctx):
    assert ctx.post("/api/farms/", headers=H(ctx), json={}).status_code == 400
    assert ctx.post("/api/farms/", headers=H(ctx),
                    json={"name": "X", "total_area": -3}).status_code == 400


def test_crop_crud(ctx):
    fid = ctx._ids["f1"]
    r = ctx.post(f"/api/farms/{fid}/crops", headers=H(ctx),
                 json={"crop_name": "Wheat", "planting_date": "2025-06-01"})
    assert r.status_code == 201
    crops = ctx.get(f"/api/farms/{fid}/crops", headers=H(ctx)).get_json()
    assert any(c["crop_name"] == "Wheat" for c in crops)
    # user2 cannot see user1's crops
    assert ctx.get(f"/api/farms/{fid}/crops", headers=H(ctx, ctx._t2)).status_code == 404


# ---------- sensors ----------

def test_sensor_own_farm(ctx):
    r = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f1"], "temperature": 30, "humidity": 55,
        "soil_moisture": 40, "ph_level": 6.5})
    assert r.status_code == 201


def test_sensor_idor_blocked(ctx):
    """Cannot write sensor data to another user's farm."""
    r = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f2"], "temperature": 30})
    assert r.status_code == 404


def test_sensor_range_validation(ctx):
    for bad in ({"temperature": 999}, {"humidity": 150}, {"ph_level": 99},
                {"soil_moisture": -5}):
        payload = {"farm_id": ctx._ids["f1"], **bad}
        r = ctx.post("/api/sensors/data", headers=H(ctx), json=payload)
        assert r.status_code == 400, bad
    r = ctx.post("/api/sensors/data", headers=H(ctx),
                 json={"farm_id": "not-a-uuid", "temperature": 30})
    assert r.status_code == 400


def test_sensor_requires_auth(ctx):
    assert ctx.post("/api/sensors/data", json={}).status_code == 401


# ---------- history ----------

def test_history_returns_own_predictions(ctx):
    with ctx._app.app_context():
        u1 = User.query.filter_by(email="u1@test.com").first()
        if not PredictionHistory.query.filter_by(user_id=u1.id).first():
            db.session.add(PredictionHistory(
                user_id=u1.id, prediction_type="yield",
                inputs={"crop": "Rice"}, result="1.75"))
            db.session.commit()
    r = ctx.get("/api/history/", headers=H(ctx))
    assert r.status_code == 200
    rows = r.get_json()
    assert any(x["result"] == "1.75" for x in rows)
    assert ctx.get("/api/history/").status_code == 401


# ---------- security headers / CORS ----------

def test_security_headers_present(ctx):
    r = ctx.get("/")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"


def test_cors_restricted(ctx):
    r = ctx.get("/api/ml/crop-yield/options",
                headers={**H(ctx), "Origin": "https://evil.example.com"})
    # flask_cors with explicit origins must not emit allow-origin for strangers
    assert r.headers.get("Access-Control-Allow-Origin") != "https://evil.example.com"
