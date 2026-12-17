"""Weather, sensor registry & MQTT ingestion tests."""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/agro_test_iot.sqlite")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-tests-only-32b")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-tests-only-32b")

from app import create_app  # noqa: E402
from app.models import db, User, Farm, Sensor, SensorData  # noqa: E402
from flask_jwt_extended import create_access_token  # noqa: E402


@pytest.fixture(scope="module")
def ctx():
    app = create_app()
    with app.app_context():
        db.create_all()
        u = User.query.filter_by(email="iot@test.com").first()
        if u is None:
            u = User(email="iot@test.com", password_hash="x", full_name="IoT")
            db.session.add(u); db.session.commit()
        f = Farm.query.filter_by(name="IoTFarm").first()
        if f is None:
            f = Farm(user_id=u.id, name="IoTFarm", location="Bengaluru")
            db.session.add(f); db.session.commit()
        ids = {"u": str(u.id), "f": str(f.id)}
    c = app.test_client()
    c._app = app
    c._ids = ids
    with app.app_context():
        c._t = create_access_token(identity=ids["u"])
    return c


def H(ctx, tok=None):
    return {"Authorization": f"Bearer {tok or ctx._t}"}


# ---------------- weather ----------------

def _fake_current(**over):
    return {
        "name": "Bengaluru", "sys": {"country": "IN"},
        "main": {"temp": 27.5, "feels_like": 30.1, "humidity": 62,
                 "pressure": 1012},
        "wind": {"speed": 3.1, "deg": 140},
        "weather": [{"description": "scattered clouds", "icon": "03d"}],
        "rain": {}, **over}


def _fake_forecast():
    return {"city": {"name": "Bengaluru"}, "list": [
        {"dt": 1735689600, "main": {"temp": 26, "temp_min": 22, "temp_max": 30,
                                   "humidity": 60},
         "rain": {"3h": 1.2}, "weather": [{"description": "clear sky"}]},
        {"dt": 1735693200, "main": {"temp": 28, "temp_min": 23, "temp_max": 31,
                                   "humidity": 55},
         "rain": {}, "weather": [{"description": "clear sky"}]},
        {"dt": 1735776000, "main": {"temp": 25, "temp_min": 21, "temp_max": 29,
                                   "humidity": 70},
         "rain": {"3h": 4.0}, "weather": [{"description": "rain"}]},
    ]}


def test_weather_current_success(ctx, monkeypatch):
    from app.utils import weather as w
    monkeypatch.setattr(w.weather_service, "api_key", "testkey")
    monkeypatch.setattr(w.weather_service, "_request",
                        lambda url, params: _fake_current())
    w.weather_service._mem_cache.clear()
    r = ctx.get("/api/weather/current?location=Bengaluru", headers=H(ctx))
    assert r.status_code == 200
    d = r.get_json()
    assert d["available"] is True and d["kind"] == "observation"
    assert d["temperature_c"] == 27.5 and d["humidity_pct"] == 62
    assert "fetched_at" in d


def test_weather_forecast_success(ctx, monkeypatch):
    from app.utils import weather as w
    monkeypatch.setattr(w.weather_service, "api_key", "testkey")
    monkeypatch.setattr(w.weather_service, "_request",
                        lambda url, params: _fake_forecast())
    w.weather_service._mem_cache.clear()
    r = ctx.get("/api/weather/forecast?location=Bengaluru", headers=H(ctx))
    assert r.status_code == 200
    d = r.get_json()
    assert d["kind"] == "forecast" and len(d["days"]) == 2
    day1 = d["days"][0]
    assert day1["temp_min_c"] == 22 and day1["temp_max_c"] == 31
    assert day1["rainfall_mm"] == pytest.approx(1.2)


def test_weather_unavailable_no_fabrication(ctx, monkeypatch):
    from app.utils import weather as w
    monkeypatch.setattr(w.weather_service, "api_key", "testkey")

    def boom(url, params):
        raise w.WeatherUnavailable("provider down")
    monkeypatch.setattr(w.weather_service, "_request", boom)
    w.weather_service._mem_cache.clear()
    r = ctx.get("/api/weather/current?location=Nowhere", headers=H(ctx))
    assert r.status_code == 503
    d = r.get_json()
    assert d["available"] is False and "temperature_c" not in d


