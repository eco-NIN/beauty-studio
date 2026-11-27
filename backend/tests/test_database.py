import os
import unittest
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import get_engine


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "Configure DATABASE_URL to run PostgreSQL integration tests.")
class DatabaseTests(unittest.TestCase):
    def test_booking_cannot_reference_another_stores_slot(self) -> None:
        with get_engine().connect() as connection, connection.begin() as transaction:
            customer = connection.scalar(text("INSERT INTO users DEFAULT VALUES RETURNING id"))
            stores = [
                connection.scalar(text(
                    "INSERT INTO stores (slug, name, timezone) "
                    "VALUES (:slug, '测试门店', 'Asia/Shanghai') RETURNING id"
                ), {"slug": str(uuid4())})
                for _ in range(2)
            ]
            service = connection.scalar(text(
                "INSERT INTO services (store_id, name, price_cents, duration_minutes) "
                "VALUES (:store, '测试护理', 1000, 30) RETURNING id"
            ), {"store": stores[0]})
            slot = connection.scalar(text(
                "INSERT INTO store_slots (store_id, starts_at, ends_at, capacity) "
                "VALUES (:store, now(), now() + interval '2 hours', 1) RETURNING id"
            ), {"store": stores[1]})
            with self.assertRaises(IntegrityError) as error, connection.begin_nested():
                connection.execute(text(
                    "INSERT INTO bookings (store_id, user_id, service_id, slot_id, "
                    "service_name, price_cents, duration_minutes) "
                    "VALUES (:store, :user, :service, :slot, '测试护理', 1000, 30)"
                ), {"store": stores[0], "user": customer, "service": service, "slot": slot})
            self.assertEqual(error.exception.orig.sqlstate, "23503")
            transaction.rollback()
