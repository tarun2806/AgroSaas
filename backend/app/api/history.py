from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..models import db, PredictionHistory
import uuid

history_bp = Blueprint('history', __name__)


@history_bp.route('/', methods=['GET'], strict_slashes=False)
@jwt_required()
def get_history():
    try:
        user_id = uuid.UUID(str(get_jwt_identity()))
    except (ValueError, TypeError):
        return jsonify({"error": "invalid token identity"}), 401

    history = (PredictionHistory.query
               .filter_by(user_id=user_id)
               .order_by(PredictionHistory.created_at.desc())
               .limit(200)
               .all())

    results = []
    for record in history:
        results.append({
            "id": str(record.id),
            # legacy disease predictions were stored as "pest" — normalize
            "type": ("disease" if record.prediction_type == "pest"
                     else record.prediction_type),
            "inputs": record.inputs,
            "result": record.result,
            "confidence": record.confidence,
            "created_at": record.created_at.isoformat() if record.created_at else None
        })

    return jsonify(results), 200
