"""Backend audit tests: auth, farms CRUD, ownership/IDOR, sensors, history."""
from __future__ import annotations

import base64
import json
import os
import re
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


def test_change_password(ctx):
    email = f"pw{uuid.uuid4().hex[:8]}@test.com"
    assert ctx.post("/api/auth/register", json={
        "email": email, "password": "oldpassword1", "full_name": "Pw"}).status_code == 201
    r = ctx.post("/api/auth/login", json={"email": email, "password": "oldpassword1"})
    tok = r.get_json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    # wrong current password
    assert ctx.post("/api/auth/change-password", headers=h, json={
        "current_password": "nope", "new_password": "newpassword1"}).status_code == 400
    # too short
    assert ctx.post("/api/auth/change-password", headers=h, json={
        "current_password": "oldpassword1", "new_password": "short"}).status_code == 400
    # success
    assert ctx.post("/api/auth/change-password", headers=h, json={
        "current_password": "oldpassword1", "new_password": "newpassword1"}).status_code == 200
    assert ctx.post("/api/auth/login", json={"email": email, "password": "newpassword1"}).status_code == 200
    assert ctx.post("/api/auth/change-password", json={}).status_code == 401


def test_logout_and_dashboard(ctx):
    assert ctx.post("/api/auth/logout").status_code == 200
    # Auth UI pages removed — the dashboard is the only frontend surface
    # and receives a server-minted demo token.
    assert ctx.get("/").status_code == 200
    assert ctx.get("/register").status_code == 404
    assert ctx.get("/login").status_code == 404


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


def test_crop_update_delete(ctx):
    fid = ctx._ids["f1"]
    r = ctx.post(f"/api/farms/{fid}/crops", headers=H(ctx),
                 json={"crop_name": "Maize", "status": "growing"})
    cid = r.get_json()["id"]
    # update own crop
    r = ctx.patch(f"/api/farms/{fid}/crops/{cid}", headers=H(ctx),
                  json={"status": "harvested", "crop_name": "Maize Hybrid"})
    assert r.status_code == 200
    assert r.get_json()["status"] == "harvested"
    # user2 cannot update or delete user1's crop
    assert ctx.patch(f"/api/farms/{fid}/crops/{cid}", headers=H(ctx, ctx._t2),
                     json={"status": "x"}).status_code == 404
    assert ctx.delete(f"/api/farms/{fid}/crops/{cid}", headers=H(ctx, ctx._t2)).status_code == 404
    # invalid crop id
    assert ctx.patch(f"/api/farms/{fid}/crops/not-a-uuid", headers=H(ctx),
                     json={"status": "x"}).status_code == 404
    # delete own crop
    assert ctx.delete(f"/api/farms/{fid}/crops/{cid}", headers=H(ctx)).status_code == 200
    assert ctx.delete(f"/api/farms/{fid}/crops/{cid}", headers=H(ctx)).status_code == 404


def test_farm_area_rejects_nonfinite(ctx):
    """NaN/Infinity total_area must be rejected (NaN <= 0 is False)."""
    for bad in ("nan", "NaN", "inf", "-inf", "Infinity"):
        r = ctx.post("/api/farms/", headers=H(ctx),
                     json={"name": "BadArea", "total_area": bad})
        assert r.status_code == 400, bad
    fid = ctx._ids["f1"]
    assert ctx.patch(f"/api/farms/{fid}", headers=H(ctx),
                     json={"total_area": "nan"}).status_code == 400
    assert ctx.patch(f"/api/farms/{fid}", headers=H(ctx),
                     json={"total_area": "inf"}).status_code == 400


def test_farm_coordinates_validation(ctx):
    r = ctx.post("/api/farms/", headers=H(ctx), json={
        "name": "CoordFarm", "latitude": 12.97, "longitude": 77.59})
    assert r.status_code == 201
    fid = r.get_json()["id"]
    assert ctx.get(f"/api/farms/{fid}", headers=H(ctx)).get_json()["latitude"] == 12.97
    assert ctx.post("/api/farms/", headers=H(ctx), json={
        "name": "BadCoord", "latitude": 999}).status_code == 400


def test_ready_endpoint(ctx):
    r = ctx.get("/ready")
    assert r.status_code in (200, 503)
    d = r.get_json()
    assert "ready" in d and "checks" in d
    assert d["checks"]["db"] == "connected"
    assert d["checks"]["ml"] in ("available", "unavailable")


def test_history_normalizes_legacy_pest_type(ctx):
    # use u2 so u1's history fixture in other tests is unaffected
    with ctx._app.app_context():
        u2 = User.query.filter_by(email="u2@test.com").first()
        db.session.add(PredictionHistory(
            user_id=u2.id, prediction_type="pest",
            inputs={}, result="Tomato___Early_blight"))
        db.session.commit()
    rows = ctx.get("/api/history/", headers=H(ctx, ctx._t2)).get_json()
    assert any(x["type"] == "disease" for x in rows)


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


