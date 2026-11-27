"""One-time browser sign-in requests."""
from alembic import op

revision = "0003_manager_login"
down_revision = "0002_sessions"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE manager_logins (
            code_hash text PRIMARY KEY,
            browser_hash text UNIQUE NOT NULL,
            expires_at timestamptz NOT NULL,
            approved_user_id uuid REFERENCES users(id),
            consumed_at timestamptz
        )
    """)
    op.execute("CREATE INDEX manager_logins_expiration ON manager_logins (expires_at)")


def downgrade() -> None:
    op.drop_table("manager_logins")
