"""Accounts, store catalog, and booking ledger."""

from alembic import op

revision = "0001_booking"
down_revision = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            display_name text NOT NULL DEFAULT '顾客',
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE login_identities (
            provider text NOT NULL,
            namespace text NOT NULL,
            subject text NOT NULL,
            user_id uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (provider, namespace, subject)
        )
    """)
    op.execute("""
        CREATE TABLE stores (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            slug text UNIQUE NOT NULL,
            name text NOT NULL,
            timezone text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE store_memberships (
            store_id uuid NOT NULL REFERENCES stores(id),
            user_id uuid NOT NULL REFERENCES users(id),
            role text NOT NULL CHECK (role IN ('owner', 'staff')),
            PRIMARY KEY (store_id, user_id)
        )
    """)
    op.execute("""
        CREATE TABLE services (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            store_id uuid NOT NULL REFERENCES stores(id),
            name text NOT NULL CHECK (length(btrim(name)) > 0),
            description text NOT NULL DEFAULT '',
            cover text NOT NULL DEFAULT '',
            price_cents integer NOT NULL CHECK (price_cents >= 0),
            duration_minutes integer NOT NULL CHECK (duration_minutes > 0),
            active boolean NOT NULL DEFAULT true,
            UNIQUE (store_id, id)
        )
    """)
    op.execute("""
        CREATE TABLE store_slots (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            store_id uuid NOT NULL REFERENCES stores(id),
            starts_at timestamptz NOT NULL,
            ends_at timestamptz NOT NULL CHECK (ends_at > starts_at),
            capacity integer NOT NULL CHECK (capacity > 0),
            is_open boolean NOT NULL DEFAULT true,
            UNIQUE (store_id, starts_at, ends_at),
            UNIQUE (store_id, id)
        )
    """)
    op.execute("""
        CREATE TABLE bookings (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            store_id uuid NOT NULL REFERENCES stores(id),
            user_id uuid NOT NULL REFERENCES users(id),
            service_id uuid NOT NULL,
            slot_id uuid NOT NULL,
            service_name text NOT NULL,
            price_cents integer NOT NULL CHECK (price_cents >= 0),
            duration_minutes integer NOT NULL CHECK (duration_minutes > 0),
            note text NOT NULL DEFAULT '' CHECK (length(note) <= 200),
            status text NOT NULL DEFAULT 'scheduled'
                CHECK (status IN ('scheduled', 'completed', 'cancelled')),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (store_id, service_id) REFERENCES services(store_id, id),
            FOREIGN KEY (store_id, slot_id) REFERENCES store_slots(store_id, id)
        )
    """)
    op.execute("CREATE INDEX bookings_user_recent ON bookings (user_id, updated_at DESC, id)")
    op.execute("CREATE INDEX bookings_store_recent ON bookings (store_id, updated_at DESC, id)")
    op.execute("""
        CREATE INDEX bookings_slot_capacity ON bookings (slot_id) WHERE status <> 'cancelled'
    """)
    op.execute("""
        CREATE TABLE booking_requests (
            user_id uuid NOT NULL REFERENCES users(id),
            request_id uuid NOT NULL,
            payload jsonb NOT NULL,
            response jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (user_id, request_id)
        )
    """)


def downgrade() -> None:
    for table in (
        "booking_requests", "bookings", "store_slots", "services",
        "store_memberships", "stores", "login_identities", "users",
    ):
        op.drop_table(table)