def test_weather_requires_auth_and_location(ctx):
    assert ctx.get("/api/weather/current?location=X").status_code == 401
    assert ctx.get("/api/weather/current", headers=H(ctx)).status_code == 400


# ---------------- sensor registry ----------------

@pytest.fixture(scope="module")
def sensor(ctx):
    r = ctx.post("/api/sensors/", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "name": "SoilProbe-1"})
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def test_sensor_register_returns_token_once(ctx, sensor):
    assert sensor["token"]
    assert sensor["device_id"].startswith("dev-")
    # second registration with same device_id -> 409
    r = ctx.post("/api/sensors/", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "device_id": sensor["device_id"]})
    assert r.status_code == 409


def test_sensor_registry_crud(ctx, sensor):
    sid = sensor["id"]
    assert ctx.get(f"/api/sensors/{sid}", headers=H(ctx)).status_code == 200
    r = ctx.patch(f"/api/sensors/{sid}", headers=H(ctx),
                  json={"status": "inactive"})
    assert r.status_code == 200 and r.get_json()["status"] == "inactive"
    ctx.patch(f"/api/sensors/{sid}", headers=H(ctx), json={"status": "active"})
    lst = ctx.get("/api/sensors/", headers=H(ctx)).get_json()
    assert any(s["id"] == sid for s in lst)


def test_sensor_idor(ctx, sensor):
    with ctx._app.app_context():
        other = create_access_token(identity=str(uuid.uuid4()))
    H2 = {"Authorization": f"Bearer {other}"}
    assert ctx.get(f"/api/sensors/{sensor['id']}", headers=H2).status_code == 404
    assert ctx.delete(f"/api/sensors/{sensor['id']}", headers=H2).status_code == 404


def test_sensor_register_bad_farm(ctx):
    r = ctx.post("/api/sensors/", headers=H(ctx),
                 json={"farm_id": str(uuid.uuid4())})
    assert r.status_code == 404


# ---------------- sensor data ----------------

def test_sensor_data_with_linkage(ctx, sensor):
    r = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "sensor_id": sensor["id"],
        "soil_moisture": 42.5, "ph_level": 6.9,
        "message_id": "api-msg-1"})
    assert r.status_code == 201
    # duplicate message_id -> 200 duplicate
    r2 = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "sensor_id": sensor["id"],
        "soil_moisture": 99, "message_id": "api-msg-1"})
    assert r2.status_code == 200 and r2.get_json()["status"] == "duplicate"


def test_sensor_data_inactive_rejected(ctx, sensor):
    ctx.patch(f"/api/sensors/{sensor['id']}", headers=H(ctx),
              json={"status": "inactive"})
    r = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "sensor_id": sensor["id"],
        "soil_moisture": 10})
    assert r.status_code == 409
    ctx.patch(f"/api/sensors/{sensor['id']}", headers=H(ctx),
              json={"status": "active"})


def test_sensor_history_and_latest(ctx, sensor):
    h = ctx.get(f"/api/sensors/{sensor['id']}/history", headers=H(ctx))
    assert h.status_code == 200 and len(h.get_json()) >= 1
    latest = ctx.get(f"/api/sensors/data/latest?farm_id={ctx._ids['f']}",
                     headers=H(ctx))
    assert latest.status_code == 200
    entries = {e["sensor"]["id"]: e for e in latest.get_json()}
    entry = entries[sensor["id"]]
    assert entry["latest"]["soil_moisture"] == 42.5


# ---------------- MQTT ingestion ----------------

def _mqtt(ctx, sensor, payload, topic=None, token=None):
    from app.services import mqtt_service
    body = dict(payload)
    body["token"] = token if token is not None else sensor["token"]
    with ctx._app.app_context():
        return mqtt_service.handle_message(
            json.dumps(body).encode(),
            topic or f"agro/sensors/{sensor['device_id']}")


