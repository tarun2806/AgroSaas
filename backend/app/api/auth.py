from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from ..models import db, User, DEMO_EMAIL, DEMO_ROLE
from ..schemas import UserSchema
from marshmallow import ValidationError
import time
import uuid
from collections import defaultdict, deque


auth_bp = Blueprint('auth', __name__)
user_schema = UserSchema()

# per-IP throttles: 10 logins / 5 min, 5 registrations / hour (in-memory)
LOGIN_LIMIT = 10
LOGIN_WINDOW = 300
REGISTER_LIMIT = 5
REGISTER_WINDOW = 3600
_login_hits = defaultdict(deque)
_register_hits = defaultdict(deque)


def _throttled(hits, ip, limit, window):
    now = time.time()
    q = hits[ip]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return True
    q.append(now)
    return False


def _login_throttled(ip):
    return _throttled(_login_hits, ip, LOGIN_LIMIT, LOGIN_WINDOW)


def _register_throttled(ip):
    return _throttled(_register_hits, ip, REGISTER_LIMIT, REGISTER_WINDOW)


@auth_bp.route('/register', methods=['POST'])
def register():
    ip = request.remote_addr or "unknown"
    if _register_throttled(ip):
        return jsonify({"error": "too many registration attempts, try again later"}), 429
    try:
        data = request.get_json(silent=True) or {}
        validated_data = user_schema.load(data)

        email = validated_data.email.strip().lower()
        # The demo identity is system-owned — it can never be registered.
        if email == DEMO_EMAIL:
            return jsonify({"error": "this email address is reserved"}), 403
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "Email already exists"}), 400

        # pbkdf2:sha256 — werkzeug's scrypt default is unavailable on this
        # Python/OpenSSL build (hashlib.scrypt missing)
        hashed_pw = generate_password_hash(data['password'], method="pbkdf2:sha256")
        new_user = User(
            email=email,
            password_hash=hashed_pw,
            full_name=data.get('full_name')
        )

        db.session.add(new_user)
        db.session.commit()

        return jsonify({"message": "User registered successfully"}), 201
    except ValidationError as err:
        return jsonify(err.messages), 400
    except Exception:
        db.session.rollback()
        return jsonify({"error": "registration failed"}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    ip = request.remote_addr or "unknown"
    if _login_throttled(ip):
        return jsonify({"error": "too many login attempts, try again later"}), 429

    data = request.get_json(silent=True) or {}
    email = str(data.get('email', '')).strip().lower()
    password = data.get('password')

    user = User.query.filter_by(email=email).first()
    # System-owned demo accounts cannot authenticate — they exist only to
    # receive server-minted read-only dashboard tokens.
    if (user and isinstance(password, str) and password
            and user.role != DEMO_ROLE
            and check_password_hash(user.password_hash, password)):
        access_token = create_access_token(identity=str(user.id))
        return jsonify(access_token=access_token), 200

    return jsonify({"error": "Invalid credentials"}), 401


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    try:
        uid = uuid.UUID(str(get_jwt_identity()))
    except (ValueError, TypeError):
        return jsonify({"error": "invalid token identity"}), 401
    user = db.session.get(User, uid)
    if user is None:
        return jsonify({"error": "user not found"}), 404
    return jsonify({
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role or "farmer",
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }), 200


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    try:
        uid = uuid.UUID(str(get_jwt_identity()))
    except (ValueError, TypeError):
        return jsonify({"error": "invalid token identity"}), 401
    user = db.session.get(User, uid)
    if user is None:
        return jsonify({"error": "user not found"}), 404

    data = request.get_json(silent=True) or {}
    current = data.get('current_password')
    new = data.get('new_password')
    if not isinstance(current, str) or not current or not check_password_hash(user.password_hash, current):
        return jsonify({"error": "current password is incorrect"}), 400
    if not isinstance(new, str) or len(new) < 8:
        return jsonify({"error": "new password must be at least 8 characters"}), 400
    if new == current:
        return jsonify({"error": "new password must differ from current password"}), 400

    user.password_hash = generate_password_hash(new, method="pbkdf2:sha256")
    db.session.commit()
    return jsonify({"message": "password updated"}), 200


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Stateless JWT: the server cannot revoke tokens. Clients must discard
    the stored token; this endpoint exists for API completeness and future
    token-denylist support."""
    return jsonify({"message": "logged out — discard the client token"}), 200
