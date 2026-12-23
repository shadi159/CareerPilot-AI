"""Preserve provenance for operator-imported verified leads."""
from alembic import op
import sqlalchemy as sa

revision = "cea013fa814b"
down_revision = "318f2b03de44"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("jobs", sa.Column("discovery_source", sa.String(30), nullable=True))

def downgrade():
    op.drop_column("jobs", "discovery_source")
