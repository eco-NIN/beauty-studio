"""Keep schedule changes and arrival deadlines."""

from alembic import op

revision = "0007_schedule_history"
down_revision = "0006_store_content"


def upgrade() -> None:
    op.execute("ALTER TABLE bookings ADD COLUMN arrive_by timestamptz")
    op.execute("DROP INDEX bookings_slot_capacity")
    op.execute("CREATE INDEX bookings_slot_capacity ON bookings (slot_id) WHERE status = 'scheduled'")
    op.execute("""
        CREATE TABLE schedule_events (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            store_id uuid NOT NULL REFERENCES stores(id),
            actor_id uuid NOT NULL REFERENCES users(id),
            subject_id uuid NOT NULL,
            action text NOT NULL,
            reason text NOT NULL DEFAULT '',
            details jsonb NOT NULL DEFAULT '{}',
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)
    op.execute("CREATE INDEX schedule_events_subject ON schedule_events (store_id, subject_id, id DESC)")


def downgrade() -> None:
    op.drop_table("schedule_events")
    op.execute("DROP INDEX bookings_slot_capacity")
    op.execute("CREATE INDEX bookings_slot_capacity ON bookings (slot_id) WHERE status <> 'cancelled'")
    op.execute("ALTER TABLE bookings DROP COLUMN arrive_by")
