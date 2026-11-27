"""Revocable application sessions."""

from alembic import op

revision = "0002_sessions"
down_revision = "0001_booking"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE sessions (
            token_hash text PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users(id),
            channel text NOT NULL CHECK (channel IN ('mini_program', 'manager')),
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX sessions_expiration ON sessions (expires_at)")


def downgrade() -> None:
    op.drop_table("sessions")
