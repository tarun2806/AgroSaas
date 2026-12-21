"""Sensor registry & data ingestion API.

- Registry: register/list/get/update/delete sensors, ownership via farm->user.
- Ingestion: POST /data (JWT, farm ownership, optional registered sensor).
- Reads: /data/latest, /<id>/history.
Sensor tokens are shown ONCE at registration; only pbkdf2 hashes are stored.
"""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from ..models import db, Farm, Sensor, SensorData
from ..schemas import SensorDataSchema
from ..utils.ratelimit import SlidingWindowLimiter
from marshmallow import ValidationError
import secrets
import uuid
from datetime import datetime, timezone

sensors_bp = Blueprint('sensors', __name__)
sensor_schema = SensorDataSchema()

# per-user limits: registration 10/min, ingestion 120/min
_register_limiter = SlidingWindowLimiter(10, 60)
_ingest_limiter = SlidingWindowLimiter(120, 60)

# plausible physical ranges — reject garbage, not borderline agronomy
# units (fixed contract): temperature/soil_temperature °C, humidity/
# soil_moisture %, ph unitless, light_intensity lux
RANGES = {
    "temperature": (-50.0, 80.0),
    "soil_temperature": (-50.0, 80.0),
    "humidity": (0.0, 100.0),
    "soil_moisture": (0.0, 100.0),
    "ph_level": (0.0, 14.0),
    "light_intensity": (0.0, 200000.0),
}
READING_FIELDS = list(RANGES)


def _uid():
    try:
        return uuid.UUID(str(get_jwt_identity()))
    except (ValueError, TypeError):
        return None


def _owned_farm(farm_id):
    try:
        farm = db.session.get(Farm, uuid.UUID(str(farm_id)))
    except (ValueError, TypeError, AttributeError):
        return None
    if farm is None or str(farm.user_id) != str(_uid()):
        return None
    return farm


def _owned_sensor(sensor_id):
    try:
        s = db.session.get(Sensor, uuid.UUID(str(sensor_id)))
    except (ValueError, TypeError, AttributeError):
        return None
    if s is None or str(s.farm.user_id) != str(_uid()):
        return None
    return s


def _sensor_dict(s, with_token=False, token=None):
    d = {
        "id": str(s.id),
        "farm_id": str(s.farm_id),
        "device_id": s.device_id,
        "name": s.name,
        "status": s.status,
        "last_seen_at": s.last_seen_at.isoformat() if s.last_seen_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }
    if with_token:
        d["token"] = token
        d["token_note"] = "Shown once — store it securely; it cannot be retrieved again."
    return d


def _reading_dict(r):
    return {
        "id": r.id,
        "sensor_id": str(r.sensor_id) if r.sensor_id else None,
        "source": r.source,
        "validation_status": r.validation_status,
        "message_id": r.message_id,
        "reading_ts": r.reading_ts.isoformat() if r.reading_ts else None,
        "timestamp": r.timestamp.isoformat() if r.timestamp else None,
        **{f: getattr(r, f) for f in READING_FIELDS},
    }


# ---------------- registry ----------------

