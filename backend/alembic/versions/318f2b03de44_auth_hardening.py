"""Add Google subject identity, single-use nonces and shared rate counters.

Revision ID: 318f2b03de44
Revises: 15b6e9a40123
"""
from alembic import op
import sqlalchemy as sa
revision="318f2b03de44"
down_revision="15b6e9a40123"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("users",sa.Column("google_subject",sa.String(255),nullable=True))
    op.create_index("ix_users_google_subject","users",["google_subject"],unique=True)
    op.create_table("auth_attempts",
        sa.Column("key",sa.String(64),primary_key=True),
        sa.Column("attempts",sa.Integer(),nullable=False),
        sa.Column("expires_at",sa.DateTime(timezone=True),nullable=False),
        sa.CheckConstraint("attempts >= 1",name="ck_auth_attempts_positive"))
    op.create_index("ix_auth_attempts_expires_at","auth_attempts",["expires_at"])
    op.create_table("google_challenges",
        sa.Column("digest",sa.String(64),primary_key=True),
        sa.Column("expires_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_google_challenges_expires_at","google_challenges",["expires_at"])

def downgrade():
    op.drop_table("google_challenges")
    op.drop_table("auth_attempts")
    op.drop_index("ix_users_google_subject",table_name="users")
    op.drop_column("users","google_subject")
