from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid
from sqlalchemy.dialects.postgresql import UUID

db = SQLAlchemy()

# Reserved system identity for the built-in session minted by GET /.
# Exclusively system-owned: registration refuses the email, login rejects
# the role, and GET / fails closed unless the account carries the marker.
DEMO_EMAIL = "demo@agrosaas.local"
DEMO_ROLE = "demo"


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    full_name = db.Column(db.String(100))
    role = db.Column(db.String(20), default='farmer')  # farmer | admin | demo
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ModelFeedback(db.Model):
    """Human-in-the-loop feedback queue for future offline retraining.

    Submissions are ALWAYS stored as status='pending'. Models never
    auto-retrain on unverified user inputs — a maintainer reviews and
    promotes verified records offline via ml/common/review_feedback.py.
    No PII or raw uploaded images are stored here.
    """
    __tablename__ = 'model_feedback'
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task = db.Column(db.String(20), nullable=False, index=True)  # yield | disease
    predicted_value = db.Column(db.String(200), nullable=False)
    corrected_value = db.Column(db.String(200))
    was_helpful = db.Column(db.Boolean)
    inputs = db.Column(db.JSON)
    notes = db.Column(db.String(300))
    status = db.Column(db.String(20), nullable=False, default='pending', index=True)
    dedupe_key = db.Column(db.String(64), unique=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