@sensors_bp.route('/', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_sensors():
    uid = _uid()
    rows = (Sensor.query.join(Farm, Sensor.farm_id == Farm.id)
            .filter(Farm.user_id == uid).all())
    return jsonify([_sensor_dict(s) for s in rows]), 200


@sensors_bp.route('/', methods=['POST'], strict_slashes=False)
@jwt_required()
def register_sensor():
    uid = _uid()
    if not _register_limiter.allow(f"sensor-reg:{uid}"):
        return jsonify({"error": "rate limit exceeded"}), 429
    data = request.get_json(silent=True) or {}
    farm = _owned_farm(data.get('farm_id'))
    if farm is None:
        return jsonify({"error": "farm not found or access denied"}), 404

    device_id = str(data.get('device_id', '')).strip() or \
        "dev-" + secrets.token_hex(6)
    if not (1 <= len(device_id) <= 64):
        return jsonify({"error": "device_id must be 1-64 chars"}), 400
    if Sensor.query.filter_by(device_id=device_id).first():
        return jsonify({"error": "device_id already registered"}), 409

    token = secrets.token_urlsafe(24)
    sensor = Sensor(
        farm_id=farm.id,
        device_id=device_id,
        name=str(data.get('name', ''))[:100] or None,
        token_hash=generate_password_hash(token, method="pbkdf2:sha256"),
        status='active',
        metadata_=data.get('metadata') if isinstance(data.get('metadata'), dict) else None,
    )
    db.session.add(sensor)
    db.session.commit()
    return jsonify(_sensor_dict(sensor, with_token=True, token=token)), 201


@sensors_bp.route('/<sensor_id>', methods=['GET'])
@jwt_required()
def get_sensor(sensor_id):
    s = _owned_sensor(sensor_id)
    if s is None:
        return jsonify({"error": "sensor not found"}), 404
    return jsonify(_sensor_dict(s)), 200


@sensors_bp.route('/<sensor_id>', methods=['PATCH'])
@jwt_required()
def update_sensor(sensor_id):
    s = _owned_sensor(sensor_id)
    if s is None:
        return jsonify({"error": "sensor not found"}), 404
    data = request.get_json(silent=True) or {}
    if 'name' in data:
        s.name = str(data['name'])[:100] or None
    if 'status' in data:
        if data['status'] not in ('active', 'inactive'):
            return jsonify({"error": "status must be active|inactive"}), 400
        s.status = data['status']
    if isinstance(data.get('metadata'), dict):
        s.metadata_ = data['metadata']
    db.session.commit()
    return jsonify(_sensor_dict(s)), 200


@sensors_bp.route('/<sensor_id>', methods=['DELETE'])
@jwt_required()
def delete_sensor(sensor_id):
    s = _owned_sensor(sensor_id)
    if s is None:
        return jsonify({"error": "sensor not found"}), 404
    SensorData.query.filter_by(sensor_id=s.id).delete()
    db.session.delete(s)
    db.session.commit()
    return jsonify({"message": "sensor deleted"}), 200


@sensors_bp.route('/<sensor_id>/history', methods=['GET'])
@jwt_required()
def sensor_history(sensor_id):
    s = _owned_sensor(sensor_id)
    if s is None:
        return jsonify({"error": "sensor not found"}), 404
    try:
        limit = min(max(int(request.args.get('limit', 50)), 1), 500)
    except ValueError:
        limit = 50
    rows = (SensorData.query.filter_by(sensor_id=s.id)
            .order_by(SensorData.timestamp.desc()).limit(limit).all())
    return jsonify([_reading_dict(r) for r in rows]), 200


# ---------------- ingestion ----------------

@sensors_bp.route('/data', methods=['POST'])
@jwt_required()
def record_data():
    uid = _uid()
    if not _ingest_limiter.allow(f"sensor-ingest:{uid}"):
        return jsonify({"error": "rate limit exceeded"}), 429
    try:
        data = request.get_json(silent=True) or {}
        validated_data = sensor_schema.load(data)

        farm = _owned_farm(validated_data.farm_id)
        if farm is None:
            return jsonify({"error": "farm not found or access denied"}), 404

        # optional registered-sensor linkage: must belong to same farm & be active
        sensor = None
        if data.get('sensor_id'):
            sensor = _owned_sensor(data['sensor_id'])
            if sensor is None or sensor.farm_id != farm.id:
                return jsonify({"error": "sensor not found for this farm"}), 404
            if sensor.status != 'active':
                return jsonify({"error": "sensor is inactive"}), 409

        readings = {}
        for field, (lo, hi) in RANGES.items():
            v = data.get(field)
            if v is None:
                continue
            try:
                v = float(v)
            except (TypeError, ValueError):
                return jsonify({"error": f"{field} must be a number"}), 400
            if not (lo <= v <= hi):
                return jsonify({"error": f"{field} out of range [{lo}, {hi}]"}), 400
            readings[field] = v

        if not readings:
            return jsonify({"error": "at least one measurement is required"}), 400

        # dedupe is scoped per sensor -> message_id only meaningful with one
        message_id = str(data.get('message_id', ''))[:64] or None
        if message_id and sensor is None:
            return jsonify({"error": "message_id requires a registered sensor_id"}), 400
        if message_id and SensorData.query.filter_by(
                sensor_id=sensor.id, message_id=message_id).first():
            return jsonify({"status": "duplicate", "message": "message_id already recorded"}), 200

        reading_ts = None
        if data.get('reading_ts'):
            try:
                reading_ts = datetime.fromisoformat(
                    str(data['reading_ts']).replace('Z', '+00:00'))
                if reading_ts.tzinfo is not None:
                    reading_ts = reading_ts.astimezone(timezone.utc).replace(tzinfo=None)
                if abs((datetime.utcnow() - reading_ts).days) > 30:
                    return jsonify({"error": "reading_ts implausible (>30 days off)"}), 400
            except ValueError:
                return jsonify({"error": "reading_ts must be ISO-8601"}), 400

        new_reading = SensorData(
            farm_id=farm.id,
            sensor_id=sensor.id if sensor else None,
            source='api',
            validation_status='valid',
            message_id=message_id,
            reading_ts=reading_ts,
            **readings,
        )
        db.session.add(new_reading)
        if sensor:
            sensor.last_seen_at = datetime.utcnow()
        db.session.commit()
        return jsonify({"message": "Sensor data recorded", "id": new_reading.id}), 201
    except ValidationError as err:
        return jsonify(err.messages), 400
    except Exception:
        db.session.rollback()
        return jsonify({"error": "failed to record sensor data"}), 500


@sensors_bp.route('/data/latest', methods=['GET'])
@jwt_required()
def latest_readings():
    """Latest reading per sensor for an owned farm."""
    farm = _owned_farm(request.args.get('farm_id'))
    if farm is None:
        return jsonify({"error": "farm not found or access denied"}), 404
    sensors = Sensor.query.filter_by(farm_id=farm.id).all()
    out = []
    for s in sensors:
        r = (SensorData.query.filter_by(sensor_id=s.id)
             .order_by(SensorData.timestamp.desc()).first())
        out.append({
            "sensor": _sensor_dict(s),
            "latest": _reading_dict(r) if r else None,
            "online": bool(s.last_seen_at and
                           (datetime.utcnow() - s.last_seen_at).total_seconds() < 900),
        })
    return jsonify(out), 200
