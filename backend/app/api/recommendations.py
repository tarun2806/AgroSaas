"""Agricultural recommendations — rule-based, honestly sourced.

Every recommendation carries a `source` tag distinguishing:
  - "sensor_data"     : measured IoT reading
  - "weather_data"    : live provider observation/forecast
  - "model_output"    : ML prediction history
  - "general_guidance": static agronomic rules (no external citation)
  - "unavailable"     : input missing, no claim made

This engine deliberately avoids pesticide/fertilizer dosage or treatment
prescriptions — those require location-specific agronomic expertise.
"""
import uuid
from datetime import datetime, timedelta, timezone

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from ..models import db, Farm, Sensor, SensorData, PredictionHistory, WeatherSnapshot
from ..utils.weather import weather_service

recommendations_bp = Blueprint('recommendations', __name__)


def _rec(category, severity, message, source, basis=None):
    return {"category": category, "severity": severity,
            "message": message, "source": source, "basis": basis}


@recommendations_bp.route('/', methods=['GET'], strict_slashes=False)
@jwt_required()
def get_recommendations():
    try:
        uid = uuid.UUID(str(get_jwt_identity()))
    except (ValueError, TypeError):
        return jsonify({"error": "invalid token identity"}), 401

    farm_id = request.args.get('farm_id')
    farm = None
    if farm_id:
        try:
            farm = db.session.get(Farm, uuid.UUID(str(farm_id)))
        except (ValueError, TypeError, AttributeError):
            farm = None
        if farm is None or str(farm.user_id) != str(uid):
            return jsonify({"error": "farm not found"}), 404
    else:
        farm = Farm.query.filter_by(user_id=uid).first()
        if farm is None:
            return jsonify({"error": "no farms registered"}), 404

    recs = []
    basis = {"farm": str(farm.id), "name": farm.name,
             "generated_at": datetime.now(timezone.utc).isoformat()}

    # ---- sensor data (most recent reading per active sensor) ----
    sensors = Sensor.query.filter_by(farm_id=farm.id, status='active').all()
    latest = None
    if sensors:
        latest = (SensorData.query
                  .filter(SensorData.sensor_id.in_([s.id for s in sensors]))
                  .order_by(SensorData.timestamp.desc()).first())
    if latest is not None:
        basis["sensor_reading_at"] = latest.timestamp.isoformat() if latest.timestamp else None
        m = latest.soil_moisture
        if m is not None:
            if m < 15:
                recs.append(_rec("irrigation", "high",
                    "Soil moisture is critically low (<15%). Check irrigation "
                    "scheduling and soil coverage.", "sensor_data",
                    {"soil_moisture_pct": m}))
            elif m > 85:
                recs.append(_rec("drainage", "high",
                    "Soil moisture is saturated (>85%) — waterlogging risk. "
                    "Check field drainage.", "sensor_data",
                    {"soil_moisture_pct": m}))
        ph = latest.ph_level
        if ph is not None and not (5.5 <= ph <= 8.0):
            recs.append(_rec("soil_health", "medium",
                f"Soil pH {ph} is outside the common crop range (5.5–8.0). "
                "Consider a soil test before amending.", "sensor_data",
                {"ph_level": ph}))
    elif sensors:
        recs.append(_rec("sensors", "info",
            "Sensors registered but no readings received yet.",
            "unavailable"))
    else:
        recs.append(_rec("sensors", "info",
            "No IoT sensors registered for this farm — sensor-based advice "
            "is unavailable.", "unavailable"))

    # ---- weather (live provider, farm location/coords) ----
    loc = farm.location or None
    lat, lon = farm.latitude, farm.longitude
    weather = None
    if loc or (lat is not None and lon is not None):
        weather = weather_service.get_current(loc, lat=lat, lon=lon)
    if weather and weather.get("available"):
        basis["weather_location"] = weather.get("location")
        t = weather.get("temperature_c")
        h = weather.get("humidity_pct")
        if t is not None and t >= 35:
            recs.append(_rec("heat", "medium",
                f"High temperature ({t}°C) — ensure adequate shade/water for "
                "livestock and avoid midday field work where possible.",
                "weather_data", {"temperature_c": t}))
        elif t is not None and t <= 10:
            recs.append(_rec("cold", "medium",
                f"Low temperature ({t}°C) — protect frost-sensitive crops.",
                "weather_data", {"temperature_c": t}))
        if h is not None and h < 30:
            recs.append(_rec("humidity", "low",
                f"Low humidity ({h}%) increases evapotranspiration — monitor "
                "soil moisture closely.", "weather_data",
                {"humidity_pct": h}))
        # forecast rain in next 3 days -> waterlogging heads-up
        fc = weather_service.get_forecast(loc, days=3, lat=lat, lon=lon)
        if fc.get("available"):
            rain_days = [d for d in fc.get("days", [])
                         if (d.get("rainfall_mm") or 0) >= 10]
            if rain_days:
                recs.append(_rec("rainfall", "medium",
                    f"Forecast shows heavy rain "
                    f"({', '.join(d['date'] for d in rain_days[:3])}) — "
                    "ensure drainage is clear.", "weather_data",
                    {"rain_days": [d["date"] for d in rain_days[:3]]}))
    else:
        recs.append(_rec("weather", "info",
            "Weather data unavailable — add a farm location or coordinates "
            "for weather-based recommendations.", "unavailable",
            {"reason": (weather or {}).get("reason")}))

    # ---- recent disease detections (model output) ----
    recent_disease = (PredictionHistory.query
                      .filter_by(user_id=uid, prediction_type="disease")
                      .order_by(PredictionHistory.created_at.desc())
                      .first())
    if recent_disease is not None:
        age = datetime.utcnow() - (recent_disease.created_at or datetime.utcnow())
        if age < timedelta(days=14):
            recs.append(_rec("disease", "medium",
                f"Recent disease detection: {recent_disease.result}. "
                "Inspect the affected area and consult a local agronomist "
                "before applying any treatment.", "model_output",
                {"detected_class": recent_disease.result,
                 "detected_at": recent_disease.created_at.isoformat() if recent_disease.created_at else None}))

    # ---- crops on record (context, general guidance only) ----
    crops = [c.crop_name for f in Farm.query.filter_by(user_id=uid).all()
             for c in f.crop_records]
    if crops:
        recs.append(_rec("crops", "info",
            f"Crops on record: {', '.join(sorted(set(crops))[:8])}. "
            "Keep records updated for better yield forecasts.",
            "general_guidance"))

    if not recs:
        recs.append(_rec("general", "info",
            "No actionable signals right now. Keep monitoring weather and "
            "sensors.", "general_guidance"))

    return jsonify({"farm_id": str(farm.id), "recommendations": recs,
                    "basis": basis}), 200
