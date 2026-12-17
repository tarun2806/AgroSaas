"""Sensor registry + reading metadata columns

Revision ID: c4e5f6a7b8c9
Revises: b7c1d2e3f4a5
Create Date: 2026-12-17

Non-destructive: creates `sensors` table and adds nullable columns +
indexes to `sensor_data`. No existing rows modified.
"""
from alembic import op
import sqlalchemy as sa


revision = 'c4e5f6a7b8c9'
down_revision = 'b7c1d2e3f4a5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sensors',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('farm_id', sa.Uuid(), nullable=False),
        sa.Column('device_id', sa.String(length=64), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=True),
        sa.Column('token_hash', sa.String(length=128), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=True),
        sa.Column('last_seen_at', sa.DateTime(), nullable=True),
        sa.Column('metadata', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['farm_id'], ['farms.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('device_id'),
    )
    op.create_index('ix_sensors_farm_id', 'sensors', ['farm_id'])
    op.create_index('ix_sensors_device_id', 'sensors', ['device_id'])

    with op.batch_alter_table('sensor_data') as batch:
        batch.add_column(sa.Column('sensor_id', sa.Uuid(), nullable=True))
        batch.add_column(sa.Column('soil_temperature', sa.Float(), nullable=True))
        batch.add_column(sa.Column('light_intensity', sa.Float(), nullable=True))
        batch.add_column(sa.Column('source', sa.String(length=20), nullable=True))
        batch.add_column(sa.Column('validation_status', sa.String(length=20), nullable=True))
        batch.add_column(sa.Column('message_id', sa.String(length=64), nullable=True))
        batch.add_column(sa.Column('reading_ts', sa.DateTime(), nullable=True))
        batch.create_index('ix_sensor_data_sensor_id', ['sensor_id'])
        # unique dedupe key — multiple NULLs allowed (api rows may omit it)
        batch.create_index('ix_sensor_data_message_id', ['message_id'], unique=True)
        batch.create_foreign_key('fk_sensor_data_sensor_id', 'sensors', ['sensor_id'], ['id'])


def downgrade():
    with op.batch_alter_table('sensor_data') as batch:
        batch.drop_constraint('fk_sensor_data_sensor_id', type_='foreignkey')
        batch.drop_index('ix_sensor_data_message_id')
        batch.drop_index('ix_sensor_data_sensor_id')
        for col in ('reading_ts', 'message_id', 'validation_status', 'source',
                    'light_intensity', 'soil_temperature', 'sensor_id'):
            batch.drop_column(col)
    op.drop_index('ix_sensors_device_id', table_name='sensors')
    op.drop_index('ix_sensors_farm_id', table_name='sensors')
    op.drop_table('sensors')