# ---------- demo identity: read-only policy ----------

@pytest.fixture(scope="module")
def demo_token(ctx):
    """Mint the real demo JWT via GET / (creates demo@agrosaas.local)."""
    r = ctx.get("/")
    assert r.status_code == 200
    m = re.search(r'const TOKEN = "([^"]+)"', r.get_data(as_text=True))
    assert m, "dashboard did not embed a demo token"
    return m.group(1)


def _demo_h(tok):
    return {"Authorization": f"Bearer {tok}"}


def test_demo_token_carries_signed_claim(ctx, demo_token):
    payload = json.loads(base64.urlsafe_b64decode(
        demo_token.split(".")[1] + "=="))
    assert payload.get("demo") is True


def test_demo_reads_allowed(ctx, demo_token):
    h = _demo_h(demo_token)
    for path in ("/api/auth/me", "/api/ml/models", "/api/farms/",
                 "/api/sensors/", "/api/history/"):
        assert ctx.get(path, headers=h).status_code == 200, path


def test_demo_cannot_login(ctx):
    # The demo password hash is random/unknowable — the account cannot be
    # authenticated through the normal login path.
    r = ctx.post("/api/auth/login", json={
        "email": "demo@agrosaas.local", "password": "anything123"})
    assert r.status_code == 401


@pytest.mark.parametrize("method,path,payload", [
    ("post",   "/api/farms/",                  {"name": "DemoFarm"}),
    ("patch",  "/api/farms/{f1}",              {"name": "Renamed"}),
    ("delete", "/api/farms/{f1}",              None),
    ("post",   "/api/farms/{f1}/crops",        {"crop_name": "Wheat"}),
    ("patch",  "/api/farms/{f1}/crops/{cid}",  {"status": "x"}),
    ("delete", "/api/farms/{f1}/crops/{cid}",  None),
    ("post",   "/api/sensors/",                {"farm_id": "{f1}"}),
    ("patch",  "/api/sensors/{sid}",           {"status": "inactive"}),
    ("delete", "/api/sensors/{sid}",           None),
    ("post",   "/api/sensors/data",            {"farm_id": "{f1}", "temperature": 25}),
    ("post",   "/api/auth/change-password",    {"current_password": "x",
                                              "new_password": "newpassword1"}),
])
def test_demo_writes_rejected(ctx, demo_token, method, path, payload):
    path = path.format(f1=ctx._ids["f1"], cid=uuid.uuid4(), sid=uuid.uuid4())
    if payload:
        payload = {k: (ctx._ids["f1"] if v == "{f1}" else v)
                   for k, v in payload.items()}
    fn = getattr(ctx, method)
    r = (fn(path, headers=_demo_h(demo_token), json=payload) if payload is not None
         else fn(path, headers=_demo_h(demo_token)))
    assert r.status_code == 403, (method, path, r.status_code, r.get_json())
    assert r.get_json()["error"] == "demo account is read-only"


def _history_count(app):
    with app.app_context():
        return PredictionHistory.query.count()


def test_demo_yield_predict_allowed_no_history(ctx, demo_token):
    """Demo may run yield inference; it must persist zero records."""
    h = _demo_h(demo_token)
    opts = ctx.get("/api/ml/crop-yield/options", headers=h).get_json()["supported"]
    before = _history_count(ctx._app)
    r = ctx.post("/api/ml/crop-yield/predict", headers=h, json={
        "crop": opts["crops"][0], "state": opts["states"][0],
        "season": opts["seasons"][0], "crop_year": 2024})
    assert r.status_code == 200
    d = r.get_json()
    assert isinstance(d["predicted_yield"], float)
    assert d["model_name"] and d["prediction_mode"] == "pre_season_forecast"
    assert _history_count(ctx._app) == before


def test_demo_predict_still_validates(ctx, demo_token):
    """Allowing demo inference must not bypass input validation."""
    r = ctx.post("/api/ml/crop-yield/predict", headers=_demo_h(demo_token),
                 json={"crop": "NotARealCrop", "state": "Nowhere",
                       "season": "BadSeason", "crop_year": 2024})
    assert r.status_code == 400
    assert "validation failed" in r.get_json()["error"]


def test_demo_disease_predict_allowed_no_history(ctx, demo_token):
    img = (REPO / "dataset" / "plantvillage dataset" / "color" /
           "Tomato___Late_blight" /
           "5f21282c-e2ef-4c4a-ace1-b5701fe7effc___GHLB2 Leaf 8999.JPG")
    if not img.exists():
        pytest.skip("dataset image not present")
    before = _history_count(ctx._app)
    r = ctx.post("/api/ml/plant-disease/predict",
                 headers=_demo_h(demo_token),
                 data={"image": (img.open("rb"), "leaf.jpg")},
                 content_type="multipart/form-data")
    assert r.status_code == 200
    d = r.get_json()
    assert d["predicted_class"] == "Tomato___Late_blight"
    assert d["model_version"] == "v1"
    assert _history_count(ctx._app) == before


