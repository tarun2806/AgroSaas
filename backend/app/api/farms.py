"""Farm & crop management API — ownership-scoped CRUD.

Every route requires JWT and verifies the farm belongs to the token user
(tenant isolation). No cross-user reads/writes are possible.
"""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..models import db, Farm, CropRecord, SensorData, Sensor
from datetime import datetime
import uuid

farms_bp = Blueprint('farms', __name__)


def _uid():
    try:
        return uuid.UUID(str(get_jwt_identity()))
    except (ValueError, TypeError):
        return None


def _farm_dict(f):
    return {
        "id": str(f.id),
        "name": f.name,
        "location": f.location,
        "total_area": f.total_area,
        "soil_type": f.soil_type,
        "crop_count": len(f.crop_records),
    }


def _get_owned_farm(fid):
    try:
        farm = Farm.query.get(uuid.UUID(str(fid)))
    except (ValueError, TypeError, AttributeError):
        return None
    if farm is None or str(farm.user_id) != str(_uid()):
        return None
    return farm


@farms_bp.route('/', methods=['GET'], strict_slashes=False)
@jwt_required()
def list_farms():
    farms = Farm.query.filter_by(user_id=_uid()).all()
    return jsonify([_farm_dict(f) for f in farms]), 200


@farms_bp.route('/', methods=['POST'], strict_slashes=False)
@jwt_required()
def create_farm():
    data = request.get_json(silent=True) or {}
    name = str(data.get('name', '')).strip()
    if not name or len(name) > 100:
        return jsonify({"error": "name is required (max 100 chars)"}), 400

    farm = Farm(
        user_id=_uid(),
        name=name,
        location=str(data.get('location', ''))[:200] or None,
        total_area=data.get('total_area'),
        soil_type=str(data.get('soil_type', ''))[:50] or None,
    )
    if farm.total_area is not None:
        try:
            farm.total_area = float(farm.total_area)
            if farm.total_area <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "total_area must be a positive number"}), 400

    db.session.add(farm)
    db.session.commit()
    return jsonify(_farm_dict(farm)), 201


@farms_bp.route('/<farm_id>', methods=['GET'])
@jwt_required()
def get_farm(farm_id):
    farm = _get_owned_farm(farm_id)
    if farm is None:
        return jsonify({"error": "farm not found"}), 404
    d = _farm_dict(farm)
    d["crops"] = [{
        "id": str(c.id), "crop_name": c.crop_name,
        "planting_date": c.planting_date.isoformat() if c.planting_date else None,
        "status": c.status,
    } for c in farm.crop_records]
    return jsonify(d), 200


@farms_bp.route('/<farm_id>', methods=['PATCH'])
@jwt_required()
def update_farm(farm_id):
    farm = _get_owned_farm(farm_id)
    if farm is None:
        return jsonify({"error": "farm not found"}), 404
    data = request.get_json(silent=True) or {}
    if 'name' in data:
        name = str(data['name']).strip()
        if not name or len(name) > 100:
            return jsonify({"error": "name must be 1-100 chars"}), 400
        farm.name = name
    for field, maxlen in (('location', 200), ('soil_type', 50)):
        if field in data:
            setattr(farm, field, str(data[field])[:maxlen] or None)
    if 'total_area' in data:
        try:
            farm.total_area = float(data['total_area'])
            if farm.total_area <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "total_area must be a positive number"}), 400
    db.session.commit()
    return jsonify(_farm_dict(farm)), 200


@farms_bp.route('/<farm_id>', methods=['DELETE'])
@jwt_required()
def delete_farm(farm_id):
    farm = _get_owned_farm(farm_id)
    if farm is None:
        return jsonify({"error": "farm not found"}), 404
    # children have no DB-level cascade — remove explicitly
    SensorData.query.filter_by(farm_id=farm.id).delete()
    Sensor.query.filter_by(farm_id=farm.id).delete()
    CropRecord.query.filter_by(farm_id=farm.id).delete()
    db.session.delete(farm)
    db.session.commit()
    return jsonify({"message": "farm deleted"}), 200


# ---- crop records (nested under farm; ownership via farm) ----

@farms_bp.route('/<farm_id>/crops', methods=['GET'])
@jwt_required()
def list_crops(farm_id):
    farm = _get_owned_farm(farm_id)
    if farm is None:
        return jsonify({"error": "farm not found"}), 404
    return jsonify([{
        "id": str(c.id), "crop_name": c.crop_name,
        "planting_date": c.planting_date.isoformat() if c.planting_date else None,
        "status": c.status,
    } for c in farm.crop_records]), 200


@farms_bp.route('/<farm_id>/crops', methods=['POST'])
@jwt_required()
def create_crop(farm_id):
    farm = _get_owned_farm(farm_id)
    if farm is None:
        return jsonify({"error": "farm not found"}), 404
    data = request.get_json(silent=True) or {}
    crop_name = str(data.get('crop_name', '')).strip()
    if not crop_name or len(crop_name) > 100:
        return jsonify({"error": "crop_name is required (max 100 chars)"}), 400

    planting = None
    if data.get('planting_date'):
        try:
            planting = datetime.fromisoformat(str(data['planting_date']).replace('Z', '+00:00'))
        except ValueError:
            return jsonify({"error": "planting_date must be ISO-8601"}), 400

    crop = CropRecord(
        farm_id=farm.id, crop_name=crop_name,
        planting_date=planting,
        status=str(data.get('status', 'growing'))[:50],
    )
    db.session.add(crop)
    db.session.commit()
    return jsonify({"id": str(crop.id), "crop_name": crop.crop_name,
                    "status": crop.status}), 201
