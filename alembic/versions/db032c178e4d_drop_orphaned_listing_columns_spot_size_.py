"""drop orphaned listing columns spot_size and address

Revision ID: db032c178e4d
Revises: f3a9b7c1d5e2
Create Date: 2026-12-04 23:11:33.665559

"""

from collections.abc import Sequence

from alembic import op

revision: str = "db032c178e4d"
down_revision: str | Sequence[str] | None = "f3a9b7c1d5e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # These columns were present only in an abandoned branch of the initial
    # marketplace schema. Keep the cleanup safe for databases created from
    # either schema variant.
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS spot_size")
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS address")


def downgrade() -> None:
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS address TEXT")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS spot_size VARCHAR")
