"""reserve demo role marker

Marks the built-in demo@agrosaas.local account with role='demo' so the
application can distinguish the system-owned demo identity from regular
users. Registration refuses the reserved email and login rejects the
demo role; GET / fails closed if the account lacks the marker. Accounts
created by earlier versions of the homepage are adopted here.

Revision ID: f7a8b9c0d1e2
Revises: b9bff4e1e57c
Create Date: 2026-12-17

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f7a8b9c0d1e2'
down_revision = 'b9bff4e1e57c'
branch_labels = None
depends_on = None


def upgrade():
    op.execute(sa.text(
        "UPDATE users SET role='demo' WHERE email='demo@agrosaas.local'"))


def downgrade():
    op.execute(sa.text(
        "UPDATE users SET role='farmer' "
        "WHERE email='demo@agrosaas.local' AND role='demo'"))
