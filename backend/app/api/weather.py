"""Weather API — real OpenWeather data only, honest unavailable status.

Optional ?farm_id= links the observation to a farm (ownership-checked) and
persists a WeatherSnapshot for the recommendations engine.
"""
import uuid

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from ..models import db, Farm, WeatherSnapshot
from ..utils.weather import weather_service

weather_bp = Blueprint('weather', __name__)


def _geo_args():
    """Accepts either ?location=Name or ?lat=&lon= coordinates."""
    loc = (request.args.get('location') or '').strip()
    lat = request.args.get('lat')
    lon = request.args.get('lon')
    farm_id = request.args.get('farm_id')
    return loc, lat, lon, farm_id


def _owned_farm(farm_id):
    try:
        uid = uuid.UUID(str(get_jwt_identity()))
        farm = db.session.get(Farm, uuid.UUID(str(farm_id)))
    except (ValueError, TypeError, AttributeError):
        return None
    if farm is None or str(farm.user_id) != str(uid):
        return None
    return farm


def _maybe_snapshot(farm, loc, lat, lon, result):
    """Persist a snapshot for recommendations; never fails the request."""
    if farm is None or not result.get("available"):
        return
    try:
        db.session.add(WeatherSnapshot(
            farm_id=farm.id,
            user_id=farm.user_id,
            location=result.get("location") or loc or None,
            latitude=farm.latitude if farm.latitude is not None else (float(lat) if lat else None),
            longitude=farm.longitude if farm.longitude is not None else (float(lon) if lon else None),
            payload=result))
        db.session.commit()
    except Exception:
        db.session.rollback()


@weather_bp.route('/current', methods=['GET'])
@jwt_required()
def current():
    loc, lat, lon, farm_id = _geo_args()
    farm = _owned_farm(farm_id) if farm_id else None
    if farm_id and farm is None:
        return jsonify({"error": "farm not found"}), 404
    if farm is not None:
        # farm coordinates take precedence when present
        if farm.latitude is not None and farm.longitude is not None:
            lat, lon = farm.latitude, farm.longitude
        if not loc and farm.location:
            loc = farm.location
    if not loc and (lat is None or lon is None):
        return jsonify({"error": "location or lat+lon query parameters are required"}), 400
    result = weather_service.get_current(loc or None, lat=lat, lon=lon)
    if not result.get("available"):
        code = 400 if result.get("status") == "invalid_location" else 503
        return jsonify(result), code
    _maybe_snapshot(farm, loc, lat, lon, result)
    return jsonify(result), 200


@weather_bp.route('/forecast', methods=['GET'])
@jwt_required()
def forecast():
    loc, lat, lon, farm_id = _geo_args()
    farm = _owned_farm(farm_id) if farm_id else None
    if farm_id and farm is None:
        return jsonify({"error": "farm not found"}), 404
    if farm is not None:
        if farm.latitude is not None and farm.longitude is not None:
            lat, lon = farm.latitude, farm.longitude
        if not loc and farm.location:
            loc = farm.location
    if not loc and (lat is None or lon is None):
        return jsonify({"error": "location or lat+lon query parameters are required"}), 400
    try:
        days = min(max(int(request.args.get('days', 5)), 1), 5)
    except ValueError:
        days = 5
    result = weather_service.get_forecast(loc or None, days=days, lat=lat, lon=lon)
    if not result.get("available"):
        code = 400 if result.get("status") == "invalid_location" else 503
        return jsonify(result), code
    return jsonify(result), 200
