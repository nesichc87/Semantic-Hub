"""Add column proposed_by to sources."""

import sqlalchemy as sa
from alembic import op


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sources", sa.Column("proposed_by", sa.String(50), nullable=True))


def downgrade() -> None:
    # Batch mode copies the table, so dropping a column also works on older SQLite versions.
    with op.batch_alter_table("sources") as batch:
        batch.drop_column("proposed_by")