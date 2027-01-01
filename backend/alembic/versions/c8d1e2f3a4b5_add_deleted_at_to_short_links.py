"""add deleted_at to lp_short_links for soft delete

Revision ID: c8d1e2f3a4b5
Revises: b7c9d41e5a30
Create Date: 2026-12-29 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c8d1e2f3a4b5"
down_revision: str | Sequence[str] | None = "b7c9d41e5a30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "lp_short_links",
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("lp_short_links", "deleted_at")
