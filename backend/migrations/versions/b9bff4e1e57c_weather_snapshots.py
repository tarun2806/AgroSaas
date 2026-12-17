"""weather snapshots

Hand-written: autogenerate on SQLite emits false CHAR/NUMERIC->UUID diffs
against existing tables, so only the new table is included.

Revision ID: b9bff4e1e57c
Revises: e5f6a7b8c9d1
Create Date: 2026-12-17

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b9bff4e1e57c'
down_revision = 'e5f6a7b8c9d1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('weather_snapshots',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('farm_id', sa.UUID(), nullable=True),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('location', sa.String(length=200), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('payload', sa.JSON(), nullable=True),
        sa.Column('fetched_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['farm_id'], ['farms.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_weather_snapshots_farm_id', 'weather_snapshots', ['farm_id'])
    op.create_index('ix_weather_snapshots_user_id', 'weather_snapshots', ['user_id'])


def downgrade():
    op.drop_index('ix_weather_snapshots_user_id', table_name='weather_snapshots')
    op.drop_index('ix_weather_snapshots_farm_id', table_name='weather_snapshots')
    op.drop_table('weather_snapshots')
