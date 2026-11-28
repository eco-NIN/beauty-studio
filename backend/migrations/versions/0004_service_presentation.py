"""Store copy and service workflow for the mini program."""
from alembic import op

revision = "0004_service_presentation"
down_revision = "0003_manager_login"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE services ADD COLUMN steps text[] NOT NULL DEFAULT '{}',
            ADD COLUMN featured_title text NOT NULL DEFAULT '',
            ADD COLUMN featured_description text NOT NULL DEFAULT '',
            ADD COLUMN featured_image text NOT NULL DEFAULT ''
    """)
    op.execute("""
        CREATE UNIQUE INDEX one_featured_service_per_store ON services (store_id)
        WHERE active AND featured_title <> ''
    """)
    op.execute("""
        CREATE TABLE store_images (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            store_id uuid NOT NULL REFERENCES stores(id),
            mime_type text NOT NULL CHECK (mime_type IN ('image/jpeg', 'image/png', 'image/webp')),
            content bytea NOT NULL CHECK (octet_length(content) BETWEEN 1 AND 5242880)
        )
    """)


def downgrade() -> None:
    op.drop_table("store_images")
    op.execute("DROP INDEX one_featured_service_per_store")
    op.execute("""
        ALTER TABLE services DROP COLUMN steps, DROP COLUMN featured_title,
            DROP COLUMN featured_description, DROP COLUMN featured_image
    """)
