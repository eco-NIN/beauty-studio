import argparse
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app.database import get_engine


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a store and assign its verified first owner.")
    parser.add_argument("user_id", type=UUID)
    parser.add_argument("--slug", default="suyantang")
    parser.add_argument("--name", default="素颜堂")
    parser.add_argument("--timezone", type=ZoneInfo, default="Asia/Shanghai")
    args = parser.parse_args()

    with get_engine().begin() as connection:
        if connection.scalar(text("SELECT id FROM users WHERE id = :user"), {"user": args.user_id}) is None:
            parser.error("The verified owner must sign in before receiving store access.")
        connection.execute(text("""
            INSERT INTO stores (slug, name, timezone) VALUES (:slug, :name, :zone)
            ON CONFLICT (slug) DO NOTHING
        """), {"slug": args.slug, "name": args.name, "zone": args.timezone.key})
        store_id = connection.scalar(text(
            "SELECT id FROM stores WHERE slug = :slug FOR UPDATE"
        ), {"slug": args.slug})
        existing_owner = connection.scalar(text("""
            SELECT user_id FROM store_memberships WHERE store_id = :store AND role = 'owner'
        """), {"store": store_id})
        if existing_owner is not None and existing_owner != args.user_id:
            parser.error("This store already has an owner.")
        connection.execute(text("""
            INSERT INTO store_memberships (store_id, user_id, role)
            VALUES (:store, :user, 'owner') ON CONFLICT (store_id, user_id) DO UPDATE SET role = 'owner'
        """), {"store": store_id, "user": args.user_id})
    print(f"Store {args.slug}: {store_id}")


if __name__ == "__main__":
    main()
