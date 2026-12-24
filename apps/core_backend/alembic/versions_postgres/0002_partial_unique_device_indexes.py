"""Make device name and IP unique only among non-deleted devices

Revision ID: 0002_partial_unique
Revises: 0001_init_postgres
Create Date: 2026-12-24 01:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_partial_unique"
down_revision: str | None = "0001_init_postgres"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("name", "ip_address")


def upgrade() -> None:
    for column in COLUMNS:
        op.drop_index(f"ix_devices_{column}", table_name="devices")
        op.create_index(
            f"ix_devices_{column}",
            "devices",
            [column],
            unique=True,
            postgresql_where=sa.text("deleted_at IS NULL"),
        )


def downgrade() -> None:
    # Fails if a deleted device shares its name or IP with a live one
    for column in COLUMNS:
        op.drop_index(f"ix_devices_{column}", table_name="devices")
        op.create_index(f"ix_devices_{column}", "devices", [column], unique=True)
