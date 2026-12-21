"""Focused backend regression tests for the streamlined AI/ML AgroSaaS app.

Covers:
- Auth (register, login, me, change-password, logout, invalid/non-string password)
- Demo identity isolation & read-only guard (ML inference allowed, writes blocked)
- Health / readiness / security headers / CORS / HTTPException status preservation
- Removed feature routes return 404 (weather, recommendations, farms, sensors, history)
- Dashboard navigation contains only the 4 approved sections
"""
from __future__ import annotations

import io
import os
import sys
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/agro_test_backend.sqlite")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-tests-only-32b")

from app import create_app  # noqa: E402
from app.models import DEMO_EMAIL, DEMO_ROLE, User, db  # noqa: E402
from flask_jwt_extended import create_access_token  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402


@pytest.fixture(scope="module")
def ctx():
    app = create_app()
    with app.app_context():
        db.drop_all()
        db.create_all()
        u1 = User(email="u1@test.local",
                  password_hash=generate_password_hash("password123", method="pbkdf2:sha256"),
                  full_name="User One")
        db.session.add(u1)
        db.session.commit()
        uid = str(u1.id)
        t1 = create_access_token(identity=uid)
    c = app.test_client()
    c._app = app  # type: ignore[attr-defined]
    c._t1 = t1  # type: ignore[attr-defined]
    c._ids = {"u1": uid}  # type: ignore[attr-defined]
    return c


def H(c):
    return {"Authorization": f"Bearer {c._t1}"}


@pytest.fixture
def demo_token(ctx):
    from app.api.home import _demo_access_token
    with ctx._app.app_context():
        return _demo_access_token()


def _demo_h(tok):
    return {"Authorization": f"Bearer {tok}"}


# ---------- auth ----------

def test_register_and_login(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._register_hits.clear()
    _auth_mod._login_hits.clear()
    email = f"new-{uuid.uuid4().hex[:6]}@test.local"
    r = ctx.post("/api/auth/register", json={
        "email": email, "password": "strongpassword", "full_name": "New User"
    })
    assert r.status_code == 201
    lr = ctx.post("/api/auth/login", json={"email": email, "password": "strongpassword"})
    assert lr.status_code == 200
    assert "access_token" in lr.get_json()


def test_me(ctx):
    r = ctx.get("/api/auth/me", headers=H(ctx))
    assert r.status_code == 200
    assert r.get_json()["email"] == "u1@test.local"


def test_change_password(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._login_hits.clear()
    r = ctx.post("/api/auth/change-password", headers=H(ctx), json={
        "current_password": "password123", "new_password": "newpassword456"
    })
    assert r.status_code == 200
    # Restore original password for other tests
    r2 = ctx.post("/api/auth/change-password", headers=H(ctx), json={
        "current_password": "newpassword456", "new_password": "password123"
    })
    assert r2.status_code == 200


def test_logout_and_dashboard(ctx):
    assert ctx.post("/api/auth/logout").status_code == 200
    page = ctx.get("/")
    assert page.status_code == 200
    html = page.data.decode("utf-8")
    assert "AgroSaaS" in html
    for section_id in ("view-overview", "view-yield", "view-disease", "view-models"):
        assert section_id in html
    for removed_id in ("view-weather", "view-recs", "view-field", "view-history"):
        assert removed_id not in html


def test_removed_feature_routes_return_404(ctx):
    for path in (
        "/api/weather/current?location=Bengaluru",
        "/api/weather/forecast?location=Bengaluru",
        "/api/recommendations/",
        "/api/farms/",
        "/api/sensors/",
        "/api/history/",
    ):
        assert ctx.get(path, headers=H(ctx)).status_code == 404, path


def test_ready_and_health_endpoints(ctx):
    hr = ctx.get("/health")
    assert hr.status_code == 200
    hd = hr.get_json()
    assert hd["status"] == "ok" and hd["db"] == "connected"
    assert "cache" not in hd
    rr = ctx.get("/ready")
    assert rr.status_code == 200
    assert rr.get_json()["ready"] is True


def test_security_headers_present(ctx):
    r = ctx.get("/health")
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"
    assert "Referrer-Policy" in r.headers


def test_cors_restricted(ctx):
    r = ctx.get("/health", headers={"Origin": "https://evil.example.com"})
    assert r.headers.get("Access-Control-Allow-Origin") != "https://evil.example.com"


def test_http_exception_preserves_status_code(ctx):
    r = ctx.get("/api/auth/login")
    assert r.status_code == 405
    assert "error" in r.get_json()


def test_login_missing_or_nonstring_password_returns_401(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._login_hits.clear()
    assert ctx.post("/api/auth/login", json={"email": "u1@test.local"}).status_code == 401
    assert ctx.post("/api/auth/login", json={"email": "u1@test.local", "password": 12345}).status_code == 401


# ---------- demo identity isolation ----------

def test_demo_token_carries_signed_claim(ctx, demo_token):
    from flask_jwt_extended import decode_token
    with ctx._app.app_context():
        claims = decode_token(demo_token)
    assert claims.get("demo") is True


def test_demo_reads_allowed(ctx, demo_token):
    assert ctx.get("/api/auth/me", headers=_demo_h(demo_token)).status_code == 200
    assert ctx.get("/api/ml/models", headers=_demo_h(demo_token)).status_code == 200
    assert ctx.get("/api/ml/crop-yield/options", headers=_demo_h(demo_token)).status_code == 200


def test_demo_cannot_login(ctx, demo_token):
    r = ctx.post("/api/auth/login", json={"email": DEMO_EMAIL, "password": "anything"})
    assert r.status_code == 401


def test_demo_writes_rejected(ctx, demo_token):
    r = ctx.post("/api/auth/change-password", headers=_demo_h(demo_token),
                 json={"current_password": "x", "new_password": "newpassword123"})
    assert r.status_code == 403


def test_demo_yield_predict_allowed(ctx, demo_token):
    r = ctx.post("/api/ml/crop-yield/predict", headers=_demo_h(demo_token), json={
        "crop": "Rice", "state": "Karnataka", "season": "Kharif", "crop_year": 2024
    })
    assert r.status_code == 200
    assert "predicted_yield" in r.get_json()


def test_demo_email_registration_reserved(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._register_hits.clear()
    r = ctx.post("/api/auth/register", json={
        "email": DEMO_EMAIL, "password": "strongpassword", "full_name": "Squatter"
    })
    assert r.status_code == 403


def test_registration_cannot_self_assign_role(ctx):
    from app.api import auth as _auth_mod
    _auth_mod._register_hits.clear()
    email = f"role-{uuid.uuid4().hex[:6]}@test.local"
    r = ctx.post("/api/auth/register", json={
        "email": email, "password": "strongpassword", "role": "admin"
    })
    assert r.status_code == 400
    with ctx._app.app_context():
        assert User.query.filter_by(email=email).first() is None


def test_demo_identity_fails_closed_on_marker_collision(ctx, demo_token):
    from app.api.home import _demo_access_token
    with ctx._app.app_context():
        u = User.query.filter_by(email=DEMO_EMAIL).first()
        assert u is not None and u.role == DEMO_ROLE
        u.role = "farmer"
        db.session.commit()
        try:
            assert _demo_access_token() is None
            page = ctx.get("/")
            assert b"const TOKEN = null" in page.data
        finally:
            u.role = DEMO_ROLE
            db.session.commit()
        assert _demo_access_token() is not None
