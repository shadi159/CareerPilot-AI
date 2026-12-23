"""Create public job catalog.

Revision ID: 15b6e9a40123
Revises: fc7f07142614
"""
from alembic import op
import sqlalchemy as sa
revision = "15b6e9a40123"
down_revision = "fc7f07142614"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("jobs",
        sa.Column("id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("board", sa.String(100), nullable=False),
        sa.Column("external_id", sa.String(200), nullable=False),
        sa.Column("company", sa.String(255), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("location", sa.String(500), nullable=False),
        sa.Column("workplace", sa.String(20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("url", sa.String(2000), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.UniqueConstraint("provider", "board", "external_id", name="uq_jobs_source_id"),
    )
    op.create_index("ix_jobs_active_published", "jobs", ["active", "published_at"])

def downgrade():
    op.drop_index("ix_jobs_active_published", table_name="jobs")
    op.drop_table("jobs")