def test_demo_email_registration_reserved(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._register_hits.clear()  # isolate from other tests' throttle state
    r = ctx.post("/api/auth/register", json={
        "email": "demo@agrosaas.local", "password": "whatever123",
        "full_name": "Squatter"})
    assert r.status_code == 403
    assert "reserved" in r.get_json()["error"]


def test_registration_cannot_self_assign_role(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._register_hits.clear()
    email = f"role{uuid.uuid4().hex[:8]}@test.com"
    r = ctx.post("/api/auth/register", json={
        "email": email, "password": "secret123", "role": "admin"})
    # role is excluded from the schema — strict marshmallow rejects the
    # unknown field outright, so no account is created at all
    assert r.status_code == 400
    with ctx._app.app_context():
        assert User.query.filter_by(email=email).first() is None


def test_demo_identity_fails_closed_on_marker_collision(ctx, demo_token):
    """An account on the reserved email WITHOUT the demo role marker must
    never receive a demo JWT (pre-existing/squatting account)."""
    from app.api.home import _demo_access_token
    from app.models import DEMO_EMAIL, DEMO_ROLE
    with ctx._app.app_context():
        u = User.query.filter_by(email=DEMO_EMAIL).first()
        assert u is not None and u.role == DEMO_ROLE  # fixture created it
        u.role = "farmer"
        db.session.commit()
        try:
            assert _demo_access_token() is None
            # and the public route embeds no token either
            page = ctx.get("/")
            assert b'const TOKEN = null' in page.data
        finally:
            u.role = DEMO_ROLE
            db.session.commit()
        assert _demo_access_token() is not None


def test_demo_cannot_touch_other_users_data(ctx, demo_token):
    # IDOR/ownership intact: u1's farm is invisible to the demo identity.
    r = ctx.get(f"/api/farms/{ctx._ids['f1']}", headers=_demo_h(demo_token))
    assert r.status_code == 404


def test_regular_user_writes_unaffected(ctx):
    # The policy only matches the signed demo claim — normal JWTs keep
    # full write access.
    r = ctx.post("/api/farms/", headers=H(ctx),
                 json={"name": "PolicyCheckFarm"})
    assert r.status_code == 201


def test_http_exception_preserves_status_code(ctx):
    # GET /api/auth/login is POST-only; must return 405, not 500.
    r = ctx.get("/api/auth/login")
    assert r.status_code == 405
    assert "error" in r.get_json()


def test_login_missing_or_nonstring_password_returns_401(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._login_hits.clear()
    r1 = ctx.post("/api/auth/login", json={"email": "u1@test.local"})
    assert r1.status_code == 401
    r2 = ctx.post("/api/auth/login", json={"email": "u1@test.local", "password": 12345})
    assert r2.status_code == 401


def test_delete_farm_detaches_weather_snapshots(ctx):
    from app.models import WeatherSnapshot
    r = ctx.post("/api/farms/", headers=H(ctx), json={"name": "SnapshotFarm"})
    assert r.status_code == 201
    fid = r.get_json()["id"]
    import uuid
    with ctx._app.app_context():
        snap = WeatherSnapshot(
            farm_id=uuid.UUID(fid),
            user_id=uuid.UUID(ctx._ids["u1"]),
            location="Bengaluru",
            payload={"available": True},
        )
        db.session.add(snap)
        db.session.commit()
        snap_id = snap.id
    dr = ctx.delete(f"/api/farms/{fid}", headers=H(ctx))
    assert dr.status_code == 200
    with ctx._app.app_context():
        after = db.session.get(WeatherSnapshot, snap_id)
        assert after is not None and after.farm_id is None


def test_sensor_reading_ts_normalized_to_utc(ctx):
    from datetime import datetime, timezone
    from app.models import SensorData
    # Use a recent timestamp with explicit +05:30 offset
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    ts_str = now_utc.isoformat().replace("+00:00", "+00:00")
    from datetime import timedelta
    ist = timezone(timedelta(hours=5, minutes=30))
    ts_ist = now_utc.astimezone(ist).isoformat()
    r = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f1"],
        "temperature": 25.0,
        "reading_ts": ts_ist,
    })
    assert r.status_code == 201
    rid = r.get_json()["id"]
    with ctx._app.app_context():
        row = db.session.get(SensorData, rid)
        assert row is not None
        assert row.reading_ts == now_utc.replace(tzinfo=None)
