"""add case-insensitive email index and quota check constraint

Revision ID: d9e2f3a4b5c6
Revises: c8d1e2f3a4b5
Create Date: 2026-12-30 22:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d9e2f3a4b5c6"
down_revision: str | Sequence[str] | None = "c8d1e2f3a4b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_lp_users_email_lower",
        "lp_users",
        [sa.text("lower(email)")],
        unique=True,
    )
    op.create_check_constraint(
        "check_quota_not_exceeded",
        "lp_short_links",
        "max_clicks IS NULL OR click_count <= max_clicks",
    )


def downgrade() -> None:
    op.drop_constraint(
        "check_quota_not_exceeded",
        "lp_short_links",
        type_="check",
    )
    op.drop_index("ix_lp_users_email_lower", table_name="lp_users")