def test_mqtt_valid_reading(ctx, sensor):
    r = _mqtt(ctx, sensor, {"message_id": "mqtt-1", "soil_moisture": 33,
                            "temperature": 29.0, "humidity": 61})
    assert r["status"] == "stored"
    with ctx._app.app_context():
        s = Sensor.query.filter_by(device_id=sensor["device_id"]).first()
        assert s.last_seen_at is not None
        row = SensorData.query.filter_by(message_id="mqtt-1").first()
        assert row is not None and row.source == "mqtt"
        assert str(row.farm_id).replace('-', '') == ctx._ids["f"].replace('-', '')


def test_mqtt_duplicate(ctx, sensor):
    r = _mqtt(ctx, sensor, {"message_id": "mqtt-1", "soil_moisture": 10})
    assert r["status"] == "duplicate"


def test_mqtt_bad_token(ctx, sensor):
    r = _mqtt(ctx, sensor, {"soil_moisture": 30}, token="wrong-token")
    assert r["status"] == "rejected" and r["reason"] == "bad token"


def test_mqtt_unknown_device(ctx, sensor):
    r = _mqtt(ctx, sensor, {"soil_moisture": 30},
              topic="agro/sensors/dev-nonexistent")
    assert r["status"] == "rejected"


def test_mqtt_bad_topic(ctx, sensor):
    r = _mqtt(ctx, sensor, {"soil_moisture": 30}, topic="farm/sensors/data")
    assert r["status"] == "rejected" and r["reason"] == "bad topic"


def test_mqtt_invalid_json(ctx, sensor):
    from app.services import mqtt_service
    with ctx._app.app_context():
        r = mqtt_service.handle_message(b"not json{",
                                        f"agro/sensors/{sensor['device_id']}")
    assert r["status"] == "rejected"


def test_mqtt_range_and_timestamp(ctx, sensor):
    assert _mqtt(ctx, sensor, {"humidity": 250})["status"] == "rejected"
    future = (datetime.utcnow() + timedelta(days=2)).isoformat()
    assert _mqtt(ctx, sensor, {"soil_moisture": 30, "timestamp": future}
                 )["reason"] == "timestamp is in the future"


def test_message_id_requires_sensor(ctx):
    r = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "soil_moisture": 20,
        "message_id": "orphan-msg"})
    assert r.status_code == 400


def test_dedupe_scoped_per_sensor(ctx, sensor):
    """Same message_id from DIFFERENT sensors must both be accepted."""
    r = ctx.post("/api/sensors/", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "name": "SoilProbe-2"})
    assert r.status_code == 201
    s2 = r.get_json()
    for sid, expect in ((sensor["id"], 201), (s2["id"], 201)):
        rr = ctx.post("/api/sensors/data", headers=H(ctx), json={
            "farm_id": ctx._ids["f"], "sensor_id": sid,
            "soil_moisture": 44, "message_id": "shared-msg-1"})
        assert rr.status_code == expect, (sid, rr.get_json())
    # same sensor + same message_id -> duplicate
    rr = ctx.post("/api/sensors/data", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "sensor_id": sensor["id"],
        "soil_moisture": 45, "message_id": "shared-msg-1"})
    assert rr.status_code == 200 and rr.get_json()["status"] == "duplicate"


def test_mqtt_dedupe_per_sensor(ctx, sensor):
    """MQTT: same message_id on a second device is a new reading."""
    r = ctx.post("/api/sensors/", headers=H(ctx), json={
        "farm_id": ctx._ids["f"], "name": "Probe-3"})
    s3 = r.get_json()
    r1 = _mqtt(ctx, sensor, {"message_id": "dev-shared", "soil_moisture": 31})
    r2 = _mqtt(ctx, s3, {"message_id": "dev-shared", "soil_moisture": 32})
    assert r1["status"] == "stored" and r2["status"] == "stored"
    r3 = _mqtt(ctx, sensor, {"message_id": "dev-shared", "soil_moisture": 33})
    assert r3["status"] == "duplicate"


