"""Scope message_id dedupe per sensor

Device message ids are only guaranteed unique per device, so the global
UNIQUE(message_id) could reject legitimate readings. Replace it with
UNIQUE(sensor_id, message_id). Rows without sensor_id are unaffected
(NULLs are distinct in unique indexes).

Revision ID: d5e6f7a8b9c0
Revises: c4e5f6a7b8c9
Create Date: 2026-12-17
"""
from alembic import op


revision = 'd5e6f7a8b9c0'
down_revision = 'c4e5f6a7b8c9'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index('ix_sensor_data_message_id', table_name='sensor_data')
    op.create_index('uq_sensor_data_sensor_message', 'sensor_data',
                    ['sensor_id', 'message_id'], unique=True)


def downgrade():
    op.drop_index('uq_sensor_data_sensor_message', table_name='sensor_data')
    op.create_index('ix_sensor_data_message_id', 'sensor_data',
                    ['message_id'], unique=True)
