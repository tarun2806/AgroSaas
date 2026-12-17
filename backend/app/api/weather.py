"""Weather API — real OpenWeather data only, honest unavailable status."""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from ..utils.weather import weather_service

weather_bp = Blueprint('weather', __name__)


def _location_arg():
    loc = request.args.get('location', '')
    return loc.strip()


@weather_bp.route('/current', methods=['GET'])
@jwt_required()
def current():
    loc = _location_arg()
    if not loc:
        return jsonify({"error": "location query parameter is required"}), 400
    result = weather_service.get_current(loc)
    if not result.get("available"):
        code = 400 if result.get("status") == "invalid_location" else 503
        return jsonify(result), code
    return jsonify(result), 200


@weather_bp.route('/forecast', methods=['GET'])
@jwt_required()
def forecast():
    loc = _location_arg()
    if not loc:
        return jsonify({"error": "location query parameter is required"}), 400
    try:
        days = min(max(int(request.args.get('days', 5)), 1), 5)
    except ValueError:
        days = 5
    result = weather_service.get_forecast(loc, days=days)
    if not result.get("available"):
        code = 400 if result.get("status") == "invalid_location" else 503
        return jsonify(result), code
    return jsonify(result), 200
