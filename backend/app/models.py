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
