"""add model_feedback queue table

Additive migration for human-in-the-loop feedback collection.
Does not modify or drop any existing tables.

Revision ID: g8b9c0d1e2f3
Revises: f7a8b9c0d1e2
Create Date: 2026-12-21
"""
from alembic import op
import sqlalchemy as sa


revision = 'g8b9c0d1e2f3'
down_revision = 'f7a8b9c0d1e2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'model_feedback',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('task', sa.String(length=20), nullable=False),
        sa.Column('predicted_value', sa.String(length=200), nullable=False),
        sa.Column('corrected_value', sa.String(length=200), nullable=True),
        sa.Column('was_helpful', sa.Boolean(), nullable=True),
        sa.Column('inputs', sa.JSON(), nullable=True),
        sa.Column('notes', sa.String(length=300), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='pending'),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_model_feedback_task', 'model_feedback', ['task'])
    op.create_index('ix_model_feedback_status', 'model_feedback', ['status'])


def downgrade():
    op.drop_index('ix_model_feedback_status', table_name='model_feedback')
    op.drop_index('ix_model_feedback_task', table_name='model_feedback')
    op.drop_table('model_feedback')
