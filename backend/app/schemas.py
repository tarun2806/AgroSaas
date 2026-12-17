from flask_marshmallow import Marshmallow
from marshmallow import fields, validate
from .models import User, Farm, CropRecord, SensorData, PredictionHistory

ma = Marshmallow()

class UserSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = True
        exclude = ("id", "password_hash", "created_at", "farms")
    email = fields.Email(required=True)
    password = fields.String(required=True, load_only=True, validate=validate.Length(min=8))

class FarmSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Farm
        load_instance = True

class SensorDataSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = SensorData
        load_instance = True
    farm_id = fields.UUID(required=True)
    sensor_id = fields.UUID()
