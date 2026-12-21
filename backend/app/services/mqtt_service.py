"""MQTT sensor ingestion — authenticated per-device.

Topic contract:  agro/sensors/<device_id>
Payload (JSON, <=16 KB):
  {
    "token": "<device token shown once at registration>",
    "message_id": "<unique id, optional — used for dedupe>",
    "timestamp": "<ISO-8601, optional>",
    "temperature": 28.5, "soil_temperature": 24.1, "humidity": 60,
    "soil_moisture": 35, "ph_level": 6.8, "light_intensity": 12000
  }

Security model:
- device_id comes from the TOPIC, farm association comes from the registered
  Sensor row — a client-supplied farm_id is never trusted.
- token verified against the stored pbkdf2 hash; sensor must be 'active'.
- plaintext broker is acceptable ONLY on a trusted local network; for any
  remote deployment terminate MQTT over TLS + broker ACLs (documented).
"""
import paho.mqtt.client as mqtt
import json
import os
import logging
from datetime import datetime, timezone, timedelta
from sqlalchemy.exc import IntegrityError
from ..models import db, Sensor, SensorData

logger = logging.getLogger("AgroSaaS-MQTT")

MQTT_BROKER = os.getenv('MQTT_BROKER', 'localhost')
MQTT_PORT = int(os.getenv('MQTT_PORT', 1883))
MQTT_TOPIC_FILTER = "agro/sensors/#"
MAX_PAYLOAD_BYTES = 16 * 1024
MAX_TS_SKEW = timedelta(minutes=5)
MAX_TS_AGE = timedelta(days=30)

# measurement field -> (lo, hi); units documented in models.py
RANGES = {
    "temperature": (-50.0, 80.0),
    "soil_temperature": (-50.0, 80.0),
    "humidity": (0.0, 100.0),
    "soil_moisture": (0.0, 100.0),
    "ph_level": (0.0, 14.0),
    "light_intensity": (0.0, 200000.0),
}

_app_ref = None


def on_connect(client, userdata, flags, rc):
    logger.info("MQTT Subscriber connected with code: %s", rc)
    client.subscribe(MQTT_TOPIC_FILTER)


def _parse_reading_ts(value):
    if value is None:
        return None, None
    try:
        ts = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return None, "timestamp must be ISO-8601"
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    now = datetime.utcnow()
    if ts > now + MAX_TS_SKEW:
        return None, "timestamp is in the future"
    if now - ts > MAX_TS_AGE:
        return None, "timestamp is older than 30 days"
    return ts, None


def handle_message(payload: bytes, topic: str) -> dict:
    """Pure-ish handler: returns {'status': ...}. Used by on_message and tests."""
    if len(payload) > MAX_PAYLOAD_BYTES:
        return {"status": "rejected", "reason": "payload too large"}
    parts = topic.split("/")
    if len(parts) != 3 or parts[0] != "agro" or parts[1] != "sensors":
        return {"status": "rejected", "reason": "bad topic"}
    device_id = parts[2]

    try:
        data = json.loads(payload.decode())
    except (ValueError, UnicodeDecodeError):
        return {"status": "rejected", "reason": "invalid JSON"}
    if not isinstance(data, dict):
        return {"status": "rejected", "reason": "payload must be an object"}

    token = data.get("token")
    if not token or not isinstance(token, str):
        return {"status": "rejected", "reason": "missing device token"}

    sensor = Sensor.query.filter_by(device_id=device_id).first()
    if sensor is None:
        logger.warning("MQTT: unknown device_id %s", device_id)
        return {"status": "rejected", "reason": "unknown device"}
    if sensor.status != 'active':
        logger.warning("MQTT: inactive sensor %s", device_id)
        return {"status": "rejected", "reason": "sensor inactive"}

    from werkzeug.security import check_password_hash
    if not check_password_hash(sensor.token_hash, token):
        logger.warning("MQTT: bad token for device %s", device_id)
        return {"status": "rejected", "reason": "bad token"}

    readings = {}
    for field, (lo, hi) in RANGES.items():
        v = data.get(field)
        if v is None:
            continue
        try:
            v = float(v)
        except (TypeError, ValueError):
            return {"status": "rejected", "reason": f"{field} must be numeric"}
        if not (lo <= v <= hi):
            return {"status": "rejected", "reason": f"{field} out of range"}
        readings[field] = v
    if not readings:
        return {"status": "rejected", "reason": "no valid measurements"}

    reading_ts, err = _parse_reading_ts(data.get("timestamp"))
    if err:
        return {"status": "rejected", "reason": err}

    message_id = str(data.get("message_id", ""))[:64] or None

    # anomaly detection (informational)
    m = readings.get("soil_moisture")
    if m is not None:
        if m < 15:
            logger.warning("[ANOMALY] drought risk farm %s moisture %.1f", sensor.farm_id, m)
        elif m > 85:
            logger.warning("[ANOMALY] waterlogging risk farm %s moisture %.1f", sensor.farm_id, m)

    try:
        row = SensorData(
            farm_id=sensor.farm_id,
            sensor_id=sensor.id,
            source='mqtt',
            validation_status='valid',
            message_id=message_id,
            reading_ts=reading_ts,
            **readings,
        )
        db.session.add(row)
        sensor.last_seen_at = datetime.utcnow()
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        logger.info("MQTT duplicate message_id %s", message_id)
        return {"status": "duplicate"}
    except Exception as e:
        db.session.rollback()
        logger.error("MQTT persistence error: %s", e)
        return {"status": "error"}

    logger.info("MQTT reading stored: device=%s farm=%s fields=%d",
                device_id, sensor.farm_id, len(readings))
    return {"status": "stored"}


def on_message(client, userdata, msg):
    try:
        if _app_ref is None:
            return
        with _app_ref.app_context():
            result = handle_message(msg.payload, msg.topic)
            if result["status"] == "rejected":
                logger.info("MQTT rejected %s: %s", msg.topic, result.get("reason"))
    except Exception as e:
        logger.error("MQTT Service Error: %s", e)


def start_mqtt_listener(app):
    global _app_ref
    _app_ref = app
    logger.info("Initializing MQTT Listener on %s:%s (topic %s)...",
                MQTT_BROKER, MQTT_PORT, MQTT_TOPIC_FILTER)
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=60)
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        client.loop_start()
    except Exception as e:
        logger.warning("Could not start MQTT listener: %s", e)


if __name__ == "__main__":
    raise SystemExit("Run the standalone worker via: cd backend && python mqtt_worker.py")
