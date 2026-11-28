"""Multiple promotions, workflow images, and store-scoped customers."""
from alembic import op

revision = "0006_store_content"
down_revision = "0005_real_name"


def upgrade() -> None:
    op.execute("DROP INDEX one_featured_service_per_store")
    op.execute("""
        ALTER TABLE services ADD COLUMN featured_enabled boolean NOT NULL DEFAULT false,
            ADD COLUMN step_images text[] NOT NULL DEFAULT '{}'
    """)
    op.execute("UPDATE services SET featured_enabled = true WHERE featured_title <> ''")
    op.execute("""
        CREATE TABLE store_customers (
            store_id uuid NOT NULL REFERENCES stores(id),
            user_id uuid NOT NULL REFERENCES users(id),
            joined_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (store_id, user_id)
        )
    """)
    op.execute("""
        INSERT INTO store_customers (store_id, user_id, joined_at)
        SELECT store_id, user_id, min(created_at) FROM bookings GROUP BY store_id, user_id
    """)


def downgrade() -> None:
    op.drop_table("store_customers")
    op.execute("""
        WITH ordered AS (
            SELECT id, row_number() OVER (PARTITION BY store_id ORDER BY name, id) AS position
            FROM services WHERE active AND featured_enabled AND featured_title <> ''
        )
        UPDATE services SET featured_title = '' FROM ordered
        WHERE services.id = ordered.id AND position > 1
    """)
    op.execute("UPDATE services SET featured_title = '' WHERE NOT featured_enabled")
    op.execute("ALTER TABLE services DROP COLUMN featured_enabled, DROP COLUMN step_images")
    op.execute("""
        CREATE UNIQUE INDEX one_featured_service_per_store ON services (store_id)
        WHERE active AND featured_title <> ''
    """)