def test_mqtt_inactive_sensor(ctx, sensor):
    ctx.patch(f"/api/sensors/{sensor['id']}", headers=H(ctx),
              json={"status": "inactive"})
    r = _mqtt(ctx, sensor, {"soil_moisture": 30})
    assert r["status"] == "rejected" and r["reason"] == "sensor inactive"
    ctx.patch(f"/api/sensors/{sensor['id']}", headers=H(ctx),
              json={"status": "active"})


def test_weather_current_by_coordinates(ctx, monkeypatch):
    """Farm lat/lon should query the provider with coordinates, not a name."""
    from app.utils import weather as w
    monkeypatch.setattr(w.weather_service, "api_key", "testkey")
    seen = {}
    def fake(url, params):
        seen.update(params)
        return _fake_current()
    monkeypatch.setattr(w.weather_service, "_request", fake)
    w.weather_service._mem_cache.clear()
    r = ctx.get("/api/weather/current?lat=12.97&lon=77.59", headers=H(ctx))
    assert r.status_code == 200
    assert abs(seen["lat"] - 12.97) < 1e-6 and abs(seen["lon"] - 77.59) < 1e-6
    assert "q" not in seen
    # invalid coords rejected
    assert ctx.get("/api/weather/current?lat=999&lon=0",
                   headers=H(ctx)).status_code == 400


def test_mqtt_not_started_on_import(monkeypatch):
    """Importing run.py must NOT start the MQTT listener unless opted in."""
    import importlib, sys
    calls = []
    import app.services.mqtt_service as ms
    monkeypatch.setattr(ms, "start_mqtt_listener",
                        lambda app: calls.append(app))
    monkeypatch.delenv("MQTT_ENABLED", raising=False)
    sys.modules.pop("run", None)
    importlib.import_module("run")
    assert calls == []
    # explicit opt-in starts it
    monkeypatch.setenv("MQTT_ENABLED", "1")
    sys.modules.pop("run", None)
    importlib.import_module("run")
    assert len(calls) == 1


# ---------------- recommendations ----------------

def test_recommendations_requires_farm(ctx):
    r = ctx.get("/api/recommendations/", headers=H(ctx))
    # ctx farm exists -> 200 with source-tagged items
    assert r.status_code == 200
    d = r.get_json()
    assert "recommendations" in d and len(d["recommendations"]) >= 1
    for rec in d["recommendations"]:
        assert rec["source"] in ("sensor_data", "weather_data",
                                 "model_output", "general_guidance",
                                 "unavailable")
        assert rec["severity"] in ("high", "medium", "low", "info")


def test_recommendations_scoped_to_user(ctx):
    """Cannot read recommendations for another user's farm."""
    with ctx._app.app_context():
        other = create_access_token(identity=str(uuid.uuid4()))
    r = ctx.get(f"/api/recommendations/?farm_id={ctx._ids['f']}",
                headers={"Authorization": f"Bearer {other}"})
    assert r.status_code == 404
    assert ctx.get("/api/recommendations/").status_code == 401


def test_weather_snapshot_persisted(ctx, monkeypatch):
    """Successful weather fetch with farm_id must persist a snapshot."""
    from app.utils import weather as w
    from app.models import WeatherSnapshot
    monkeypatch.setattr(w.weather_service, "api_key", "testkey")
    monkeypatch.setattr(w.weather_service, "_request",
                        lambda url, params: _fake_current())
    w.weather_service._mem_cache.clear()
    r = ctx.get(f"/api/weather/current?farm_id={ctx._ids['f']}", headers=H(ctx))
    assert r.status_code == 200
    with ctx._app.app_context():
        snap = WeatherSnapshot.query.filter_by(
            farm_id=uuid.UUID(ctx._ids["f"])).first()
        assert snap is not None
        assert snap.payload["temperature_c"] == 27.5
    # foreign farm id rejected
    with ctx._app.app_context():
        other = create_access_token(identity=str(uuid.uuid4()))
    r = ctx.get(f"/api/weather/current?farm_id={ctx._ids['f']}",
                headers={"Authorization": f"Bearer {other}"})
    assert r.status_code == 404
