"""Add FK indexes for ownership-scoped queries

Revision ID: b7c1d2e3f4a5
Revises: a5ae598ab972
Create Date: 2026-12-17

Non-destructive: creates indexes only, no data changes.
"""
from alembic import op


revision = 'b7c1d2e3f4a5'
down_revision = 'a5ae598ab972'
branch_labels = None
depends_on = None

INDEXES = [
    ('ix_farms_user_id', 'farms', 'user_id'),
    ('ix_crop_records_farm_id', 'crop_records', 'farm_id'),
    ('ix_sensor_data_farm_id', 'sensor_data', 'farm_id'),
    ('ix_prediction_history_user_id', 'prediction_history', 'user_id'),
]


def upgrade():
    for name, table, col in INDEXES:
        op.create_index(name, table, [col])


def downgrade():
    for name, table, col in reversed(INDEXES):
        op.drop_index(name, table_name=table)
