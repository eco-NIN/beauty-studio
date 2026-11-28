"""Keep self-reported names separate from placeholder display names."""
from alembic import op

revision = "0005_real_name"
down_revision = "0004_service_presentation"


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN real_name text")


def downgrade() -> None:
    op.execute("ALTER TABLE users DROP COLUMN real_name")
