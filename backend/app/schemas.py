from flask_marshmallow import Marshmallow
from marshmallow import fields, validate
from .models import User

ma = Marshmallow()


class UserSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = True
        # role is system-assigned only (demo marker, future admin) — never
        # client-settable via registration
        exclude = ("id", "password_hash", "created_at", "role")
    email = fields.Email(required=True)
    password = fields.String(required=True, load_only=True, validate=validate.Length(min=8))
