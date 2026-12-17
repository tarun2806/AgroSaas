import logging
import secrets

from flask import Blueprint, render_template
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from ..models import db, User, DEMO_EMAIL, DEMO_ROLE

home_bp = Blueprint('home', __name__)
logger = logging.getLogger("AgroSaaS-Home")

# Single shared demo identity: the dashboard is a public demonstration
# surface, so the server mints a JWT for a built-in demo user at render
# time. The account is exclusively system-owned: it carries the DEMO_ROLE
# marker, its password hash is random and unknowable (login rejects the
# role anyway), and registration refuses the reserved email. The "demo"
# JWT claim enforces read-only access except the two inference endpoints.


def _demo_access_token():
    user = User.query.filter_by(email=DEMO_EMAIL).first()
    if user is not None and user.role != DEMO_ROLE:
        # Fail closed: an account squatting on the reserved email without
        # the system marker must never receive a demo token.
        logger.error(
            "demo identity collision: %s exists with role %r — "
            "refusing to mint demo token", DEMO_EMAIL, user.role)
        return None
    if user is None:
        user = User(
            email=DEMO_EMAIL,
            password_hash=generate_password_hash(
                secrets.token_urlsafe(32), method="pbkdf2:sha256"),
            full_name="Demo User",
            role=DEMO_ROLE,
        )
        db.session.add(user)
        db.session.commit()
    # The "demo" claim is signed into the token so the API can enforce the
    # demo policy (see the before_request guard in app/__init__.py). Only
    # this server-side path can mint it — login-issued tokens never carry
    # the claim, so the demo account cannot escalate privileges.
    return create_access_token(identity=str(user.id),
                               additional_claims={"demo": True})


@home_bp.route('/')
def index():
    try:
        token = _demo_access_token()
    except Exception as e:
        # Dashboard HTML still renders; the UI will show a data error
        # instead of a login wall if the DB is unavailable.
        logger.error("demo token issuance failed: %s", e)
        token = None
    return render_template('v2/dashboard.html', demo_token=token)
