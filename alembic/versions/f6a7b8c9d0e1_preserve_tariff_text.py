"""Keep published rates alongside comparable numeric rates."""

import sqlalchemy as sa
from alembic import op

revision = "f6a7b8c9d0e1"
down_revision = "e5f6a7b8c9d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for field in ("tariff_day_text", "tariff_night_text", "tariff_daily_text"):
        op.add_column("public_lots", sa.Column(field, sa.Text(), nullable=True))


def downgrade() -> None:
    for field in ("tariff_day_text", "tariff_night_text", "tariff_daily_text"):
        op.drop_column("public_lots", field)
