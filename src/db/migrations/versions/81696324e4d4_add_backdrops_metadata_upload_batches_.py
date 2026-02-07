"""Add backdrops, metadata, upload_batches tables

Revision ID: 81696324e4d4
Revises:
Create Date: 2026-02-06 16:53:26.508143

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

# revision identifiers, used by Alembic.
revision: str = '81696324e4d4'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')

    # Create tenants table if it doesn't exist
    op.create_table('tenants',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('api_key', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        if_not_exists=True
    )
    op.create_index(
        op.f('ix_tenants_api_key'),
        'tenants',
        ['api_key'],
        unique=True,
        if_not_exists=True
    )

    # Create upload_batches table
    op.create_table('upload_batches',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('total_images', sa.Integer(), nullable=False),
        sa.Column('completed_count', sa.Integer(), nullable=False),
        sa.Column('failed_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
        sa.PrimaryKeyConstraint('id')
    )

    # Create backdrops table
    op.create_table('backdrops',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('batch_id', sa.UUID(), nullable=False),
        sa.Column('original_filename', sa.String(length=500), nullable=False),
        sa.Column('storage_path', sa.String(length=1000), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False),
        sa.Column('embedding', Vector(768), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('error_stage', sa.String(length=50), nullable=True),
        sa.Column('retryable', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['batch_id'], ['upload_batches.id'], ),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
        sa.PrimaryKeyConstraint('id')
    )

    # Create backdrop_metadata table
    op.create_table('backdrop_metadata',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('backdrop_id', sa.UUID(), nullable=False),
        sa.Column('room_type', sa.String(length=100), nullable=True),
        sa.Column('dominant_colors', sa.JSON(), nullable=True),
        sa.Column('wall_color', sa.String(length=100), nullable=True),
        sa.Column('wall_texture', sa.String(length=100), nullable=True),
        sa.Column('lighting', sa.String(length=100), nullable=True),
        sa.Column('interior_style', sa.String(length=100), nullable=True),
        sa.Column('furniture', sa.JSON(), nullable=True),
        sa.Column('mood', sa.String(length=100), nullable=True),
        sa.Column('suggested_painting_styles', sa.JSON(), nullable=True),
        sa.Column('room_size', sa.String(length=50), nullable=True),
        sa.Column('raw_llm_response', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['backdrop_id'], ['backdrops.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('backdrop_id')
    )


def downgrade() -> None:
    op.drop_table('backdrop_metadata')
    op.drop_table('backdrops')
    op.drop_table('upload_batches')
    # Note: Not dropping tenants table as it may exist from previous migrations
