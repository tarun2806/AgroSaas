"""user role and farm coordinates

Adds users.role (default 'farmer') and farms.latitude/longitude
(nullable) for weather lookups. Hand-written: autogenerate on SQLite
produces false CHAR->UUID diffs, so only the real columns are included.

Revision ID: e5f6a7b8c9d1
Revises: d5e6f7a8b9c0
Create Date: 2026-12-17

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e5f6a7b8c9d1'
down_revision = 'd5e6f7a8b9c0'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('role', sa.String(length=20),
                                      nullable=True, server_default='farmer'))
    with op.batch_alter_table('farms', schema=None) as batch_op:
        batch_op.add_column(sa.Column('latitude', sa.Float(), nullable=True))
        batch_op.add_column(sa.Column('longitude', sa.Float(), nullable=True))


def downgrade():
    with op.batch_alter_table('farms', schema=None) as batch_op:
        batch_op.drop_column('longitude')
        batch_op.drop_column('latitude')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('role')
