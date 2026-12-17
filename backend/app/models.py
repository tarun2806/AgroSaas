from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import UniqueConstraint

db = SQLAlchemy()

# Reserved system identity for the public demo dashboard (GET /).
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
    role = db.Column(db.String(20), default='farmer')  # farmer | admin
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    farms = db.relationship('Farm', backref='owner', lazy=True)

class Farm(db.Model):
    __tablename__ = 'farms'
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200))
    total_area = db.Column(db.Float)
    soil_type = db.Column(db.String(50))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    crop_records = db.relationship('CropRecord', backref='farm', lazy=True)

class CropRecord(db.Model):
    __tablename__ = 'crop_records'
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = db.Column(UUID(as_uuid=True), db.ForeignKey('farms.id'), nullable=False, index=True)
    crop_name = db.Column(db.String(100), nullable=False)
    planting_date = db.Column(db.DateTime)
    status = db.Column(db.String(50), default='growing')

class Sensor(db.Model):
    __tablename__ = 'sensors'
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = db.Column(UUID(as_uuid=True), db.ForeignKey('farms.id'), nullable=False, index=True)
    device_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100))
    token_hash = db.Column(db.String(128), nullable=False)
    status = db.Column(db.String(20), default='active')  # active | inactive
    last_seen_at = db.Column(db.DateTime)
    metadata_ = db.Column('metadata', db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    farm = db.relationship('Farm')
    readings = db.relationship('SensorData', backref='sensor', lazy='dynamic')


class SensorData(db.Model):
    __tablename__ = 'sensor_data'
    id = db.Column(db.Integer, primary_key=True)
    farm_id = db.Column(UUID(as_uuid=True), db.ForeignKey('farms.id'), nullable=False, index=True)
    sensor_id = db.Column(UUID(as_uuid=True), db.ForeignKey('sensors.id'), index=True)
    # fixed-unit columns (documented contract):
    #   temperature/soil_temperature °C, humidity/soil_moisture %, ph unitless,
    #   light_intensity lux
    temperature = db.Column(db.Float)
    soil_temperature = db.Column(db.Float)
    humidity = db.Column(db.Float)
    soil_moisture = db.Column(db.Float)
    ph_level = db.Column(db.Float)
    light_intensity = db.Column(db.Float)
    source = db.Column(db.String(20), default='api')       # api | mqtt
    validation_status = db.Column(db.String(20), default='valid')
    message_id = db.Column(db.String(64), index=True)      # device dedupe key
    reading_ts = db.Column(db.DateTime)                    # device-reported ts
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # message ids are only guaranteed unique per device -> dedupe scope is
    # (sensor_id, message_id); rows without a sensor never conflict (NULLs
    # are distinct in unique indexes, and the API requires sensor_id when
    # message_id is supplied).
    __table_args__ = (
        UniqueConstraint('sensor_id', 'message_id',
                         name='uq_sensor_data_sensor_message'),
    )

class PredictionHistory(db.Model):
    __tablename__ = 'prediction_history'
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'), nullable=False, index=True)
    prediction_type = db.Column(db.String(20)) # 'yield' or 'disease' ('pest' = legacy)
    inputs = db.Column(db.JSON)
    result = db.Column(db.String(200))
    confidence = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class WeatherSnapshot(db.Model):
    """Persisted weather observation per farm — audit trail for the
    recommendations engine. Written on successful provider fetches only."""
    __tablename__ = 'weather_snapshots'
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id = db.Column(UUID(as_uuid=True), db.ForeignKey('farms.id'),
                        nullable=True, index=True)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id'),
                        nullable=False, index=True)
    location = db.Column(db.String(200))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    payload = db.Column(db.JSON)          # full provider-normalized response
    fetched_at = db.Column(db.DateTime, default=datetime.utcnow)
