"""add unique dedupe_key column to model_feedback

Provides concurrency-safe database-level deduplication for pending
feedback submissions across both SQLite and PostgreSQL.

Revision ID: h9c0d1e2f3g4
Revises: g8b9c0d1e2f3
Create Date: 2026-12-21
"""
from alembic import op
import sqlalchemy as sa


revision = 'h9c0d1e2f3g4'
down_revision = 'g8b9c0d1e2f3'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('model_feedback') as batch:
        batch.add_column(sa.Column('dedupe_key', sa.String(length=64), nullable=True))
        batch.create_index('ix_model_feedback_dedupe_key', ['dedupe_key'], unique=True)


def downgrade():
    with op.batch_alter_table('model_feedback') as batch:
        batch.drop_index('ix_model_feedback_dedupe_key')
        batch.drop_column('dedupe_key')
